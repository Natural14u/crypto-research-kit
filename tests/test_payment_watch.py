"""Offline tests for the read-only payment watcher (no RPC or GitHub calls)."""
from __future__ import annotations

from decimal import Decimal

from scripts import watch_payments as watch


def test_padded_address() -> None:
    topic = watch.padded_address(watch.ARBITRUM_ADDRESS)
    assert len(topic) == 66
    assert topic == "0x" + "0" * 24 + watch.ARBITRUM_ADDRESS[2:].lower()


def test_token_amount_and_format() -> None:
    assert watch.token_amount("500000000") == Decimal(500)
    assert watch.format_amount(Decimal("1.5")) == "1.5"


def test_arbitrum_transfers_parses_usdc_logs(monkeypatch) -> None:
    log = {
        "topics": ["0x" + "a" * 64, "0x" + "b" * 64, watch.padded_address(watch.ARBITRUM_ADDRESS)],
        "data": "0x" + format(500_000_000, "064x"),
        "transactionHash": "0xtx",
        "blockNumber": hex(100),
    }
    monkeypatch.setattr(watch, "rpc_call", lambda url, method, params: [log])
    transfers = watch.arbitrum_transfers("https://rpc.invalid", 90, 100)
    assert len(transfers) == 1
    assert transfers[0]["network"] == "Arbitrum One"
    assert transfers[0]["token"] == "USDC"
    assert transfers[0]["amount"] == "500"
    assert transfers[0]["hash"] == "0xtx"
    assert transfers[0]["height"] == 100


def test_solana_transfers_detects_credits_only(monkeypatch) -> None:
    def fake_rpc(url, method, params):
        if method == "getSignaturesForAddress":
            return [
                {"signature": "sig-new", "slot": 22},
                {"signature": "sig-old", "slot": 21},
            ]
        assert method == "getTransaction"
        assert params[1]["encoding"] == "jsonParsed"
        if params[0] == "sig-new":
            balances = {"amount": "500000000"}  # incoming 500 USDC
        else:
            balances = {"amount": "0"}  # outgoing: pre 100, post 0
        return {
            "meta": {
                "err": None,
                "preTokenBalances": [
                    {
                        "accountIndex": 0,
                        "owner": watch.SOLANA_ADDRESS,
                        "mint": watch.SOLANA_USDC,
                        "uiTokenAmount": {"amount": "100000000" if params[0] == "sig-old" else "0"},
                    }
                ],
                "postTokenBalances": [
                    {
                        "accountIndex": 0,
                        "owner": watch.SOLANA_ADDRESS,
                        "mint": watch.SOLANA_USDC,
                        "uiTokenAmount": balances,
                    }
                ],
            },
            "transaction": {"message": {}},
        }

    monkeypatch.setattr(watch, "rpc_call", fake_rpc)
    transfers, newest, saw_last = watch.solana_transfers("https://rpc.invalid")
    assert newest == "sig-new"
    assert saw_last is True
    assert len(transfers) == 1
    assert transfers[0]["token"] == "USDC"
    assert transfers[0]["amount"] == "500"
    assert transfers[0]["hash"] == "sig-new"

    transfers, newest, saw_last = watch.solana_transfers(
        "https://rpc.invalid", last_signature="sig-new"
    )
    assert transfers == []
    assert newest == "sig-new"
    assert saw_last is True


def test_matching_issue_by_fields_and_hash() -> None:
    issue = {
        "number": 7,
        "body": (
            "### Payment network (if already paid)\n\nSolana\n\n"
            "### Payment token (if already paid)\n\nUSDC\n\n"
            "### Amount sent\n\n500 USDC\n"
        ),
    }
    solana = {"network": "Solana", "token": "USDC", "amount": "500", "hash": "sig-1"}
    arbitrum = {"network": "Arbitrum One", "token": "USDC", "amount": "500", "hash": "sig-2"}
    assert watch.matching_issue(issue, solana) is True
    assert watch.matching_issue(issue, arbitrum) is False
    assert watch.matching_issue({"body": "tx abc123"}, {"hash": "ABC123", "network": "Solana", "token": "USDT", "amount": "1"}) is True


def test_already_commented_marker() -> None:
    transfer = {"hash": "sig-9"}
    assert watch.already_commented([{"body": "hello"}], transfer["hash"]) is False
    assert watch.already_commented(
        [{"body": watch.comment_body({**transfer, "network": "Solana", "token": "USDC", "amount": "5", "height": 1, "height_label": "slot"})}],
        transfer["hash"],
    ) is True


def test_comment_body_is_detection_only() -> None:
    body = watch.comment_body(
        {
            "network": "Solana",
            "token": "USDT",
            "amount": "299",
            "hash": "sig-3",
            "height": 42,
            "height_label": "slot",
        }
    )
    assert watch.COMMENT_MARKER + "sig-3" in body
    assert "Solana" in body and "USDT" in body and "299" in body
    assert "owner must verify" in body
    assert "confirmed" not in body.lower()


def test_load_state_handles_missing_and_corrupt(tmp_path) -> None:
    path = tmp_path / "state.json"
    assert watch.load_state(path) == {}
    path.write_text("not json", encoding="utf-8")
    assert watch.load_state(path) == {}
    path.write_text('{"solana_last_signature": "sig-1"}', encoding="utf-8")
    assert watch.load_state(path) == {"solana_last_signature": "sig-1"}


def _stub_posting(monkeypatch, tmp_path, existing_comments):
    transfer = {
        "network": "Solana",
        "token": "USDC",
        "amount": "500",
        "hash": "sig-post",
        "height": 10,
        "height_label": "slot",
    }
    monkeypatch.setenv("GITHUB_TOKEN", "test-token")
    monkeypatch.setenv("REPO", "owner/repo")
    monkeypatch.setattr(watch, "scan", lambda state, sol, arb: ([transfer], {"k": "v"}, []))
    monkeypatch.setattr(
        watch, "intake_issues", lambda repo, token: [{"number": 7, "body": "sig-post"}]
    )
    calls: list[tuple[str, str, dict | None]] = []

    def fake_github(method, path, token, payload=None, opener=None):
        calls.append((method, path, payload))
        if method == "GET":
            return existing_comments
        return {}

    monkeypatch.setattr(watch, "github_request", fake_github)
    state = tmp_path / "state.json"
    return state, calls, watch.main(["--state", str(state)])


def test_main_posts_once_when_no_prior_comment(monkeypatch, tmp_path) -> None:
    state, calls, rc = _stub_posting(monkeypatch, tmp_path, [])
    assert rc == 0
    assert [call[0] for call in calls].count("POST") == 1
    assert state.exists()


def test_main_skips_already_commented_transfer(monkeypatch, tmp_path) -> None:
    transfer = {
        "network": "Solana",
        "token": "USDC",
        "amount": "500",
        "hash": "sig-post",
        "height": 10,
        "height_label": "slot",
    }
    _, calls, rc = _stub_posting(
        monkeypatch, tmp_path, [{"body": watch.comment_body(transfer)}]
    )
    assert rc == 0
    assert all(call[0] != "POST" for call in calls)
