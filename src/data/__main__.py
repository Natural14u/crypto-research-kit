"""Command line entry point: ``python -m src.data <command>``.

Commands
--------
probe       Probe public venue endpoints and print status/latency/bytes.
build       Build the configured fixed range into a versioned Parquet store.
reproduce   Build the same range twice and compare partition checksums.
verify      Recompute every checksum in an existing store.
load        Show what ``load()`` returns at a given ``as_of``.
manifest    Print the stored manifest.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Sequence

from .config import (
    DEFAULT_CATEGORY,
    DEFAULT_DATA_ROOT,
    DEFAULT_END,
    DEFAULT_START,
    DEFAULT_SYMBOLS,
    DEFAULT_TIMEFRAMES,
    DEFAULT_VENUE,
    PipelineConfig,
)
from .loader import load
from .pipeline import build_dataset, reproduce
from .store import read_manifest, verify_store
from .timeframes import ensure_utc
from .venues import probe_venues


def _parse_datetime(raw: str) -> datetime:
    text = raw.strip()
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"invalid ISO-8601 datetime: {raw!r}") from exc
    return ensure_utc(parsed)


def _split_csv(raw: str) -> tuple[str, ...]:
    values = tuple(part.strip() for part in raw.split(",") if part.strip())
    if not values:
        raise argparse.ArgumentTypeError("expected a non-empty comma-separated list")
    return values


def _config_from_args(args: argparse.Namespace) -> PipelineConfig:
    return PipelineConfig(
        start=args.start,
        end=args.end,
        symbols=_split_csv(args.symbols),
        timeframes=_split_csv(args.timeframes),
        data_root=Path(args.data_root),
        venue=args.venue,
        category=args.category,
        fetch_funding=not args.no_funding,
        gap_policy=args.gap_policy,
        retry_max_attempts=args.retry_max_attempts,
        retry_max_delay_s=args.retry_max_delay,
    )


def _print_json(payload: Any) -> None:
    print(json.dumps(payload, indent=2, sort_keys=True, default=str))


def _add_range_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--start", type=_parse_datetime, default=DEFAULT_START)
    parser.add_argument("--end", type=_parse_datetime, default=DEFAULT_END)
    parser.add_argument("--symbols", default=",".join(DEFAULT_SYMBOLS))
    parser.add_argument("--timeframes", default=",".join(DEFAULT_TIMEFRAMES))
    parser.add_argument("--data-root", default=str(DEFAULT_DATA_ROOT))
    parser.add_argument("--venue", default=DEFAULT_VENUE)
    parser.add_argument("--category", default=DEFAULT_CATEGORY)
    parser.add_argument("--no-funding", action="store_true")
    parser.add_argument("--gap-policy", choices=("reject", "report", "ffill"), default="reject")
    parser.add_argument("--retry-max-attempts", type=int, default=6)
    parser.add_argument("--retry-max-delay", type=float, default=8.0)


def _add_logging_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--log-level",
        choices=("DEBUG", "INFO", "WARNING", "ERROR"),
        default="INFO",
    )


def _configure_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        stream=sys.stderr,
        force=True,
    )


def _cmd_probe(args: argparse.Namespace) -> int:
    results = probe_venues()
    payload = [item.to_dict() for item in results]
    _print_json(payload)
    primary = next((item for item in results if item.name == "bybit-linear-klines"), None)
    return 0 if primary is not None and primary.ok else 2


def _cmd_build(args: argparse.Namespace) -> int:
    result = build_dataset(_config_from_args(args))
    _print_json(result.to_dict())
    return 0


def _cmd_reproduce(args: argparse.Namespace) -> int:
    comparison = reproduce(_config_from_args(args), keep=args.keep)
    _print_json(comparison)
    return 0 if comparison.get("identical") else 1


def _cmd_verify(args: argparse.Namespace) -> int:
    problems = verify_store(Path(args.data_root))
    _print_json({"ok": not problems, "data_root": args.data_root, "problems": problems})
    return 0 if not problems else 1


def _cmd_load(args: argparse.Namespace) -> int:
    result = load(
        symbol=args.symbol,
        timeframe=args.timeframe,
        start=args.start,
        end=args.end,
        as_of=args.as_of,
        venue=args.venue,
        data_root=Path(args.data_root),
        verify_checksums=args.verify_checksums,
    )
    _print_json(result.to_dict(max_bars=args.max_bars))
    return 0


def _cmd_manifest(args: argparse.Namespace) -> int:
    _print_json(read_manifest(Path(args.data_root)))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m src.data",
        description="Lookahead-proof market data pipeline (Phase 2).",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    probe_parser = subparsers.add_parser("probe", help="probe public venue endpoints")
    probe_parser.set_defaults(handler=_cmd_probe)

    build_parser_ = subparsers.add_parser("build", help="build the fixed-range store")
    _add_range_arguments(build_parser_)
    _add_logging_argument(build_parser_)
    build_parser_.set_defaults(handler=_cmd_build)

    reproduce_parser = subparsers.add_parser(
        "reproduce", help="build twice and compare partition checksums"
    )
    _add_range_arguments(reproduce_parser)
    reproduce_parser.add_argument(
        "--keep", action="store_true", help="keep temporary build roots for inspection"
    )
    _add_logging_argument(reproduce_parser)
    reproduce_parser.set_defaults(handler=_cmd_reproduce)

    verify_parser = subparsers.add_parser("verify", help="recompute store checksums")
    verify_parser.add_argument("--data-root", default=str(DEFAULT_DATA_ROOT))
    verify_parser.set_defaults(handler=_cmd_verify)

    load_parser = subparsers.add_parser("load", help="show point-in-time data")
    load_parser.add_argument("--symbol", required=True)
    load_parser.add_argument("--timeframe", required=True)
    load_parser.add_argument("--start", type=_parse_datetime, required=True)
    load_parser.add_argument("--end", type=_parse_datetime, required=True)
    load_parser.add_argument("--as-of", type=_parse_datetime, default=None)
    load_parser.add_argument("--data-root", default=str(DEFAULT_DATA_ROOT))
    load_parser.add_argument("--venue", default=DEFAULT_VENUE)
    load_parser.add_argument("--max-bars", type=int, default=5)
    load_parser.add_argument("--verify-checksums", action="store_true")
    load_parser.set_defaults(handler=_cmd_load)

    manifest_parser = subparsers.add_parser("manifest", help="print the stored manifest")
    manifest_parser.add_argument("--data-root", default=str(DEFAULT_DATA_ROOT))
    manifest_parser.set_defaults(handler=_cmd_manifest)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    _configure_logging(getattr(args, "log_level", "WARNING"))
    return int(args.handler(args))


if __name__ == "__main__":
    raise SystemExit(main())
