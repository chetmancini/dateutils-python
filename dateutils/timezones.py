"""
Timezone utilities.
"""

import os
from datetime import UTC, date, datetime, timedelta, tzinfo
from errno import ENAMETOOLONG
from functools import lru_cache
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError, available_timezones

from ._awareness import is_aware_datetime as _is_aware_datetime

_SECONDS_IN_MINUTE = 60
_SECONDS_IN_HOUR = 60 * _SECONDS_IN_MINUTE


class InvalidTimezoneError(ValueError, ZoneInfoNotFoundError):
    """Raised when a timezone name cannot be resolved.

    Subclasses both ``ValueError`` and ``zoneinfo.ZoneInfoNotFoundError`` so
    callers catching either exception keep working.
    """

    def __str__(self) -> str:
        # ZoneInfoNotFoundError inherits KeyError.__str__, which quotes the message.
        return Exception.__str__(self)


@lru_cache(maxsize=1)
def _get_available_timezones_cached() -> tuple[str, ...]:
    """Cache timezone names to avoid repeated full-database sorting."""
    return tuple(sorted(available_timezones()))


def get_available_timezones() -> list[str]:
    """
    Get a list of available timezone names

    Returns:
        List of timezone names (e.g. "America/New_York", "Europe/London", etc.)
    """
    # Return a new list so callers can mutate safely without affecting cache.
    return list(_get_available_timezones_cached())


def _resolve_timezone(tz: str | tzinfo) -> tzinfo:
    """Return a timezone object for a name or a supplied tzinfo instance."""
    if isinstance(tz, str):
        try:
            return ZoneInfo(tz)
        except (ZoneInfoNotFoundError, ValueError, OSError) as e:
            if isinstance(e, OSError) and e.errno != ENAMETOOLONG:
                raise
            if isinstance(e, ValueError):
                # A valid key can also raise ValueError if its timezone data is corrupt.
                components = tz.replace(os.sep, "/").split("/")
                malformed = "\0" in tz or os.path.isabs(tz) or any(part in {"", ".", ".."} for part in components)
                if not malformed:
                    raise
            raise InvalidTimezoneError(
                f"Invalid timezone name '{tz}'. Use get_available_timezones() to see valid options."
            ) from e
    if isinstance(tz, tzinfo):
        return tz
    raise TypeError("tz must be a timezone name or datetime.tzinfo instance")


def now_in_timezone(tz: str | tzinfo) -> datetime:
    """
    Get the current datetime in the specified timezone

    Args:
        tz: IANA timezone name (e.g. "America/New_York") or a ``tzinfo``
            instance.

    Returns:
        Current datetime in the specified timezone

    Raises:
        InvalidTimezoneError: If the timezone name is invalid. Subclasses both
            ``ValueError`` and ``zoneinfo.ZoneInfoNotFoundError``.
        TypeError: If ``tz`` is neither a timezone name nor a ``tzinfo`` instance.

    Examples:
        >>> now_in_timezone("Invalid/Timezone")
        Traceback (most recent call last):
        ...
        dateutils.timezones.InvalidTimezoneError: Invalid timezone name 'Invalid/Timezone'. Use get_available_timezones() to see valid options.
    """
    return datetime.now(_resolve_timezone(tz))


def today_in_timezone(tz: str | tzinfo) -> date:
    """
    Get the current date in the specified timezone

    Args:
        tz: IANA timezone name (e.g. "America/New_York") or a ``tzinfo``
            instance.

    Returns:
        Current date in the specified timezone

    Raises:
        InvalidTimezoneError: If the timezone name is invalid. Subclasses both
            ``ValueError`` and ``zoneinfo.ZoneInfoNotFoundError``.
        TypeError: If ``tz`` is neither a timezone name nor a ``tzinfo`` instance.

    Examples:
        >>> today_in_timezone("Invalid/Timezone")
        Traceback (most recent call last):
        ...
        dateutils.timezones.InvalidTimezoneError: Invalid timezone name 'Invalid/Timezone'. Use get_available_timezones() to see valid options.
    """
    return now_in_timezone(tz).date()


def localize_datetime(
    dt: datetime,
    tz: str | tzinfo,
    *,
    ambiguous: Literal["raise", "earliest", "latest"] = "raise",
    nonexistent: Literal["raise", "shift_forward"] = "raise",
) -> datetime:
    """Attach a timezone to a datetime without a usable UTC offset.

    Use this when a value is a local wall time whose timezone is known.
    :meth:`datetime.astimezone` instead converts an already-aware datetime that
    represents a specific instant. Direct ``replace(tzinfo=...)`` skips DST
    validation, so it can silently choose one occurrence of a repeated time or
    create a nonexistent one.

    Args:
        dt: The local datetime to localize. It must not have a usable UTC offset.
        tz: An IANA timezone name (for example, ``"America/New_York"``) or a
            :class:`datetime.tzinfo` instance such as :data:`datetime.timezone.utc`.
        ambiguous: How to resolve a repeated wall time during a DST fall-back.
            ``"earliest"`` selects the first occurrence (``fold=0``),
            ``"latest"`` selects the second (``fold=1``), and ``"raise"``
            rejects the ambiguous time.
        nonexistent: How to resolve a missing wall time during a DST
            spring-forward. ``"shift_forward"`` applies the same forward
            normalization as :func:`convert_timezone`; ``"raise"`` rejects
            the nonexistent time.

    Returns:
        An aware datetime in ``tz``.

    Raises:
        InvalidTimezoneError: If the timezone name is invalid. Subclasses both
            ``ValueError`` and ``zoneinfo.ZoneInfoNotFoundError``.
        ValueError: If ``dt`` already has a usable UTC offset, a policy is
            invalid, or a DST transition requires a policy that was not
            selected. Timezone-name failures raise :class:`InvalidTimezoneError`
            instead.
        TypeError: If ``tz`` is neither a timezone name nor a
            :class:`datetime.tzinfo` instance.

    Examples:
        >>> from datetime import datetime
        >>> localize_datetime(datetime(2024, 7, 22, 10, 30), "America/New_York")
        datetime.datetime(2024, 7, 22, 10, 30, tzinfo=zoneinfo.ZoneInfo(key='America/New_York'))

        >>> localize_datetime(
        ...     datetime(2024, 11, 3, 1, 30), "America/New_York", ambiguous="latest"
        ... ).fold
        1

        >>> localize_datetime(datetime(2024, 7, 22, 10, 30), "Invalid/Timezone")
        Traceback (most recent call last):
        ...
        dateutils.timezones.InvalidTimezoneError: Invalid timezone name 'Invalid/Timezone'. Use get_available_timezones() to see valid options.
    """
    if _is_aware_datetime(dt):
        raise ValueError("Input datetime must be naive")
    dt = dt.replace(tzinfo=None)
    if ambiguous not in {"raise", "earliest", "latest"}:
        raise ValueError("ambiguous must be one of: 'raise', 'earliest', 'latest'")
    if nonexistent not in {"raise", "shift_forward"}:
        raise ValueError("nonexistent must be one of: 'raise', 'shift_forward'")

    target_tz = _resolve_timezone(tz)

    first = dt.replace(tzinfo=target_tz, fold=0)
    second = dt.replace(tzinfo=target_tz, fold=1)
    first_round_trip = first.astimezone(UTC).astimezone(target_tz).replace(tzinfo=None)
    second_round_trip = second.astimezone(UTC).astimezone(target_tz).replace(tzinfo=None)

    if dt not in (first_round_trip, second_round_trip):
        if nonexistent == "raise":
            raise ValueError(f"Local time {dt!s} does not exist in timezone {tz!r}")
        return first.astimezone(UTC).astimezone(target_tz)

    if first.utcoffset() != second.utcoffset():
        if ambiguous == "raise":
            raise ValueError(f"Local time {dt!s} is ambiguous in timezone {tz!r}")
        return first if ambiguous == "earliest" else second

    return first


def convert_timezone(dt: datetime, to_tz: str | tzinfo) -> datetime:
    """
    Convert a timezone-aware datetime object to another timezone.

    Args:
        dt: The datetime object to convert. Must have a usable UTC offset.
        to_tz: Target IANA timezone name (e.g., "America/New_York") or a
            ``tzinfo`` instance. See `get_available_timezones()` for names.

    Returns:
        datetime: A new datetime object representing the same point in time
                  in the target timezone.

    Raises:
        InvalidTimezoneError: If the timezone name is invalid. Subclasses both
            ``ValueError`` and ``zoneinfo.ZoneInfoNotFoundError``.
        ValueError: If the input datetime ``dt`` has no usable UTC offset.
        TypeError: If ``to_tz`` is neither a timezone name nor a ``tzinfo``
            instance.

    Note on DST Transitions:
        During DST fall-back (e.g., Nov 3, 2024 at 2:00 AM in US Eastern),
        local times like 1:30 AM occur twice. Python's ZoneInfo uses the
        `fold` attribute to disambiguate: fold=0 (default) is the first
        occurrence (DST side), fold=1 is the second (standard time side).

        During DST spring-forward (e.g., Mar 10, 2024 at 2:00 AM in US Eastern),
        times like 2:30 AM do not exist. ZoneInfo normalizes these forward
        to the valid time (e.g., 2:30 AM becomes 3:30 AM EDT).

    Examples:
        >>> from datetime import datetime, timezone, timedelta
        >>> utc_time = datetime(2024, 7, 22, 14, 30, 0, tzinfo=timezone.utc)
        >>> local_time = convert_timezone(utc_time, "America/Los_Angeles")
        >>> print(local_time)
        2024-07-22 07:30:00-07:00

        >>> # Convert from one specific zone to another
        >>> ny_tz = ZoneInfo("America/New_York")
        >>> ny_time = datetime(2024, 7, 22, 10, 30, 0, tzinfo=ny_tz)
        >>> london_time = convert_timezone(ny_time, "Europe/London")
        >>> print(london_time)
        2024-07-22 15:30:00+01:00

        >>> # Example of error for naive datetime
        >>> naive_time = datetime(2024, 7, 22, 14, 30, 0)
        >>> try:
        ...     convert_timezone(naive_time, "America/New_York")
        ... except ValueError as e:
        ...     print(e)
        Input datetime must include timezone information

        >>> # Example of error for an invalid timezone name
        >>> convert_timezone(utc_time, "Invalid/Timezone")
        Traceback (most recent call last):
        ...
        dateutils.timezones.InvalidTimezoneError: Invalid timezone name 'Invalid/Timezone'. Use get_available_timezones() to see valid options.
    """
    if not _is_aware_datetime(dt):
        raise ValueError("Input datetime must include timezone information")

    target_tz = _resolve_timezone(to_tz)
    source_utc = dt.astimezone(UTC)
    source_round_trip = source_utc.astimezone(dt.tzinfo)

    # A mismatched wall time means the source was inside a spring-forward
    # gap. Normalize with fold=0 so inherited fold state cannot move the
    # nonexistent time backward.
    if source_round_trip.replace(tzinfo=None) != dt.replace(tzinfo=None):
        source_utc = dt.replace(fold=0).astimezone(UTC)

    return source_utc.astimezone(target_tz)


def datetime_to_utc(dt: datetime) -> datetime:
    """
    Convert a datetime to UTC.

    Note: Datetimes without a usable UTC offset are assumed to be in UTC
    (consistent with epoch_s()). If you need to convert a local wall time,
    first attach the appropriate timezone using datetime.replace(tzinfo=...) or
    datetime.astimezone().

    DST Ambiguity:
        During DST fall-back transitions (e.g., Nov 3, 2024 in US Eastern),
        times like 1:30 AM occur twice. When converting such ambiguous times:
        - fold=0 (default): First 1:30 AM (EDT, UTC-4) → 5:30 AM UTC
        - fold=1: Second 1:30 AM (EST, UTC-5) → 6:30 AM UTC

        To explicitly specify which occurrence, set the `fold` attribute:
        ``dt.replace(fold=1)`` for the second occurrence.

    Args:
        dt: The datetime to convert. If it has no usable UTC offset, assumed to
            be UTC.

    Returns:
        datetime: The datetime in UTC timezone.

    Examples:
        >>> from datetime import datetime, timezone
        >>> from zoneinfo import ZoneInfo
        >>> # Timezone-aware datetime is converted
        >>> ny_dt = datetime(2024, 7, 22, 10, 0, 0, tzinfo=ZoneInfo("America/New_York"))
        >>> utc_dt = datetime_to_utc(ny_dt)
        >>> utc_dt.hour  # 10 EDT = 14 UTC
        14

        >>> # Naive datetime is assumed UTC
        >>> naive_dt = datetime(2024, 7, 22, 12, 0, 0)
        >>> result = datetime_to_utc(naive_dt)
        >>> result.hour
        12
        >>> result.tzinfo == timezone.utc
        True
    """
    if not _is_aware_datetime(dt):
        # Assume UTC for datetimes without a usable offset (consistent with epoch_s).
        return dt.replace(tzinfo=UTC)

    return dt.astimezone(UTC)


def get_timezone_offset(tz: str | tzinfo, *, at: datetime | None = None) -> timedelta:
    """
    Get the offset from UTC for a timezone at a specified instant or wall time

    Args:
        tz: IANA timezone name or a ``tzinfo`` instance.
        at: Optional datetime. Omitted (or ``None``) uses the current moment.
            An aware value represents an instant and is converted to ``tz``.
            A value without a usable UTC offset is treated as ``tz`` local
            wall time; repeated times honor ``fold`` (0 = earliest, 1 =
            latest) and nonexistent times shift forward.

    Returns:
        Timedelta representing the offset from UTC

    Raises:
        InvalidTimezoneError: If the timezone name is invalid. Subclasses both
            ``ValueError`` and ``zoneinfo.ZoneInfoNotFoundError``.
        TypeError: If ``tz`` is neither a timezone name nor a ``tzinfo`` instance.
        TypeError: If ``at`` is neither a :class:`datetime.datetime` nor ``None``.

    Examples:
        >>> from datetime import datetime, timedelta, timezone
        >>> get_timezone_offset(timezone(timedelta(hours=5, minutes=45)))
        datetime.timedelta(seconds=20700)

        >>> get_timezone_offset("America/New_York", at=datetime(2024, 1, 15, 12)) == timedelta(hours=-5)
        True

        >>> get_timezone_offset("Invalid/Timezone")
        Traceback (most recent call last):
        ...
        dateutils.timezones.InvalidTimezoneError: Invalid timezone name 'Invalid/Timezone'. Use get_available_timezones() to see valid options.
    """
    target_tz = _resolve_timezone(tz)
    if at is None:
        now = datetime.now(target_tz)
        return now.utcoffset() or timedelta(0)
    if not isinstance(at, datetime):
        raise TypeError("at must be a datetime or None")
    if _is_aware_datetime(at):
        # Interpret the input as an instant via its attached offset. The
        # UTC hop prevents astimezone from returning self unchanged when the
        # target resolves to the same ZoneInfo instance, and skips
        # convert_timezone's wall-time gap normalization, which would
        # renormalize values constructed inside a spring-forward gap.
        localized = at.astimezone(UTC).astimezone(target_tz)
    else:
        localized = localize_datetime(
            at,
            target_tz,
            ambiguous="latest" if at.fold else "earliest",
            nonexistent="shift_forward",
        )
    return localized.utcoffset() or timedelta(0)


def format_timezone_offset(tz: str | tzinfo, *, at: datetime | None = None) -> str:
    """
    Get the offset from UTC for a timezone as a formatted string.

    Args:
        tz: IANA timezone name or a ``tzinfo`` instance.
        at: Optional datetime. Omitted (or ``None``) uses the current moment.
            An aware value represents an instant and is converted to ``tz``.
            A value without a usable UTC offset is treated as ``tz`` local
            wall time; repeated times honor ``fold`` (0 = earliest, 1 =
            latest) and nonexistent times shift forward.

    Returns:
        String in format "+HH:MM" or "-HH:MM"; a ":SS" seconds component is
        included when the offset is not a whole number of minutes, and a
        ".ffffff" fraction when the offset carries sub-second precision.

    Raises:
        InvalidTimezoneError: If the timezone name is invalid. Subclasses both
            ``ValueError`` and ``zoneinfo.ZoneInfoNotFoundError``.
        TypeError: If ``tz`` is neither a timezone name nor a ``tzinfo`` instance.
        TypeError: If ``at`` is neither a :class:`datetime.datetime` nor ``None``.

    Examples:
        >>> from datetime import datetime, timedelta, timezone
        >>> format_timezone_offset(timezone(timedelta(hours=5, minutes=45)))
        '+05:45'

        >>> format_timezone_offset("America/New_York", at=datetime(2024, 1, 15, 12))
        '-05:00'

        >>> format_timezone_offset(timezone(timedelta(hours=5, minutes=45, seconds=30)))
        '+05:45:30'

        >>> format_timezone_offset(timezone(timedelta(microseconds=-500000)))
        '-00:00:00.500000'

    Note:
        Returns the offset at the **current moment** unless ``at`` is given.
        An aware ``at`` represents an instant and is converted to the target
        zone; a naive ``at`` is target-zone wall time, where ``fold`` selects
        a repeated occurrence and DST gaps normalize forward. For example::

            format_timezone_offset("America/New_York", at=datetime(2024, 7, 15, 12))
    """
    offset = get_timezone_offset(tz, at=at)

    # Convert timedelta to hours, minutes, and seconds without truncation:
    # int(total_seconds()) would discard sub-second offsets entirely,
    # flipping the sign of a negative fraction.
    total = abs(offset)
    total_seconds = total.days * 86400 + total.seconds
    hours, remainder = divmod(total_seconds, _SECONDS_IN_HOUR)
    minutes, seconds = divmod(remainder, _SECONDS_IN_MINUTE)

    sign = "-" if offset < timedelta(0) else "+"
    if total.microseconds:
        # Caller-supplied tzinfo objects can carry sub-second precision;
        # keep it exact rather than rounding to the nearest second.
        return f"{sign}{hours:02d}:{minutes:02d}:{seconds:02d}.{total.microseconds:06d}"
    if seconds:
        # Historical or fixed offsets can carry whole seconds (for example,
        # Africa/Monrovia was -00:44:30 until 1972); dropping them would
        # silently change the offset.
        return f"{sign}{hours:02d}:{minutes:02d}:{seconds:02d}"
    return f"{sign}{hours:02d}:{minutes:02d}"
