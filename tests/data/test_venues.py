"""Retry/backoff and pagination behaviour, exercised without the network."""

from __future__ import annotations

from typing import Any

import pytest
import requests

from src.data.timeframes import timeframe_ms
from src.data.venues import BybitClient, RetryPolicy, VenueError, _get_json

from conftest import hour_ms


class FakeResponse:
    def __init__(
        self,
        status_code: int = 200,
        payload: Any = None,
        *,
        text: str = "",
        headers: dict[str, str] | None = None,
        url: str = "https://example.invalid",
    ) -> None:
        self.status_code = status_code
        self._payload = payload
        self.text = text
        self.headers = headers or {}
        self.url = url

    def json(self) -> Any:
        if isinstance(self._payload, Exception):
            raise self._payload
        return self._payload


class ScriptedSession:
    def __init__(self, script: list[Any]) -> None:
        self.script = list(script)
        self.calls: list[dict[str, Any]] = []

    def get(self, url: str, **kwargs: Any) -> FakeResponse:
        self.calls.append({"url": url, **kwargs})
        if not self.script:
            raise AssertionError("unexpected extra request")
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


class BybitKlineSession:
    """Computes a realistic newest-first kline page for the requested window."""

    def __init__(self, *, step_ms: int = 3_600_000, off_grid: bool = False) -> None:
        self.step_ms = step_ms
        self.off_grid = off_grid
        self.calls: list[dict[str, Any]] = []

    def get(self, url: str, **kwargs: Any) -> FakeResponse:
        params = kwargs["params"]
        self.calls.append({"url": url, **params})
        start = int(params["start"])
        end = int(params["end"])
        rows = []
        value = end
        while value >= start:
            open_ms = value
            if self.off_grid and open_ms == start:
                open_ms = start + 123
            rows.append(
                [
                    str(open_ms),
                    "100.0",
                    "102.0",
                    "98.0",
                    "101.0",
                    "10.0",
                    "1000.0",
                ]
            )
            value -= self.step_ms
        return FakeResponse(
            200, {"retCode": 0, "retMsg": "OK", "result": {"list": rows}}
        )


def test_retries_transport_and_5xx_with_capped_backoff(monkeypatch) -> None:
    sleeps: list[float] = []
    monkeypatch.setattr("src.data.venues.time.sleep", sleeps.append)
    session = ScriptedSession(
        [
            FakeResponse(503, text="busy"),
            requests.ConnectionError("reset"),
            FakeResponse(200, {"ok": True}),
        ]
    )
    policy = RetryPolicy(max_attempts=4, base_delay_s=0.5, factor=2.0, max_delay_s=1.5)

    result = _get_json(session, "https://example.invalid", {}, policy)

    assert result == {"ok": True}
    assert len(session.calls) == 3
    # 0.5, then 1.0 (2.0 would exceed the 1.5s cap)
    assert sleeps == [0.5, 1.0]


def test_403_is_not_retried(monkeypatch) -> None:
    sleeps: list[float] = []
    monkeypatch.setattr("src.data.venues.time.sleep", sleeps.append)
    session = ScriptedSession([FakeResponse(403, text="forbidden")])

    with pytest.raises(VenueError, match="HTTP 403"):
        _get_json(session, "https://example.invalid", {}, RetryPolicy())
    assert len(session.calls) == 1
    assert sleeps == []


def test_exhausted_retries_raise_and_never_return_partial(monkeypatch) -> None:
    monkeypatch.setattr("src.data.venues.time.sleep", lambda _seconds: None)
    session = ScriptedSession([FakeResponse(500, text="down") for _ in range(3)])

    with pytest.raises(VenueError, match="exhausted 3 attempts"):
        _get_json(
            session,
            "https://example.invalid",
            {},
            RetryPolicy(max_attempts=3, base_delay_s=0.0, max_delay_s=0.0),
        )
    assert len(session.calls) == 3


def test_non_object_json_raises() -> None:
    session = ScriptedSession([FakeResponse(200, [1, 2, 3])])
    with pytest.raises(VenueError, match="expected a JSON object"):
        _get_json(session, "https://example.invalid", {}, RetryPolicy())


def test_bybit_pagination_covers_range_without_duplicates() -> None:
    session = BybitKlineSession()
    step = timeframe_ms("1h")
    client = BybitClient(session=session)  # type: ignore[arg-type]
    start, end = hour_ms(0), hour_ms(4)

    bars = client.fetch_ohlcv("BTCUSDT", "1h", start, end)

    assert [bar.open_time_ms for bar in bars] == [hour_ms(h) for h in range(4)]
    assert all(bar.close_time_ms == bar.open_time_ms + step for bar in bars)
    assert len({bar.open_time_ms for bar in bars}) == 4
    assert all(call["start"] >= start and call["end"] <= end - 1 for call in session.calls)


def test_bybit_discards_extra_bar_at_end_boundary() -> None:
    session = BybitKlineSession()
    client = BybitClient(session=session)  # type: ignore[arg-type]
    bars = client.fetch_ohlcv("BTCUSDT", "1h", hour_ms(0), hour_ms(3))
    assert [bar.open_time_ms for bar in bars] == [hour_ms(0), hour_ms(1), hour_ms(2)]


def test_bybit_off_grid_timestamp_raises() -> None:
    session = BybitKlineSession(off_grid=True)
    client = BybitClient(session=session)  # type: ignore[arg-type]
    with pytest.raises(VenueError, match="off-grid"):
        client.fetch_ohlcv("BTCUSDT", "1h", hour_ms(0), hour_ms(3))


class BybitFundingSession:
    def __init__(self, timestamps: list[int]) -> None:
        self.timestamps = timestamps
        self.calls: list[dict[str, Any]] = []

    def get(self, url: str, **kwargs: Any) -> FakeResponse:
        params = kwargs["params"]
        self.calls.append({"url": url, **params})
        start = int(params["startTime"])
        end = int(params["endTime"])
        rows = [
            {
                "symbol": params["symbol"],
                "fundingRate": "0.0001",
                "fundingRateTimestamp": str(ts),
            }
            for ts in sorted(self.timestamps, reverse=True)
            if start <= ts <= end
        ]
        return FakeResponse(200, {"retCode": 0, "result": {"list": rows}})


def test_bybit_funding_is_filtered_and_sorted() -> None:
    session = BybitFundingSession(
        [hour_ms(0), hour_ms(8), hour_ms(16), hour_ms(0, day=2)]
    )
    client = BybitClient(session=session)  # type: ignore[arg-type]
    rows = client.fetch_funding("BTCUSDT", hour_ms(4), hour_ms(20))
    assert [row.funding_time_ms for row in rows] == [hour_ms(8), hour_ms(16)]


def test_bybit_retcode_error_raises() -> None:
    session = ScriptedSession(
        [FakeResponse(200, {"retCode": 10001, "retMsg": "bad symbol", "result": {}})]
    )
    client = BybitClient(session=session)  # type: ignore[arg-type]
    with pytest.raises(VenueError, match="retCode=10001"):
        client.fetch_ohlcv("NOPE", "1h", hour_ms(0), hour_ms(2))


def test_bybit_pagination_advances_by_page_not_by_bar() -> None:
    """Regression: cursor used to advance one bar per request.

    With a 1000-bar page limit, a 2500-bar range must cost <= 3 requests.  The
    original implementation advanced ``cursor`` to ``oldest_open + step``; since
    Bybit serves the LATEST ``limit`` bars of the ``[start, end]`` window, the
    oldest bar always equalled the current cursor, so the cursor moved one bar
    per request and a 6.5-year 1h backfill became ~57k requests instead of ~57.
    """
    from math import ceil

    step = timeframe_ms("1h")
    session = BybitKlineSession()
    client = BybitClient(session=session)  # type: ignore[arg-type]
    n_bars = 2500
    base = hour_ms(0)
    start = base
    end = base + n_bars * step

    bars = client.fetch_ohlcv("BTCUSDT", "1h", start, end)

    assert len(bars) == n_bars
    assert [b.open_time_ms for b in bars] == [base + h * step for h in range(n_bars)]
    assert len(session.calls) <= ceil(n_bars / BybitClient.PAGE_LIMIT), (
        f"pagination used {len(session.calls)} requests for {n_bars} bars; "
        f"expected <= {ceil(n_bars / BybitClient.PAGE_LIMIT)}"
    )
    for call in session.calls:
        assert int(call["start"]) >= start
        assert int(call["end"]) <= end - 1


def test_bybit_short_page_does_not_silently_truncate() -> None:
    """An exchange outage must surface as a gap, not a truncated range.

    The old code treated any short page as end-of-data and ``break``-ed, which
    would silently drop the rest of the requested range.
    """
    step = timeframe_ms("1h")
    base = hour_ms(0)
    hole_lo = base + 1000 * step
    hole_hi = base + 1100 * step

    class HoleSession(BybitKlineSession):
        """Drops the 100 hours in [hole_lo, hole_hi) to simulate an outage."""

        def get(self, url: str, **kwargs: Any) -> FakeResponse:
            response = super().get(url, **kwargs)
            rows = response._payload["result"]["list"]  # type: ignore[index]
            response._payload["result"]["list"] = [  # type: ignore[index]
                row for row in rows if not (hole_lo <= int(row[0]) < hole_hi)
            ]
            return response

    session = HoleSession()
    client = BybitClient(session=session)  # type: ignore[arg-type]
    n_bars = 2500

    bars = client.fetch_ohlcv("BTCUSDT", "1h", base, base + n_bars * step)

    # The 100 missing hours must be absent (gap detection reports them) but the
    # bars after the hole must still be fetched.
    assert len(bars) == n_bars - 100
    assert bars[-1].open_time_ms == base + (n_bars - 1) * step
    assert hole_lo not in {b.open_time_ms for b in bars}


def test_bybit_pre_listing_window_does_not_abort_the_build() -> None:
    """An empty page before the listing date must not mean end-of-data.

    ETHUSDT linear perps listed after BTCUSDT, so a backfill starting at BTC's
    listing date hits empty pages for months.  Aborting there produced
    ``venue returned zero bars``; leaping forward must reach the live data and
    leave the pre-listing period to gap detection as a leading gap.
    """
    from math import ceil

    step = timeframe_ms("1h")
    base = hour_ms(0)
    listing = base + 5000 * step
    n_bars = 6000

    class LateListingSession(BybitKlineSession):
        def get(self, url: str, **kwargs: Any) -> FakeResponse:
            response = super().get(url, **kwargs)
            rows = response._payload["result"]["list"]  # type: ignore[index]
            response._payload["result"]["list"] = [  # type: ignore[index]
                row for row in rows if int(row[0]) >= listing
            ]
            return response

    session = LateListingSession()
    client = BybitClient(session=session)  # type: ignore[arg-type]

    bars = client.fetch_ohlcv("BTCUSDT", "1h", base, base + n_bars * step)

    assert len(bars) == n_bars - 5000
    assert bars[0].open_time_ms == listing
    assert bars[-1].open_time_ms == base + (n_bars - 1) * step
    # leaping must not degenerate into one request per skipped page
    assert len(session.calls) <= 3 * ceil((n_bars - 5000) / BybitClient.PAGE_LIMIT) + 16
