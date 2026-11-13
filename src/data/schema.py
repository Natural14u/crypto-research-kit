"""Schema constants for the local market-data store.

The on-disk schema is *versioned*.  ``SCHEMA_VERSION`` is written into the
manifest and into ``schema.json``; ``load()`` refuses to read a store whose
version it does not understand.  Bump the version whenever a column changes
meaning or a column is added/removed.
"""

from __future__ import annotations

from typing import Any

SCHEMA_VERSION: int = 1

#: Separator used by the on-disk partition layout.
PARTITION_LAYOUT: str = (
    "schema_version=<v>/venue=<venue>/symbol=<symbol>/timeframe=<timeframe>"
)

#: Close-time convention.  This string is persisted so that the semantics of
#: the lookahead bound travel with the data and cannot be re-interpreted later.
CLOSE_TIME_CONVENTION: str = (
    "close_time_ms = open_time_ms + timeframe_ms (exclusive boundary). "
    "A bar is visible at as_of iff close_time_ms <= as_of_ms. "
    "This is intentionally NOT the venue's inclusive last-trade millisecond "
    "(Binance reports closeTime = openTime + interval - 1 ms); the extra "
    "millisecond is irrelevant because all data is aggregated on the open grid."
)

BAR_COLUMNS: dict[str, str] = {
    "open_time_ms": "BIGINT",
    "close_time_ms": "BIGINT",
    "open": "DOUBLE",
    "high": "DOUBLE",
    "low": "DOUBLE",
    "close": "DOUBLE",
    "volume": "DOUBLE",
    "synthetic": "BOOLEAN",
}

FUNDING_COLUMNS: dict[str, str] = {
    "funding_time_ms": "BIGINT",
    "funding_rate": "DOUBLE",
}

#: Human-readable, self-describing schema shipped next to the data.
SCHEMA_DOCUMENT: dict[str, Any] = {
    "schema_version": SCHEMA_VERSION,
    "datasets": {
        "bars": {
            "columns": BAR_COLUMNS,
            "primary_key": ["open_time_ms"],
            "row_semantics": "one OHLCV bar per open_time; volume in base units",
            "time_semantics": CLOSE_TIME_CONVENTION,
        },
        "funding": {
            "columns": FUNDING_COLUMNS,
            "primary_key": ["funding_time_ms"],
            "row_semantics": "one realised funding rate per settlement time",
            "time_semantics": "visible at as_of iff funding_time_ms <= as_of_ms",
        },
    },
    "partition_layout": PARTITION_LAYOUT,
    "checksum": "sha256 over canonical row text (content) and over the parquet file bytes (file)",
    "gap_policy_default": "reject: gaps are reported and the build fails; forward-fill is opt-in only",
}
