"""Deterministic local Parquet store with a self-describing manifest.

Layout (partitioned by venue / symbol / timeframe)::

    <root>/schema.json
    <root>/manifest.json
    <root>/schema_version=1/venue=bybit/symbol=BTCUSDT/timeframe=1h/bars.parquet
    <root>/schema_version=1/venue=bybit/symbol=BTCUSDT/funding/funding.parquet

Two checksums are recorded for every partition:

* ``sha256_content`` — hash of canonical row text.  Stable across Parquet
  writer versions and row-group layouts.
* ``sha256_file`` — hash of the Parquet bytes.  DuckDB's writer is
  deterministic for identical input (single thread, preserved insertion order),
  and the test suite proves this by writing twice.
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Sequence

import duckdb

from .schema import CLOSE_TIME_CONVENTION, SCHEMA_DOCUMENT, SCHEMA_VERSION
from .timeframes import normalize_timeframe
from .types import Bar, FundingRate


class StoreError(RuntimeError):
    """The local store is missing, incomplete, or fails verification."""


class SchemaVersionError(StoreError):
    """The store was written with a schema version this code cannot read."""


@dataclass(frozen=True, slots=True)
class FileEntry:
    kind: str
    symbol: str
    timeframe: str | None
    path: str
    rows: int
    first_time_ms: int
    last_time_ms: int
    sha256_file: str
    sha256_content: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "symbol": self.symbol,
            "timeframe": self.timeframe,
            "path": self.path,
            "rows": self.rows,
            "first_time_ms": self.first_time_ms,
            "last_time_ms": self.last_time_ms,
            "sha256_file": self.sha256_file,
            "sha256_content": self.sha256_content,
        }

    def checksum_payload(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "symbol": self.symbol,
            "timeframe": self.timeframe,
            "path": self.path,
            "rows": self.rows,
            "sha256_file": self.sha256_file,
            "sha256_content": self.sha256_content,
        }


def _safe_component(value: str, *, field: str) -> str:
    if not value or value in {".", ".."} or "/" in value or "\\" in value:
        raise StoreError(f"unsafe {field} component: {value!r}")
    return value


def version_root(root: Path) -> Path:
    return Path(root) / f"schema_version={SCHEMA_VERSION}"


def bars_path(root: Path, venue: str, symbol: str, timeframe: str) -> Path:
    return (
        version_root(root)
        / f"venue={_safe_component(venue, field='venue')}"
        / f"symbol={_safe_component(symbol, field='symbol')}"
        / f"timeframe={_safe_component(normalize_timeframe(timeframe), field='timeframe')}"
        / "bars.parquet"
    )


def funding_path(root: Path, venue: str, symbol: str) -> Path:
    return (
        version_root(root)
        / f"venue={_safe_component(venue, field='venue')}"
        / f"symbol={_safe_component(symbol, field='symbol')}"
        / "funding"
        / "funding.parquet"
    )


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def bars_content_sha256(bars: Sequence[Bar]) -> str:
    digest = hashlib.sha256()
    for bar in sorted(bars, key=lambda item: item.open_time_ms):
        digest.update(bar.content_line().encode("utf-8"))
        digest.update(b"\n")
    return digest.hexdigest()


def funding_content_sha256(funding: Sequence[FundingRate]) -> str:
    digest = hashlib.sha256()
    for row in sorted(funding, key=lambda item: item.funding_time_ms):
        digest.update(row.content_line().encode("utf-8"))
        digest.update(b"\n")
    return digest.hexdigest()


def _connect() -> duckdb.DuckDBPyConnection:
    connection = duckdb.connect(database=":memory:")
    connection.execute("SET threads=1")
    connection.execute("SET preserve_insertion_order=true")
    connection.execute("SET TimeZone='UTC'")
    return connection


def _sql_literal(path: Path) -> str:
    return "'" + str(path).replace("'", "''") + "'"


def _atomic_parquet_write(
    destination: Path,
    create_sql: str,
    insert_sql: str,
    rows: Iterable[tuple[Any, ...]],
    order_sql: str,
) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".tmp")
    if temporary.exists():
        temporary.unlink()
    connection = _connect()
    try:
        connection.execute(create_sql)
        connection.executemany(insert_sql, list(rows))
        connection.execute(
            f"COPY (SELECT * FROM data ORDER BY {order_sql}) TO {_sql_literal(temporary)} "
            "(FORMAT PARQUET, COMPRESSION ZSTD, ROW_GROUP_SIZE 100000)"
        )
    finally:
        connection.close()
    os.replace(temporary, destination)


def write_bars(root: Path, venue: str, symbol: str, timeframe: str, bars: Sequence[Bar]) -> FileEntry:
    if not bars:
        raise StoreError(f"refusing to write an empty bars partition for {symbol} {timeframe}")
    path = bars_path(root, venue, symbol, timeframe)
    ordered = sorted(bars, key=lambda item: item.open_time_ms)
    _atomic_parquet_write(
        path,
        "CREATE TABLE data(open_time_ms BIGINT, close_time_ms BIGINT, open DOUBLE, "
        "high DOUBLE, low DOUBLE, close DOUBLE, volume DOUBLE, synthetic BOOLEAN)",
        "INSERT INTO data VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            (
                bar.open_time_ms,
                bar.close_time_ms,
                bar.open,
                bar.high,
                bar.low,
                bar.close,
                bar.volume,
                bar.synthetic,
            )
            for bar in ordered
        ),
        "open_time_ms",
    )
    return FileEntry(
        kind="bars",
        symbol=symbol,
        timeframe=normalize_timeframe(timeframe),
        path=path.relative_to(root).as_posix(),
        rows=len(ordered),
        first_time_ms=ordered[0].open_time_ms,
        last_time_ms=ordered[-1].close_time_ms,
        sha256_file=_sha256_file(path),
        sha256_content=bars_content_sha256(ordered),
    )


def write_funding(
    root: Path, venue: str, symbol: str, funding: Sequence[FundingRate]
) -> FileEntry:
    if not funding:
        raise StoreError(f"refusing to write an empty funding partition for {symbol}")
    path = funding_path(root, venue, symbol)
    ordered = sorted(funding, key=lambda item: item.funding_time_ms)
    _atomic_parquet_write(
        path,
        "CREATE TABLE data(funding_time_ms BIGINT, funding_rate DOUBLE)",
        "INSERT INTO data VALUES (?, ?)",
        ((row.funding_time_ms, row.funding_rate) for row in ordered),
        "funding_time_ms",
    )
    return FileEntry(
        kind="funding",
        symbol=symbol,
        timeframe=None,
        path=path.relative_to(root).as_posix(),
        rows=len(ordered),
        first_time_ms=ordered[0].funding_time_ms,
        last_time_ms=ordered[-1].funding_time_ms,
        sha256_file=_sha256_file(path),
        sha256_content=funding_content_sha256(ordered),
    )


def read_bars(path: Path) -> tuple[Bar, ...]:
    if not Path(path).exists():
        raise StoreError(f"bars partition not found: {path}")
    connection = _connect()
    try:
        rows = connection.execute(
            "SELECT open_time_ms, close_time_ms, open, high, low, close, volume, synthetic "
            f"FROM read_parquet({_sql_literal(Path(path))}) ORDER BY open_time_ms"
        ).fetchall()
    finally:
        connection.close()
    return tuple(
        Bar(
            open_time_ms=int(row[0]),
            close_time_ms=int(row[1]),
            open=float(row[2]),
            high=float(row[3]),
            low=float(row[4]),
            close=float(row[5]),
            volume=float(row[6]),
            synthetic=bool(row[7]),
        )
        for row in rows
    )


def read_funding(path: Path) -> tuple[FundingRate, ...]:
    if not Path(path).exists():
        raise StoreError(f"funding partition not found: {path}")
    connection = _connect()
    try:
        rows = connection.execute(
            f"SELECT funding_time_ms, funding_rate FROM read_parquet({_sql_literal(Path(path))}) "
            "ORDER BY funding_time_ms"
        ).fetchall()
    finally:
        connection.close()
    return tuple(
        FundingRate(funding_time_ms=int(row[0]), funding_rate=float(row[1])) for row in rows
    )


def dataset_sha256(files: Sequence[FileEntry]) -> str:
    payload = [entry.checksum_payload() for entry in sorted(files, key=lambda item: item.path)]
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def _atomic_json_write(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    text = json.dumps(payload, sort_keys=True, indent=2) + "\n"
    temporary.write_text(text, encoding="utf-8")
    os.replace(temporary, path)


def write_schema(root: Path) -> Path:
    path = Path(root) / "schema.json"
    _atomic_json_write(path, SCHEMA_DOCUMENT)
    return path


def write_manifest(
    root: Path,
    *,
    venue: str,
    category: str,
    start_ms: int,
    end_ms: int,
    files: Sequence[FileEntry],
    gap_policy: str,
    provenance: dict[str, Any],
    generated_at_utc: str,
) -> Path:
    path = Path(root) / "manifest.json"
    payload = {
        "schema_version": SCHEMA_VERSION,
        "generated_at_utc": generated_at_utc,
        "dataset_sha256": dataset_sha256(files),
        "venue": venue,
        "category": category,
        "range": {"start_ms": start_ms, "end_ms": end_ms},
        "bar_close_time_convention": CLOSE_TIME_CONVENTION,
        "gap_policy": gap_policy,
        "files": [entry.to_dict() for entry in sorted(files, key=lambda item: item.path)],
        "provenance": provenance,
    }
    _atomic_json_write(path, payload)
    return path


def read_manifest(root: Path) -> dict[str, Any]:
    path = Path(root) / "manifest.json"
    if not path.exists():
        raise StoreError(f"manifest not found: {path}")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise StoreError(f"manifest is not valid JSON: {exc}") from exc
    if not isinstance(payload, dict):
        raise StoreError("manifest root must be a JSON object")
    version = payload.get("schema_version")
    if version != SCHEMA_VERSION:
        raise SchemaVersionError(
            f"store schema_version={version!r}, this code supports {SCHEMA_VERSION}"
        )
    return payload


def manifest_entries(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    files = manifest.get("files")
    if not isinstance(files, list):
        raise StoreError("manifest.files must be a list")
    return files


def verify_store(root: Path) -> list[str]:
    """Recompute every checksum and return a list of human-readable problems."""
    root = Path(root)
    manifest = read_manifest(root)
    problems: list[str] = []
    files = manifest_entries(manifest)
    if not files:
        problems.append("manifest lists no files")

    listed_paths: set[str] = set()
    entries: list[FileEntry] = []
    for raw in files:
        try:
            entry = FileEntry(
                kind=str(raw["kind"]),
                symbol=str(raw["symbol"]),
                timeframe=raw.get("timeframe"),
                path=str(raw["path"]),
                rows=int(raw["rows"]),
                first_time_ms=int(raw["first_time_ms"]),
                last_time_ms=int(raw["last_time_ms"]),
                sha256_file=str(raw["sha256_file"]),
                sha256_content=str(raw["sha256_content"]),
            )
        except (KeyError, TypeError, ValueError) as exc:
            problems.append(f"malformed manifest entry {raw!r}: {exc}")
            continue
        entries.append(entry)
        listed_paths.add(entry.path)
        path = root / entry.path
        if not path.exists():
            problems.append(f"missing file: {entry.path}")
            continue
        actual_file = _sha256_file(path)
        if actual_file != entry.sha256_file:
            problems.append(
                f"file checksum mismatch for {entry.path}: {actual_file} != {entry.sha256_file}"
            )
        if entry.kind == "bars":
            if entry.timeframe is None:
                problems.append(f"bars entry lacks timeframe: {entry.path}")
                continue
            bar_rows = read_bars(path)
            if len(bar_rows) != entry.rows:
                problems.append(
                    f"row count mismatch for {entry.path}: {len(bar_rows)} != {entry.rows}"
                )
            content = bars_content_sha256(bar_rows)
        elif entry.kind == "funding":
            funding_rows = read_funding(path)
            if len(funding_rows) != entry.rows:
                problems.append(
                    f"row count mismatch for {entry.path}: {len(funding_rows)} != {entry.rows}"
                )
            content = funding_content_sha256(funding_rows)
        else:
            problems.append(f"unknown entry kind {entry.kind!r} for {entry.path}")
            continue
        if content != entry.sha256_content:
            problems.append(
                f"content checksum mismatch for {entry.path}: {content} != {entry.sha256_content}"
            )

    expected_dataset = dataset_sha256(entries)
    if expected_dataset != manifest.get("dataset_sha256"):
        problems.append(
            f"dataset checksum mismatch: {expected_dataset} != {manifest.get('dataset_sha256')}"
        )

    actual_parquet = {
        path.relative_to(root).as_posix()
        for path in version_root(root).rglob("*.parquet")
    }
    for orphan in sorted(actual_parquet - listed_paths):
        problems.append(f"unlisted parquet file (stale partition): {orphan}")
    return problems
