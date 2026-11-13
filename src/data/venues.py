"""Venue adapters and the mandatory reachability probe.

Production source: **Bybit v5 linear perpetual futures** (public, no auth).
The probe result is persisted in the manifest so the provenance of every build
travels with the data.

Retry policy: bounded exponential backoff with a hard cap.  A request either
returns data, or raises :class:`VenueError` after the cap.  There is no code
path that silently returns a partial page.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Mapping, Sequence

import requests

from .timeframes import (
    BYBIT_INTERVAL,
    UTC,
    normalize_timeframe,
    timeframe_ms,
)
from .types import Bar, FundingRate

LOGGER = logging.getLogger(__name__)

USER_AGENT = "crypto-trading-team/phase2-data-pipeline (research; public endpoints)"


class VenueError(RuntimeError):
    """A venue request failed, or returned data that cannot be trusted."""


@dataclass(frozen=True, slots=True)
class RetryPolicy:
    """Bounded exponential backoff.

    ``max_attempts=6`` with ``base=0.5s`` and ``factor=2`` gives delays of
    0.5, 1, 2, 4, 8 seconds; ``max_delay_s=8`` is the documented cap.  A
    ``Retry-After`` header is honoured when it is below the cap.
    """

    max_attempts: int = 6
    base_delay_s: float = 0.5
    factor: float = 2.0
    max_delay_s: float = 8.0
    connect_timeout_s: float = 10.0
    read_timeout_s: float = 30.0

    def delay_for(self, attempt: int, retry_after_s: float | None = None) -> float:
        exponential = self.base_delay_s * (self.factor ** (attempt - 1))
        delay = min(self.max_delay_s, exponential)
        if retry_after_s is not None:
            delay = min(self.max_delay_s, max(delay, retry_after_s))
        return delay


@dataclass(frozen=True, slots=True)
class ProbeResult:
    name: str
    url: str
    params: dict[str, Any]
    status_code: int | None
    ok: bool
    latency_ms: float
    body_bytes: int
    checked_at_utc: str
    snippet: str
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "url": self.url,
            "params": self.params,
            "status_code": self.status_code,
            "ok": self.ok,
            "latency_ms": round(self.latency_ms, 2),
            "body_bytes": self.body_bytes,
            "checked_at_utc": self.checked_at_utc,
            "snippet": self.snippet,
            "error": self.error,
        }


#: Endpoints probed before every build.  The Binance entries are kept because
#: the project observed an HTTP 403 from this host in an earlier run; recording
#: the current status is part of the provenance, not an assumption.
PROBE_TARGETS: tuple[tuple[str, str, dict[str, Any]], ...] = (
    (
        "binance-spot-klines",
        "https://api.binance.com/api/v3/klines",
        {"symbol": "BTCUSDT", "interval": "1h", "limit": 2},
    ),
    (
        "binance-usdm-klines",
        "https://fapi.binance.com/fapi/v1/klines",
        {"symbol": "BTCUSDT", "interval": "1h", "limit": 2},
    ),
    (
        "binance-usdm-funding",
        "https://fapi.binance.com/fapi/v1/fundingRate",
        {"symbol": "BTCUSDT", "limit": 2},
    ),
    (
        "bybit-linear-klines",
        "https://api.bybit.com/v5/market/kline",
        {"category": "linear", "symbol": "BTCUSDT", "interval": "60", "limit": 2},
    ),
    (
        "bybit-linear-funding",
        "https://api.bybit.com/v5/market/funding/history",
        {"category": "linear", "symbol": "BTCUSDT", "limit": 2},
    ),
    (
        "okx-swap-candles",
        "https://www.okx.com/api/v5/market/candles",
        {"instId": "BTC-USDT-SWAP", "bar": "1H", "limit": 2},
    ),
    (
        "kraken-futures-candles",
        "https://futures.kraken.com/derivatives/api/v3/candles",
        {"symbol": "PF_XBTUSD", "interval": "1h"},
    ),
    (
        "coinbase-candles",
        "https://api.exchange.coinbase.com/products/BTC-USD/candles",
        {"granularity": 3600},
    ),
)


def _checked_at() -> str:
    return datetime.now(tz=UTC).isoformat().replace("+00:00", "Z")


def probe_venues(
    targets: Sequence[tuple[str, str, dict[str, Any]]] = PROBE_TARGETS,
    *,
    timeout_s: float = 20.0,
) -> list[ProbeResult]:
    """Probe each public endpoint once and record status, latency and a snippet.

    This is deliberately *not* retried: the purpose is to capture what a single
    request sees from this host at this moment.
    """
    results: list[ProbeResult] = []
    for name, url, params in targets:
        checked_at = _checked_at()
        started = time.monotonic()
        try:
            response = requests.get(
                url,
                params=params,
                timeout=(10.0, timeout_s),
                headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            )
            elapsed_ms = (time.monotonic() - started) * 1000
            body = response.content or b""
            results.append(
                ProbeResult(
                    name=name,
                    url=url,
                    params=dict(params),
                    status_code=response.status_code,
                    ok=200 <= response.status_code < 300,
                    latency_ms=elapsed_ms,
                    body_bytes=len(body),
                    checked_at_utc=checked_at,
                    snippet=body[:240].decode("utf-8", "replace"),
                )
            )
        except requests.RequestException as exc:
            elapsed_ms = (time.monotonic() - started) * 1000
            results.append(
                ProbeResult(
                    name=name,
                    url=url,
                    params=dict(params),
                    status_code=None,
                    ok=False,
                    latency_ms=elapsed_ms,
                    body_bytes=0,
                    checked_at_utc=checked_at,
                    snippet="",
                    error=f"{type(exc).__name__}: {exc}",
                )
            )
    return results


def _retry_after_seconds(response: requests.Response) -> float | None:
    raw = response.headers.get("Retry-After")
    if not raw:
        return None
    try:
        return max(0.0, float(raw))
    except ValueError:
        return None


def _get_json(
    session: requests.Session,
    url: str,
    params: Mapping[str, Any],
    policy: RetryPolicy,
) -> dict[str, Any]:
    """GET JSON with capped exponential backoff.

    Retries only transport errors, HTTP 429 and 5xx.  4xx other than 429 is a
    permanent client error and raises immediately (retrying a 403 would just
    hammer a WAF).
    """
    last_error = "unknown error"
    for attempt in range(1, policy.max_attempts + 1):
        try:
            response = session.get(
                url,
                params=dict(params),
                timeout=(policy.connect_timeout_s, policy.read_timeout_s),
                headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            )
        except requests.RequestException as exc:
            last_error = f"{type(exc).__name__}: {exc}"
            retryable = True
            retry_after = None
        else:
            if 200 <= response.status_code < 300:
                try:
                    payload = response.json()
                except ValueError as exc:
                    raise VenueError(f"non-JSON response from {response.url}: {exc}") from exc
                if not isinstance(payload, dict):
                    raise VenueError(
                        f"expected a JSON object from {response.url}, got {type(payload).__name__}"
                    )
                return payload
            last_error = (
                f"HTTP {response.status_code} from {response.url}: "
                f"{response.text[:300]!r}"
            )
            retryable = response.status_code == 429 or 500 <= response.status_code < 600
            retry_after = _retry_after_seconds(response)
            if not retryable:
                raise VenueError(last_error)

        if attempt >= policy.max_attempts:
            break
        delay = policy.delay_for(attempt, retry_after)
        LOGGER.warning(
            "venue request failed (attempt %d/%d): %s; retrying in %.2fs (cap %.2fs)",
            attempt,
            policy.max_attempts,
            last_error,
            delay,
            policy.max_delay_s,
        )
        time.sleep(delay)
    raise VenueError(
        f"venue request exhausted {policy.max_attempts} attempts (cap "
        f"{policy.max_delay_s:.1f}s): {last_error}"
    )


class BybitClient:
    """Bybit v5 public linear-perpetual client (OHLCV + funding history)."""

    NAME = "bybit"
    BASE_URL = "https://api.bybit.com"
    PAGE_LIMIT = 1000
    FUNDING_PAGE_LIMIT = 200

    def __init__(
        self,
        *,
        base_url: str = BASE_URL,
        retry: RetryPolicy | None = None,
        session: requests.Session | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.retry = retry or RetryPolicy()
        self._session = session or requests.Session()

    def _get(self, path: str, params: Mapping[str, Any]) -> dict[str, Any]:
        payload = _get_json(self._session, f"{self.base_url}{path}", params, self.retry)
        ret_code = payload.get("retCode")
        if ret_code != 0:
            raise VenueError(
                f"Bybit error retCode={ret_code} retMsg={payload.get('retMsg')!r} "
                f"for {path} {dict(params)}"
            )
        result = payload.get("result")
        if not isinstance(result, dict):
            raise VenueError(f"Bybit response missing object 'result' for {path}")
        return result

    def fetch_ohlcv(
        self,
        symbol: str,
        timeframe: str,
        start_ms: int,
        end_ms: int,
        *,
        category: str = "linear",
    ) -> list[Bar]:
        """Fetch exactly ``[start_ms, end_ms)`` on the open-time grid.

        Pagination is bounded by the configured range; a bar whose open time is
        ``>= end_ms`` is never requested and is discarded if the venue returns
        it.  The venue returns newest-first pages, so results are re-sorted.
        """
        if end_ms <= start_ms:
            raise ValueError("end_ms must be greater than start_ms")
        canonical = normalize_timeframe(timeframe)
        step = timeframe_ms(canonical)
        interval = BYBIT_INTERVAL[canonical]

        collected: dict[int, Bar] = {}
        cursor = start_ms
        pages = 0
        # An empty page does NOT mean the range is exhausted: it usually means
        # we are sitting before the instrument's listing date (e.g. ETHUSDT
        # linear perps listed after the requested start).  Skip forward by
        # exactly the requested window: that is provably safe (a full
        # PAGE_LIMIT-slot window came back empty, so nothing was skipped) and a
        # few months of pre-listing history costs only a handful of requests.
        # Whatever remains missing is reported by gap detection, never assumed.
        while cursor < end_ms:
            pages += 1
            if pages > 10_000:
                raise VenueError("pagination exceeded 10000 pages; refusing to continue")
            page_end = min(end_ms - step, cursor + step * (self.PAGE_LIMIT - 1))
            expected_rows = max(1, (page_end - cursor) // step + 1)
            result = self._get(
                "/v5/market/kline",
                {
                    "category": category,
                    "symbol": symbol,
                    "interval": interval,
                    "start": cursor,
                    "end": page_end,
                    "limit": min(self.PAGE_LIMIT, expected_rows),
                },
            )
            rows = result.get("list") or []
            if not rows:
                cursor = min(page_end + step, end_ms)
                continue
            newest_open: int | None = None
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) < 6:
                    raise VenueError(f"malformed Bybit kline row for {symbol}: {row!r}")
                open_ms = int(row[0])
                if open_ms % step != 0:
                    raise VenueError(
                        f"Bybit returned an off-grid open time {open_ms} for {symbol} "
                        f"{canonical}; expected a multiple of {step} ms"
                    )
                newest_open = open_ms if newest_open is None else max(newest_open, open_ms)
                if start_ms <= open_ms < end_ms:
                    collected[open_ms] = Bar(
                        open_time_ms=open_ms,
                        close_time_ms=open_ms + step,
                        open=float(row[1]),
                        high=float(row[2]),
                        low=float(row[3]),
                        close=float(row[4]),
                        volume=float(row[5]),
                    )
            # Bybit returns newest-first and, for a ``start``+``end`` window,
            # serves the LATEST ``limit`` bars inside it.  Advancing by the
            # *oldest* bar therefore re-fetched ~one page per bar (a 6.5-year
            # 1h backfill became ~57k requests instead of ~57).  Advance past
            # the newest bar actually seen instead.
            #
            # A short page is deliberately NOT treated as the end of data: it
            # is most often an exchange outage.  Stopping here would silently
            # truncate the requested range; continuing lets gap detection
            # report the hole.
            if newest_open is None or newest_open + step <= cursor:
                raise VenueError(
                    f"pagination made no progress for {symbol} {canonical} at {cursor}"
                )
            cursor = newest_open + step

        return [collected[key] for key in sorted(collected)]

    def fetch_funding(
        self,
        symbol: str,
        start_ms: int,
        end_ms: int,
        *,
        category: str = "linear",
    ) -> list[FundingRate]:
        """Fetch realised funding settlements in the inclusive ``[start, end]``."""
        if end_ms < start_ms:
            raise ValueError("end_ms must be >= start_ms")
        collected: dict[int, FundingRate] = {}
        cursor_end = end_ms
        pages = 0
        while True:
            pages += 1
            if pages > 10_000:
                raise VenueError("funding pagination exceeded 10000 pages")
            result = self._get(
                "/v5/market/funding/history",
                {
                    "category": category,
                    "symbol": symbol,
                    "startTime": start_ms,
                    "endTime": cursor_end,
                    "limit": self.FUNDING_PAGE_LIMIT,
                },
            )
            rows = result.get("list") or []
            if not rows:
                break
            oldest_ts: int | None = None
            for row in rows:
                if not isinstance(row, dict):
                    raise VenueError(f"malformed Bybit funding row for {symbol}: {row!r}")
                ts = int(row["fundingRateTimestamp"])
                oldest_ts = ts if oldest_ts is None else min(oldest_ts, ts)
                if start_ms <= ts <= end_ms:
                    collected[ts] = FundingRate(
                        funding_time_ms=ts,
                        funding_rate=float(row["fundingRate"]),
                    )
            if len(rows) < self.FUNDING_PAGE_LIMIT:
                break
            if oldest_ts is None or oldest_ts <= start_ms:
                break
            cursor_end = oldest_ts - 1

        return [collected[key] for key in sorted(collected)]
