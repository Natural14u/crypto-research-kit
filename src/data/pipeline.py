"""Build orchestration: probe -> fetch -> integrity -> gaps -> Parquet -> manifest."""

from __future__ import annotations

import json
import logging
import platform
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import duckdb

from .config import DEFAULT_VENUE, PipelineConfig
from .gaps import apply_gap_policy, detect_gaps
from .integrity import validate_bars, validate_funding, validate_time_bounds
from .store import (
    FileEntry,
    dataset_sha256,
    write_bars,
    write_funding,
    write_manifest,
    write_schema,
)
from .timeframes import UTC, datetime_to_ms, timeframe_ms
from .venues import BybitClient, RetryPolicy, VenueError, probe_venues

LOGGER = logging.getLogger(__name__)

OHLCV_ENDPOINT = "GET https://api.bybit.com/v5/market/kline"
FUNDING_ENDPOINT = "GET https://api.bybit.com/v5/market/funding/history"

#: Categories that settle a funding cash flow. Spot has no funding history, so a
#: spot build with ``fetch_funding=True`` must fail closed rather than silently
#: request a perpetual-only endpoint.
FUNDING_CATEGORIES = ("linear", "inverse")

_CATEGORY_LABELS = {
    "linear": "linear USDT perpetuals",
    "inverse": "inverse perpetuals",
    "spot": "spot",
}


class BuildError(RuntimeError):
    """The build cannot produce a trustworthy dataset."""


@dataclass(frozen=True, slots=True)
class BuildResult:
    venue: str
    category: str
    start_utc: str
    end_utc: str
    data_root: str
    manifest_path: str
    schema_path: str
    dataset_sha256: str
    files: tuple[FileEntry, ...]
    row_counts: dict[str, int]
    gaps: dict[str, dict[str, Any]]
    probe: tuple[dict[str, Any], ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "venue": self.venue,
            "category": self.category,
            "start_utc": self.start_utc,
            "end_utc": self.end_utc,
            "data_root": self.data_root,
            "manifest_path": self.manifest_path,
            "schema_path": self.schema_path,
            "dataset_sha256": self.dataset_sha256,
            "row_counts": self.row_counts,
            "gaps": self.gaps,
            "checksums": {
                entry.path: {
                    "kind": entry.kind,
                    "rows": entry.rows,
                    "sha256_file": entry.sha256_file,
                    "sha256_content": entry.sha256_content,
                }
                for entry in self.files
            },
            "probe": list(self.probe),
        }


def _build_client(config: PipelineConfig) -> BybitClient:
    if config.venue != DEFAULT_VENUE:
        raise BuildError(
            f"venue {config.venue!r} is not implemented; production source is "
            f"{DEFAULT_VENUE!r} (see analysis/phase2-data-pipeline.md)"
        )
    return BybitClient(
        retry=RetryPolicy(
            max_attempts=config.retry_max_attempts,
            base_delay_s=config.retry_base_delay_s,
            max_delay_s=config.retry_max_delay_s,
        )
    )


def _guard_store_category(config: PipelineConfig) -> None:
    """Refuse to mix categories in one store.

    Partition paths are ``schema_version=<v>/venue=<v>/symbol=<s>/...`` — they do
    not encode the market category.  Writing a spot build into a root that already
    holds a perpetual dataset would overwrite the perp partitions in place, so the
    mismatch fails closed instead.
    """
    manifest_path = config.data_root / "manifest.json"
    if not manifest_path.exists():
        return
    try:
        existing = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise BuildError(f"existing manifest is not valid JSON: {exc}") from exc
    existing_category = existing.get("category")
    if existing_category != config.category:
        raise BuildError(
            f"refusing to write category={config.category!r} over an existing "
            f"{existing_category!r} dataset in {config.data_root}; partition paths do not "
            "encode category, so use a separate --data-root per category"
        )


def _aligned_or_raise(ms: int, step: int, *, field: str, timeframe: str) -> None:
    if ms % step != 0:
        raise BuildError(
            f"{field}={ms} ms is not aligned to the {timeframe} grid ({step} ms); "
            "use an aligned range boundary"
        )


def build_dataset(
    config: PipelineConfig,
    *,
    client: BybitClient | None = None,
    probe: bool = True,
    logger: logging.Logger | None = None,
) -> BuildResult:
    """Fetch the configured range and write a versioned Parquet store.

    No data outside ``[start, end)`` is requested or accepted.  Integrity
    failures raise.  Gaps follow ``config.gap_policy`` (default ``reject``).
    """
    log = logger or LOGGER
    config.data_root.mkdir(parents=True, exist_ok=True)
    _guard_store_category(config)
    client = client or _build_client(config)
    start_ms = datetime_to_ms(config.start, field="start")
    end_ms = datetime_to_ms(config.end, field="end")

    probe_results = probe_venues() if probe else []
    if probe:
        primary = [item for item in probe_results if item.name == "bybit-linear-klines"]
        if not primary or not primary[0].ok:
            raise BuildError(
                "primary venue probe failed: "
                + json.dumps([item.to_dict() for item in primary or probe_results])
            )

    files: list[FileEntry] = []
    row_counts: dict[str, int] = {}
    gaps: dict[str, dict[str, Any]] = {}

    for timeframe in config.timeframes:
        step = timeframe_ms(timeframe)
        _aligned_or_raise(start_ms, step, field="start", timeframe=timeframe)
        _aligned_or_raise(end_ms, step, field="end", timeframe=timeframe)

        for symbol in config.symbols:
            fetched_bars = client.fetch_ohlcv(
                symbol, timeframe, start_ms, end_ms, category=config.category
            )
            if not fetched_bars:
                raise VenueError(
                    f"venue returned zero bars for {symbol} {timeframe} "
                    f"in [{config.start.isoformat()}, {config.end.isoformat()})"
                )
            validate_bars(fetched_bars, timeframe, context=f"{symbol}-{timeframe}-fetched")
            validate_time_bounds(
                fetched_bars, start_ms=start_ms, end_ms=end_ms, context=f"{symbol}-{timeframe}"
            )

            report = detect_gaps(
                fetched_bars,
                timeframe,
                expected_first_open_ms=start_ms,
                expected_last_open_ms=end_ms - step,
            )
            bars = apply_gap_policy(
                fetched_bars, report, policy=config.gap_policy, logger=log
            )
            validate_bars(bars, timeframe, context=f"{symbol}-{timeframe}-final")
            validate_time_bounds(
                bars, start_ms=start_ms, end_ms=end_ms, context=f"{symbol}-{timeframe}"
            )

            key = f"{symbol}:{timeframe}"
            gaps[key] = report.to_dict()
            row_counts[key] = len(bars)
            files.append(write_bars(config.data_root, config.venue, symbol, timeframe, bars))
            log.info(
                "wrote %s %s %s: %d bars, %d gaps",
                config.venue,
                symbol,
                timeframe,
                len(bars),
                report.missing_bars,
            )

    if config.fetch_funding:
        if config.category not in FUNDING_CATEGORIES:
            raise BuildError(
                f"funding is a perpetual-only cash flow; category={config.category!r} has no "
                "funding history. Build it with fetch_funding=False (CLI: --no-funding)."
            )
        for symbol in config.symbols:
            funding = client.fetch_funding(
                symbol, start_ms, end_ms, category=config.category
            )
            if not funding:
                raise VenueError(
                    f"venue returned zero funding rows for {symbol} in "
                    f"[{config.start.isoformat()}, {config.end.isoformat()}]"
                )
            validate_funding(funding, context=f"{symbol}-funding-fetched")
            for row in funding:
                if not (start_ms <= row.funding_time_ms <= end_ms):
                    raise BuildError(f"funding row outside requested range: {row!r}")
            key = f"{symbol}:funding"
            row_counts[key] = len(funding)
            files.append(write_funding(config.data_root, config.venue, symbol, funding))
            log.info("wrote %s %s funding: %d rows", config.venue, symbol, len(funding))

    schema_path = write_schema(config.data_root)
    provenance: dict[str, Any] = {
        "source": "Bybit v5 public REST ({})".format(
            _CATEGORY_LABELS.get(config.category, config.category)
        ),
        "endpoints": {"ohlcv": OHLCV_ENDPOINT, "funding": FUNDING_ENDPOINT},
        "authentication": "none; public endpoints only; no credentials read",
        "probe": [item.to_dict() for item in probe_results],
        "retry": {
            "max_attempts": config.retry_max_attempts,
            "base_delay_s": config.retry_base_delay_s,
            "factor": 2.0,
            "max_delay_s": config.retry_max_delay_s,
            "retry_on": "transport errors, HTTP 429, HTTP 5xx",
        },
        "gap_policy": config.gap_policy,
        "bar_close_time_convention": (
            "close_time_ms = open_time_ms + timeframe_ms; "
            "load() includes a bar iff close_time_ms <= as_of_ms"
        ),
        "toolchain": {
            "python": platform.python_version(),
            "duckdb": duckdb.__version__,
        },
    }
    manifest_path = write_manifest(
        config.data_root,
        venue=config.venue,
        category=config.category,
        start_ms=start_ms,
        end_ms=end_ms,
        files=files,
        gap_policy=config.gap_policy,
        provenance=provenance,
        generated_at_utc=datetime.now(tz=UTC).isoformat().replace("+00:00", "Z"),
    )

    return BuildResult(
        venue=config.venue,
        category=config.category,
        start_utc=config.start.isoformat(),
        end_utc=config.end.isoformat(),
        data_root=str(config.data_root),
        manifest_path=str(manifest_path),
        schema_path=str(schema_path),
        dataset_sha256=dataset_sha256(files),
        files=tuple(files),
        row_counts=row_counts,
        gaps=gaps,
        probe=tuple(item.to_dict() for item in probe_results),
    )


def compare_builds(left: BuildResult, right: BuildResult) -> dict[str, Any]:
    """Compare two builds by partition checksums (not by wall-clock metadata)."""
    def keyed(result: BuildResult) -> dict[str, tuple[str, str]]:
        return {
            entry.path: (entry.sha256_file, entry.sha256_content)
            for entry in result.files
        }

    left_checksums = keyed(left)
    right_checksums = keyed(right)
    differing = sorted(
        path
        for path in set(left_checksums) | set(right_checksums)
        if left_checksums.get(path) != right_checksums.get(path)
    )
    return {
        "identical": not differing and left.dataset_sha256 == right.dataset_sha256,
        "left_dataset_sha256": left.dataset_sha256,
        "right_dataset_sha256": right.dataset_sha256,
        "left_partitions": len(left_checksums),
        "right_partitions": len(right_checksums),
        "differing_partitions": differing,
    }


def reproduce(
    config: PipelineConfig,
    *,
    keep: bool = False,
    logger: logging.Logger | None = None,
) -> dict[str, Any]:
    """Build the same range twice into isolated roots and compare checksums."""
    if keep:
        left_root = Path(tempfile.mkdtemp(prefix="phase2-repro-left-"))
        right_root = Path(tempfile.mkdtemp(prefix="phase2-repro-right-"))
        context = None
    else:
        context = tempfile.TemporaryDirectory(prefix="phase2-repro-")
        left_root = Path(context.name) / "left"
        right_root = Path(context.name) / "right"

    try:
        left = build_dataset(
            PipelineConfig(
                start=config.start,
                end=config.end,
                symbols=config.symbols,
                timeframes=config.timeframes,
                data_root=left_root,
                venue=config.venue,
                category=config.category,
                fetch_funding=config.fetch_funding,
                gap_policy=config.gap_policy,
                retry_max_attempts=config.retry_max_attempts,
                retry_base_delay_s=config.retry_base_delay_s,
                retry_max_delay_s=config.retry_max_delay_s,
            ),
            probe=False,
            logger=logger,
        )
        right = build_dataset(
            PipelineConfig(
                start=config.start,
                end=config.end,
                symbols=config.symbols,
                timeframes=config.timeframes,
                data_root=right_root,
                venue=config.venue,
                category=config.category,
                fetch_funding=config.fetch_funding,
                gap_policy=config.gap_policy,
                retry_max_attempts=config.retry_max_attempts,
                retry_base_delay_s=config.retry_base_delay_s,
                retry_max_delay_s=config.retry_max_delay_s,
            ),
            probe=False,
            logger=logger,
        )
        comparison = compare_builds(left, right)
        comparison["left_root"] = str(left_root)
        comparison["right_root"] = str(right_root)
        return comparison
    finally:
        if context is not None:
            context.cleanup()
