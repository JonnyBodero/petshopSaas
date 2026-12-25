from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def utc_now() -> datetime:
    return datetime.now(UTC)


def validate_timezone(timezone_name: str) -> ZoneInfo:
    if not isinstance(timezone_name, str):
        raise ValueError("Timezone inválido.")
    name = timezone_name.strip()
    if not name or name.startswith("/") or ".." in name:
        raise ValueError("Timezone IANA inválido.")
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError, KeyError) as exc:
        raise ValueError("Timezone IANA inválido.") from exc


def ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Datetime deve conter timezone.")
    return value.astimezone(UTC)


def to_local(value: datetime, timezone_name: str) -> datetime:
    tz = validate_timezone(timezone_name)
    return ensure_utc(value).astimezone(tz)


def to_local_iso(value: datetime, timezone_name: str) -> str:
    tz = validate_timezone(timezone_name)
    local_value = ensure_utc(value).astimezone(tz)
    return local_value.isoformat(timespec="seconds")


def local_midnight_utc(day: date, timezone_name: str) -> datetime:
    tz = validate_timezone(timezone_name)
    local_midnight = datetime.combine(day, time.min, tzinfo=tz)
    return local_midnight.astimezone(UTC)


def local_day_utc_bounds(day: date, timezone_name: str) -> tuple[datetime, datetime]:
    tz = validate_timezone(timezone_name)
    start_local = datetime.combine(day, time.min, tzinfo=tz)
    end_local = datetime.combine(day + timedelta(days=1), time.min, tzinfo=tz)
    return start_local.astimezone(UTC), end_local.astimezone(UTC)


def local_period_utc_bounds(
    start_date: date,
    end_date: date,
    timezone_name: str,
) -> tuple[datetime, datetime]:
    if start_date > end_date:
        raise ValueError("Data inicial não pode ser posterior à data final.")
    tz = validate_timezone(timezone_name)
    start_local = datetime.combine(start_date, time.min, tzinfo=tz)
    end_local = datetime.combine(end_date + timedelta(days=1), time.min, tzinfo=tz)
    return start_local.astimezone(UTC), end_local.astimezone(UTC)


def today_in_timezone(timezone_name: str) -> date:
    tz = validate_timezone(timezone_name)
    return datetime.now(tz).date()
