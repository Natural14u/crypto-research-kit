#!/usr/bin/env python3
"""Read-only payment watcher for the published stablecoin addresses.

Detects incoming transfers on Solana and Arbitrum One and comments on a matching
GitHub intake issue. This module never signs, never moves funds, and never marks
a payment as confirmed: a human still verifies the transfer and starts work.

No third-party dependencies. RPC endpoints may be overridden with environment
variables; no API key is required for the public defaults.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Callable

SOLANA_ADDRESS = "HURvQP1nCs93eGZn9JvsUch7M2wjMKL6GkyXvkr7JrXp"
SOLANA_USDC = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
SOLANA_USDT = "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"
ARBITRUM_ADDRESS = "0x5e9f148B16014E831D3DbFCEC7b7EAF36f8C0A33"
ARBITRUM_USDC = "0xaf88d065e77c8cC2239327C5EDb3A432268e5831"

TRANSFER_TOPIC = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
ARB_CONFIRMATIONS = 20
ARB_LOOKBACK_BLOCKS = 100
ARB_MAX_BLOCK_WINDOW = 5000
SOLANA_LOOKBACK_SIGNATURES = 100
TOKEN_DECIMALS = Decimal(10**6)

DEFAULT_SOLANA_RPC = "https://api.mainnet-beta.solana.com"
DEFAULT_ARBITRUM_RPC = "https://arb1.arbitrum.io/rpc"
DEFAULT_REPO = "Natural14u/crypto-research-kit"
STATE_PATH = Path("data/payment-watch/state.json")
COMMENT_MARKER = "<!-- payment-watch:"
INTAKE_PREFIXES = ("[Audit intake]", "[Cockpit intake]")
USER_AGENT = "crypto-research-kit-payment-watch/1.0"


# --- low-level helpers -----------------------------------------------------

def rpc_call(
    url: str,
    method: str,
    params: list[Any] | dict[str, Any],
    *,
    timeout: float = 25.0,
    retries: int = 2,
    opener: Callable[..., Any] = urllib.request.urlopen,
) -> Any:
    """Call a JSON-RPC endpoint. Raises RuntimeError after retries are spent."""
    payload = json.dumps(
        {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
    ).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json", "User-Agent": USER_AGENT},
        method="POST",
    )
    last_error: Exception | None = None
    for attempt in range(retries + 1):
        try:
            with opener(request, timeout=timeout) as response:
                body = json.loads(response.read().decode("utf-8"))
            if "error" in body:
                raise RuntimeError(f"{method}: {body['error']}")
            return body.get("result")
        except (urllib.error.URLError, TimeoutError, ValueError, RuntimeError) as error:
            last_error = error
            if attempt < retries:
                time.sleep(1 + attempt)
    raise RuntimeError(f"RPC {method} failed after {retries + 1} attempts: {last_error}")


def github_request(
    method: str,
    path: str,
    token: str,
    payload: dict[str, Any] | None = None,
    *,
    opener: Callable[..., Any] = urllib.request.urlopen,
) -> Any:
    """Call the GitHub REST API with the short-lived Actions token."""
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": USER_AGENT,
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(
        "https://api.github.com" + path, data=data, headers=headers, method=method
    )
    with opener(request, timeout=25.0) as response:
        raw = response.read()
    return json.loads(raw.decode("utf-8")) if raw else {}


def padded_address(address: str) -> str:
    """Left-pad a 20-byte hex address to an indexed-event topic."""
    body = address.lower().removeprefix("0x")
    if len(body) != 40 or not re.fullmatch(r"[0-9a-f]{40}", body):
        raise ValueError(f"not a 20-byte hex address: {address}")
    return "0x" + "0" * 24 + body


def token_amount(base_units: str | int) -> Decimal:
    """Convert 6-decimal token base units (hex or decimal) to a human amount."""
    if isinstance(base_units, str) and base_units.lower().startswith("0x"):
        value = int(base_units, 16)
    else:
        value = int(base_units)
    return Decimal(value) / TOKEN_DECIMALS


def format_amount(value: Decimal) -> str:
    """Render a Decimal without exponent notation."""
    return format(value, "f")


# --- chain readers ---------------------------------------------------------

def latest_block(rpc_url: str) -> int:
    return int(rpc_call(rpc_url, "eth_blockNumber", []), 16)


def arbitrum_transfers(rpc_url: str, from_block: int, to_block: int) -> list[dict[str, Any]]:
    """Read native USDC transfers to the published Arbitrum address."""
    if to_block < from_block:
        return []
    logs = rpc_call(
        rpc_url,
        "eth_getLogs",
        [
            {
                "address": ARBITRUM_USDC,
                "fromBlock": hex(from_block),
                "toBlock": hex(to_block),
                "topics": [TRANSFER_TOPIC, None, padded_address(ARBITRUM_ADDRESS)],
            }
        ],
    ) or []
    transfers: list[dict[str, Any]] = []
    for log in logs:
        topics = log.get("topics") or []
        if len(topics) < 3:
            continue
        amount = token_amount(log.get("data", "0x0"))
        if amount <= 0:
            continue
        transfers.append(
            {
                "network": "Arbitrum One",
                "token": "USDC",
                "amount": format_amount(amount),
                "hash": log["transactionHash"],
                "height": int(log["blockNumber"], 16),
                "height_label": "block",
            }
        )
    return transfers


def solana_transfers(
    rpc_url: str, last_signature: str | None = None
) -> tuple[list[dict[str, Any]], str | None, bool]:
    """Read finalized USDC/USDT credits to the published Solana address.

    Returns (transfers, newest_signature, saw_last_signature). Signatures are
    newest-first; scanning stops at the previous run's newest signature.
    """
    signatures = rpc_call(
        rpc_url,
        "getSignaturesForAddress",
        [SOLANA_ADDRESS, {"limit": SOLANA_LOOKBACK_SIGNATURES}],
    ) or []
    saw_last = last_signature is None
    transfers: list[dict[str, Any]] = []
    for entry in signatures:
        signature = entry.get("signature")
        if not signature:
            continue
        if last_signature and signature == last_signature:
            saw_last = True
            break
        transaction = rpc_call(
            rpc_url,
            "getTransaction",
            [
                signature,
                {
                    "encoding": "jsonParsed",
                    "commitment": "finalized",
                    "maxSupportedTransactionVersion": 0,
                },
            ],
        )
        if not transaction:
            continue
        meta = transaction.get("meta") or {}
        if meta.get("err") is not None:
            continue
        pre = {
            item["accountIndex"]: item
            for item in meta.get("preTokenBalances", [])
            if item.get("owner") == SOLANA_ADDRESS
        }
        post = {
            item["accountIndex"]: item
            for item in meta.get("postTokenBalances", [])
            if item.get("owner") == SOLANA_ADDRESS
        }
        for index, item in post.items():
            mint = item.get("mint")
            if mint not in (SOLANA_USDC, SOLANA_USDT):
                continue
            before = int(
                pre.get(index, {}).get("uiTokenAmount", {}).get("amount", "0") or 0
            )
            after = int(item.get("uiTokenAmount", {}).get("amount", "0") or 0)
            delta = after - before
            if delta <= 0:
                continue
            transfers.append(
                {
                    "network": "Solana",
                    "token": "USDC" if mint == SOLANA_USDC else "USDT",
                    "amount": format_amount(token_amount(delta)),
                    "hash": signature,
                    "height": entry.get("slot"),
                    "height_label": "slot",
                }
            )
    newest = signatures[0].get("signature") if signatures else None
    return transfers, newest, saw_last


# --- GitHub issue matching -------------------------------------------------

def extract_field(body: str, label: str) -> str:
    pattern = rf"(?im)^###\s+{re.escape(label)}\s*$\n+\s*(.+)$"
    match = re.search(pattern, body or "")
    return match.group(1).strip() if match else ""


def matching_issue(issue: dict[str, Any], transfer: dict[str, Any]) -> bool:
    """Match a transfer to an intake issue by its structured payment fields."""
    body = issue.get("body") or ""
    if transfer["hash"].lower() in body.lower():
        return True
    network = extract_field(body, "Payment network (if already paid)")
    token = extract_field(body, "Payment token (if already paid)")
    amount = extract_field(body, "Amount sent")
    if network and transfer["network"].lower() not in network.lower():
        return False
    if token and transfer["token"].lower() not in token.lower():
        return False
    if amount:
        numbers = re.findall(r"\d+(?:\.\d+)?", amount.replace(",", ""))
        if numbers and abs(Decimal(numbers[0]) - Decimal(transfer["amount"])) > Decimal(
            "0.000001"
        ):
            return False
    return bool(network or token or amount)


def already_commented(comments: list[dict[str, Any]], tx_hash: str) -> bool:
    marker = f"{COMMENT_MARKER}{tx_hash} -->"
    return any(marker in (comment.get("body") or "") for comment in comments)


def comment_body(transfer: dict[str, Any]) -> str:
    height = transfer.get("height")
    height_text = "not reported" if height is None else f"{transfer['height_label']} `{height}`"
    return (
        f"{COMMENT_MARKER}{transfer['hash']} -->\n"
        "**On-chain transfer detected** (automated, read-only check).\n\n"
        "| Field | Value |\n|---|---|\n"
        f"| Network | {transfer['network']} |\n"
        f"| Token | {transfer['token']} |\n"
        f"| Amount | {transfer['amount']} |\n"
        f"| Transaction | `{transfer['hash']}` |\n"
        f"| Height | {height_text} |\n\n"
        "_Detection only. The owner must verify this transfer and confirm before work starts._"
    )


def intake_issues(repo: str, token: str) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    for page in range(1, 6):
        batch = github_request(
            "GET", f"/repos/{repo}/issues?state=open&per_page=100&page={page}", token
        )
        if not isinstance(batch, list) or not batch:
            break
        found.extend(
            issue
            for issue in batch
            if issue.get("title", "").startswith(INTAKE_PREFIXES)
        )
        if len(batch) < 100:
            break
    return found


# --- state -----------------------------------------------------------------

def load_state(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (FileNotFoundError, ValueError):
        return {}


def save_state(path: Path, state: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = dict(state)
    payload["updated_at"] = datetime.now(timezone.utc).isoformat()
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


# --- orchestration ---------------------------------------------------------

def scan(state: dict[str, Any], solana_rpc: str, arbitrum_rpc: str) -> tuple[list[dict[str, Any]], dict[str, Any], list[str]]:
    """Collect new transfers and an updated state; never raises for one chain."""
    transfers: list[dict[str, Any]] = []
    next_state = dict(state)
    errors: list[str] = []

    try:
        latest = latest_block(arbitrum_rpc)
        target = latest - ARB_CONFIRMATIONS
        start = int(state.get("arbitrum_last_block", target - ARB_LOOKBACK_BLOCKS)) + 1
        start = max(start, target - ARB_MAX_BLOCK_WINDOW + 1)
        transfers.extend(arbitrum_transfers(arbitrum_rpc, start, target))
        next_state["arbitrum_last_block"] = target
    except Exception as error:  # noqa: BLE001 - one chain must not block the other
        errors.append(f"Arbitrum scan failed: {error}")

    try:
        found, newest, saw_last = solana_transfers(
            solana_rpc, state.get("solana_last_signature")
        )
        transfers.extend(found)
        if newest:
            next_state["solana_last_signature"] = newest
        if state.get("solana_last_signature") and not saw_last:
            errors.append(
                "Solana last signature fell outside the lookback window; a gap is possible"
            )
    except Exception as error:  # noqa: BLE001 - see above
        errors.append(f"Solana scan failed: {error}")

    unique: dict[str, dict[str, Any]] = {}
    for transfer in transfers:
        unique.setdefault(transfer["hash"], transfer)
    return list(unique.values()), next_state, errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dry-run", action="store_true", help="scan and print matches; do not comment or save state"
    )
    parser.add_argument("--state", type=Path, default=STATE_PATH, help="scan-state JSON path")
    args = parser.parse_args(argv)

    token = os.environ.get("GITHUB_TOKEN", "")
    repo = os.environ.get("REPO", DEFAULT_REPO)
    solana_rpc = os.environ.get("SOLANA_RPC_URL", DEFAULT_SOLANA_RPC)
    arbitrum_rpc = os.environ.get("ARBITRUM_RPC_URL", DEFAULT_ARBITRUM_RPC)
    posting = bool(token) and not args.dry_run
    state = load_state(args.state)

    transfers, next_state, errors = scan(state, solana_rpc, arbitrum_rpc)
    print(f"detected {len(transfers)} incoming transfer(s)")
    for transfer in transfers:
        print(
            f"  {transfer['network']} | {transfer['token']} | {transfer['amount']} | "
            f"{transfer['hash']}"
        )
    for error in errors:
        print(f"WARNING: {error}", file=sys.stderr)

    if not posting:
        if not args.dry_run:
            print("No GITHUB_TOKEN or --dry-run set: detection only, no comments or state write.")
        return 1 if errors else 0

    issues = intake_issues(repo, token)
    posted = 0
    for transfer in transfers:
        exact = [
            issue
            for issue in issues
            if transfer["hash"].lower() in (issue.get("body") or "").lower()
        ]
        candidates = exact or [issue for issue in issues if matching_issue(issue, transfer)]
        if len(candidates) != 1:
            print(
                f"  skipped {transfer['hash']}: "
                f"{'no intake issue' if not candidates else 'ambiguous intake issues'}",
                file=sys.stderr,
            )
            continue
        number = candidates[0]["number"]
        comments = github_request(
            "GET", f"/repos/{repo}/issues/{number}/comments", token
        )
        if already_commented(comments, transfer["hash"]):
            continue
        github_request(
            "POST",
            f"/repos/{repo}/issues/{number}/comments",
            token,
            {"body": comment_body(transfer)},
        )
        posted += 1

    save_state(args.state, next_state)
    print(f"posted {posted} comment(s); state written to {args.state}")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
