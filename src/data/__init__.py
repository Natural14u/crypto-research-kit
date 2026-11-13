"""Phase-2 market data pipeline: lookahead-proof OHLCV + funding.

Public surface
--------------
``load(symbol, timeframe, start, end, as_of)``
    Point-in-time read.  No bar with ``close_time > as_of`` can be returned.

``build_dataset(PipelineConfig(...))``
    Probe venue, fetch the configured closed range, validate, detect gaps and
    write a versioned Parquet store with a checksum manifest.

``SCHEMA_VERSION``
    Version of the on-disk schema (currently :data:`src.data.schema.SCHEMA_VERSION`).
"""

from __future__ import annotations

from .basis import (
    AlignedPair,
    BasisError,
    BasisSeries,
    align_spot_perp,
    basis_bps,
    basis_summary,
    rolling_sigma,
    to_basis_series,
    widening_events,
)
from .config import (
    DEFAULT_DATA_ROOT,
    DEFAULT_END,
    DEFAULT_START,
    DEFAULT_SYMBOLS,
    DEFAULT_TIMEFRAMES,
    DEFAULT_VENUE,
    PipelineConfig,
)
from .gaps import GapDetectedError, GapPolicy, apply_gap_policy, detect_gaps
from .integrity import IntegrityError, validate_bars, validate_funding
from .loader import (
    DEFAULT_PERP_DATA_ROOT,
    DEFAULT_SPOT_DATA_ROOT,
    DataNotFoundError,
    load,
    load_basis,
    load_summary,
)
from .pipeline import (
    BuildError,
    BuildResult,
    build_dataset,
    compare_builds,
    reproduce,
)
from .schema import CLOSE_TIME_CONVENTION, SCHEMA_VERSION
from .store import SchemaVersionError, StoreError, read_manifest, verify_store
from .types import Bar, FundingRate, Gap, GapReport, MarketData
from .venues import BybitClient, ProbeResult, RetryPolicy, VenueError, probe_venues

__all__ = [
    "AlignedPair",
    "Bar",
    "BasisError",
    "BasisSeries",
    "BuildError",
    "BuildResult",
    "BybitClient",
    "CLOSE_TIME_CONVENTION",
    "DEFAULT_DATA_ROOT",
    "DEFAULT_END",
    "DEFAULT_PERP_DATA_ROOT",
    "DEFAULT_SPOT_DATA_ROOT",
    "DEFAULT_START",
    "DEFAULT_SYMBOLS",
    "DEFAULT_TIMEFRAMES",
    "DEFAULT_VENUE",
    "DataNotFoundError",
    "FundingRate",
    "Gap",
    "GapDetectedError",
    "GapPolicy",
    "GapReport",
    "IntegrityError",
    "MarketData",
    "PipelineConfig",
    "ProbeResult",
    "RetryPolicy",
    "SCHEMA_VERSION",
    "SchemaVersionError",
    "StoreError",
    "VenueError",
    "align_spot_perp",
    "apply_gap_policy",
    "basis_bps",
    "basis_summary",
    "build_dataset",
    "compare_builds",
    "detect_gaps",
    "load",
    "load_basis",
    "load_summary",
    "probe_venues",
    "read_manifest",
    "reproduce",
    "rolling_sigma",
    "to_basis_series",
    "validate_bars",
    "validate_funding",
    "verify_store",
    "widening_events",
]
