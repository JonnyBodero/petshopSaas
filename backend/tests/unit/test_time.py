from datetime import UTC, date, datetime, timedelta

import pytest

from app.core.time import (
    ensure_utc,
    local_day_utc_bounds,
    local_midnight_utc,
    local_period_utc_bounds,
    to_local,
    to_local_iso,
    today_in_timezone,
    utc_now,
    validate_timezone,
)


def test_validate_timezone_accepts_iana_names() -> None:
    assert str(validate_timezone("America/Sao_Paulo")) == "America/Sao_Paulo"
    assert str(validate_timezone("UTC")) == "UTC"


@pytest.mark.parametrize(
    "invalid_timezone",
    ["", "   ", "Invalid/Zone", "../etc/passwd", "/etc/localtime", "America/NotReal"],
)
def test_validate_timezone_rejects_invalid_values(invalid_timezone: str) -> None:
    with pytest.raises(ValueError):
        validate_timezone(invalid_timezone)


def test_ensure_utc_converts_aware_and_rejects_naive() -> None:
    local = datetime(2026, 12, 25, 10, 0, tzinfo=validate_timezone("America/Sao_Paulo"))
    assert ensure_utc(local) == datetime(2026, 12, 25, 13, 0, tzinfo=UTC)
    with pytest.raises(ValueError):
        ensure_utc(datetime(2026, 12, 25, 10, 0))


def test_to_local_and_iso_use_tenant_offset() -> None:
    instant = datetime(2026, 12, 25, 13, 0, tzinfo=UTC)
    assert to_local(instant, "America/Sao_Paulo").hour == 10
    assert to_local_iso(instant, "America/Sao_Paulo") == "2026-12-25T10:00:00-03:00"
    assert to_local_iso(instant, "America/Manaus") == "2026-12-25T09:00:00-04:00"


def test_local_day_bounds_convert_to_utc_half_open_range() -> None:
    start, end = local_day_utc_bounds(date(2026, 12, 25), "America/Sao_Paulo")
    assert start == datetime(2026, 12, 25, 3, 0, tzinfo=UTC)
    assert end == datetime(2026, 12, 26, 3, 0, tzinfo=UTC)
    assert end - start == timedelta(days=1)


def test_local_day_bounds_handle_other_offset() -> None:
    start, end = local_day_utc_bounds(date(2026, 12, 25), "America/Manaus")
    assert start == datetime(2026, 12, 25, 4, 0, tzinfo=UTC)
    assert end == datetime(2026, 12, 26, 4, 0, tzinfo=UTC)


def test_local_period_bounds_are_inclusive_for_local_dates() -> None:
    start, end = local_period_utc_bounds(
        date(2026, 12, 24), date(2026, 12, 25), "America/Sao_Paulo"
    )
    assert start == datetime(2026, 12, 24, 3, 0, tzinfo=UTC)
    assert end == datetime(2026, 12, 26, 3, 0, tzinfo=UTC)

    start_single, end_single = local_period_utc_bounds(
        date(2026, 12, 25), date(2026, 12, 25), "America/Sao_Paulo"
    )
    assert start_single == datetime(2026, 12, 25, 3, 0, tzinfo=UTC)
    assert end_single == datetime(2026, 12, 26, 3, 0, tzinfo=UTC)


def test_local_period_bounds_reject_inverted_period() -> None:
    with pytest.raises(ValueError):
        local_period_utc_bounds(date(2026, 12, 26), date(2026, 12, 25), "America/Sao_Paulo")


def test_local_midnight_utc() -> None:
    assert local_midnight_utc(date(2026, 12, 25), "America/Sao_Paulo") == datetime(
        2026, 12, 25, 3, 0, tzinfo=UTC
    )


def test_utc_now_and_today_in_timezone() -> None:
    now = utc_now()
    assert now.tzinfo is UTC
    assert abs((datetime.now(UTC) - now).total_seconds()) < 5
    local_today = today_in_timezone("America/Sao_Paulo")
    assert local_today == datetime.now(validate_timezone("America/Sao_Paulo")).date()
