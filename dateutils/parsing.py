"""
Date parsing and formatting helpers.
"""

import locale
import re
from collections.abc import Callable, Iterable
from datetime import UTC, date, datetime
from typing import Literal

from ._awareness import is_aware_datetime as _is_aware_datetime

_MAX_TZ_OFFSET_HOURS = 23
_MAX_TZ_OFFSET_MINUTES = 59
_MAX_MONTH_NUMBER = 12

# Compiled regex defining the ISO 8601 / RFC 3339 shapes parse_iso8601 accepts
# (verbose mode for readability). datetime.fromisoformat does the conversion, but
# its grammar varies across Python versions, so this pattern is the contract.
_ISO8601_PATTERN = re.compile(
    r"""
    ^
    (?P<date>\d{4}-\d{2}-\d{2})                        # Date part: YYYY-MM-DD (required)
    (?:
        [Tt ]                                          # Separator: T, t, or one space
        (?P<time>\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?)     # HH:MM, HH:MM:SS, or HH:MM:SS.fraction
        (?P<tz>[Zz]|[+-]\d{2}:?\d{2})?                 # Timezone: Z, ±HH:MM, or ±HHMM (optional)
    )?
    $
    """,
    re.VERBOSE,
)

# Locale-independent English month parsing for parse_date()
_ENGLISH_MONTH_BY_NAME = {
    "january": 1,
    "jan": 1,
    "february": 2,
    "feb": 2,
    "march": 3,
    "mar": 3,
    "april": 4,
    "apr": 4,
    "may": 5,
    "june": 6,
    "jun": 6,
    "july": 7,
    "jul": 7,
    "august": 8,
    "aug": 8,
    "september": 9,
    "sep": 9,
    "sept": 9,
    "october": 10,
    "oct": 10,
    "november": 11,
    "nov": 11,
    "december": 12,
    "dec": 12,
}
_MONTH_DAY_YEAR_PATTERN = re.compile(r"^(?P<month>[A-Za-z.]+)\s+(?P<day>\d{1,2}),\s*(?P<year>\d{4})$")
_DAY_MONTH_YEAR_PATTERN = re.compile(r"^(?P<day>\d{1,2})\s+(?P<month>[A-Za-z.]+)\s+(?P<year>\d{4})$")

# Shared default datetime parsing formats for parse_datetime()
_COMMON_DATETIME_FORMATS = (
    "%Y-%m-%d %H:%M:%S",  # 2023-01-31 14:30:45
    "%Y-%m-%d %H:%M:%S.%f",  # 2023-01-31 14:30:45.123456
    "%Y-%m-%d %H:%M:%S%z",  # 2023-01-31 14:30:45+02:00
    "%Y-%m-%d %H:%M:%S.%f%z",  # 2023-01-31 14:30:45.123456+02:00
    "%Y-%m-%d %H:%M:%S %z",  # 2023-01-31 14:30:45 +02:00
    "%Y-%m-%d %H:%M:%S.%f %z",  # 2023-01-31 14:30:45.123456 +02:00
    "%Y-%m-%dT%H:%M:%S",  # 2023-01-31T14:30:45
    "%Y-%m-%dT%H:%M:%S%z",  # 2023-01-31T14:30:45+02:00
    "%Y-%m-%dT%H:%M:%S.%f",  # 2023-01-31T14:30:45.123456
    "%Y-%m-%dT%H:%M:%S.%f%z",  # 2023-01-31T14:30:45.123456+02:00
    "%Y-%m-%dT%H:%M:%SZ",  # 2023-01-31T14:30:45Z
    "%Y-%m-%dT%H:%M:%S.%fZ",  # 2023-01-31T14:30:45.123456Z
)
# A literal Z can mark UTC after an unescaped time directive.
_LITERAL_UTC_FORMAT_SUFFIX = re.compile(r"(?<!%)(?:%%)*%[HIMSf]\s*Z\Z")
_TIME_SUFFIXES = (
    "%H:%M:%S",
    "%H:%M:%S%z",
    "%H:%M:%S %z",
    "%H:%M:%S.%f",
    "%H:%M:%S.%f%z",
    "%H:%M:%S.%f %z",
)
_AMBIGUOUS_DATE_FORMATS = {
    True: ("%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y", "%m-%d-%Y"),
    False: ("%m/%d/%Y", "%d/%m/%Y", "%m-%d-%Y", "%d-%m-%Y"),
}
_AMBIGUOUS_NUMERIC_DATE_PATTERN = re.compile(
    r"^(?P<first>\d{1,2})(?P<separator>[/-])(?P<second>\d{1,2})(?P=separator)\d{4}(?:\s|$)"
)


def _build_default_date_formats(dayfirst: bool) -> tuple[str, ...]:
    """Build ordered default parse_date formats for day-first or month-first preference."""
    return (
        "%Y-%m-%d",  # 2023-01-31 (ISO - unambiguous)
        *_AMBIGUOUS_DATE_FORMATS[dayfirst],
        "%d.%m.%Y",  # 31.01.2023
        "%Y/%m/%d",  # 2023/01/31
    )


_DEFAULT_DATE_FORMATS = {
    True: _build_default_date_formats(dayfirst=True),
    False: _build_default_date_formats(dayfirst=False),
}


def _build_default_datetime_formats(dayfirst: bool) -> tuple[str, ...]:
    """Build ordered default parse_datetime formats for day-first or month-first preference."""
    formats = list(_COMMON_DATETIME_FORMATS)
    ordered_date_formats = (*_AMBIGUOUS_DATE_FORMATS[dayfirst], "%Y/%m/%d")
    for date_fmt in ordered_date_formats:
        formats.extend(f"{date_fmt} {time_fmt}" for time_fmt in _TIME_SUFFIXES)
    return tuple(formats)


_DEFAULT_DATETIME_FORMATS = {
    True: _build_default_datetime_formats(dayfirst=True),
    False: _build_default_datetime_formats(dayfirst=False),
}


def _locale_dayfirst() -> bool:
    """Infer date ordering from the current locale, falling back to month-first."""
    try:
        date_format = locale.nl_langinfo(locale.D_FMT)
    except (AttributeError, ValueError):
        return False

    directives = re.finditer(r"%[-_0^#]*(?:E|O)?([dm])", date_format)
    for directive in directives:
        return directive.group(1) == "d"
    return False


def _resolve_dayfirst(dayfirst: bool | None) -> bool:
    """Use an explicit preference or infer one from the current locale."""
    return _locale_dayfirst() if dayfirst is None else dayfirst


def _is_ambiguous_numeric_date(value: str) -> bool:
    """Return whether a numeric date has valid month/day values in either order."""
    match = _AMBIGUOUS_NUMERIC_DATE_PATTERN.match(value)
    if match is None:
        return False
    return all(1 <= int(match.group(field)) <= _MAX_MONTH_NUMBER for field in ("first", "second"))


def _validate_ambiguous_mode(ambiguous: str) -> Literal["locale", "reject"]:
    """Validate the requested handling for ambiguous numeric dates."""
    if ambiguous not in {"locale", "reject"}:
        raise ValueError("ambiguous must be either 'locale' or 'reject'")
    return ambiguous


class ParseError(ValueError):
    """Raised when strict parsing functions cannot parse an input value."""

    def __init__(
        self,
        *,
        parser: str,
        value: str,
        reason: str,
        attempted_formats: Iterable[str] | None = None,
    ) -> None:
        self.parser = parser
        self.value = value
        self.reason = reason.rstrip(".")
        self.attempted_formats = tuple(attempted_formats or ())

        details = f"Failed to parse {self.parser} from {self.value!r}: {self.reason}."
        if self.attempted_formats:
            details += f" Attempted formats: {', '.join(self.attempted_formats)}."
        super().__init__(details)

    def __reduce__(
        self,
    ) -> tuple[Callable[[str, str, str, tuple[str, ...]], "ParseError"], tuple[str, str, str, tuple[str, ...]]]:
        """Return the callable and diagnostic fields needed for unpickling."""
        return _restore_parse_error, (self.parser, self.value, self.reason, self.attempted_formats)


def _restore_parse_error(parser: str, value: str, reason: str, attempted_formats: tuple[str, ...]) -> ParseError:
    return ParseError(parser=parser, value=value, reason=reason, attempted_formats=attempted_formats)


def _resolve_date_formats(formats: list[str] | None, dayfirst: bool | None) -> tuple[tuple[str, ...], bool]:
    """Return date formats and whether defaults are being used."""
    if formats is None:
        return _DEFAULT_DATE_FORMATS[_resolve_dayfirst(dayfirst)], True
    return tuple(formats), False


def _is_calendar_date_value_error(error: ValueError) -> bool:
    """Return True when a strptime/date ValueError indicates calendar-invalid fields."""
    message = str(error).lower()
    return "out of range" in message or "must be in range" in message or "invalid date" in message


def _parse_date_from_formats(date_str: str, parse_formats: Iterable[str]) -> tuple[date | None, ValueError | None]:
    """Attempt to parse a date against the provided formats."""
    calendar_error: ValueError | None = None
    # Exception-driven parsing is expected here while trying multiple date layouts.
    for fmt in parse_formats:
        try:
            return datetime.strptime(date_str, fmt).date(), None
        except ValueError as e:
            if calendar_error is None and _is_calendar_date_value_error(e):
                calendar_error = e
            continue
    return None, calendar_error


def parse_date(
    date_str: str,
    formats: list[str] | None = None,
    *,
    dayfirst: bool | None = None,
    ambiguous: str = "locale",
) -> date:
    """
    Parse a date string using multiple possible formats.

    Tries a list of common formats if `formats` is not provided.
    For ambiguous dates like "03/04/2024", the current locale determines the
    default interpretation. Pass `dayfirst` to set the order explicitly, or
    `ambiguous="reject"` to reject numeric dates that could use either order.

    Args:
        date_str: The date string to parse.
        formats: Optional list of format strings (e.g., "%Y/%m/%d") to try.
            If provided, `dayfirst` and `ambiguous` are ignored.
        dayfirst: If True, ambiguous dates are parsed as day/month/year (European).
            If False, they are parsed as month/day/year (US). If None (default),
            the current locale determines the order, falling back to month/day/year.
            Only applies when `formats` is None.
        ambiguous: `"locale"` (default) accepts ambiguous numeric dates using the
            selected order. `"reject"` raises ParseError for those dates. Only
            applies when `formats` is None.

    Returns:
        A parsed date object.

    Raises:
        ParseError: If the input cannot be parsed or if parsed values are invalid.

    Examples:
        >>> from datetime import date
        >>> parse_date("2024-07-22")
        datetime.date(2024, 7, 22)

        >>> parse_date("07/22/2024", dayfirst=False)  # US format
        datetime.date(2024, 7, 22)

        >>> parse_date("22/07/2024", dayfirst=True)  # European format
        datetime.date(2024, 7, 22)

        >>> # Ambiguous date: 03/04/2024
        >>> parse_date("03/04/2024", dayfirst=False)  # US: March 4th
        datetime.date(2024, 3, 4)

        >>> parse_date("03/04/2024", dayfirst=True)  # European: April 3rd
        datetime.date(2024, 4, 3)

        >>> parse_date("03/04/2024", ambiguous="reject")
        Traceback (most recent call last):
        ...
        dateutils.parsing.ParseError: ...

        >>> parse_date("22 Jul 2024")
        datetime.date(2024, 7, 22)

        >>> parse_date("July 22, 2024")
        datetime.date(2024, 7, 22)

        >>> # Using a custom format
        >>> parse_date("20242207", formats=["%Y%d%m"])
        datetime.date(2024, 7, 22)

        >>> try:
        ...     parse_date("invalid date string")
        ... except ParseError as e:
        ...     print(e.parser)
        ...     print(e.value)
        date
        invalid date string

    """
    date_str = date_str.strip()

    ambiguous_mode = _validate_ambiguous_mode(ambiguous) if formats is None else "locale"
    parse_formats, default_formats = _resolve_date_formats(formats, dayfirst)
    if not parse_formats:
        raise ParseError(parser="date", value=date_str, reason="no formats were provided")
    if default_formats and ambiguous_mode == "reject" and _is_ambiguous_numeric_date(date_str):
        raise ParseError(parser="date", value=date_str, reason="ambiguous numeric date")

    parsed, calendar_error = _parse_date_from_formats(date_str, parse_formats)
    if parsed is not None:
        return parsed
    if calendar_error is not None:
        raise ParseError(
            parser="date",
            value=date_str,
            reason=f"invalid calendar date ({calendar_error})",
            attempted_formats=parse_formats,
        ) from calendar_error

    # Locale-independent fallback for English month names in the default parser.
    if default_formats:
        try:
            parsed_english = _parse_english_textual_date(date_str)
        except ValueError as e:
            raise ParseError(
                parser="date",
                value=date_str,
                reason=f"invalid calendar date ({e})",
                attempted_formats=parse_formats,
            ) from e
        if parsed_english is not None:
            return parsed_english

    reason = "value did not match any supported format"
    if default_formats:
        reason += " (including English month-name forms)"
    raise ParseError(parser="date", value=date_str, reason=reason, attempted_formats=parse_formats)


def _parse_english_textual_date(date_str: str) -> date | None:
    """Parse common English month-name date formats without locale dependencies."""
    normalized = re.sub(r"\s+", " ", date_str.strip())
    for pattern in (_MONTH_DAY_YEAR_PATTERN, _DAY_MONTH_YEAR_PATTERN):
        match = pattern.match(normalized)
        if not match:
            continue
        month_name = match.group("month").lower().rstrip(".")
        month = _ENGLISH_MONTH_BY_NAME.get(month_name)
        if month is None:
            # Unknown month tokens are treated as "no textual match" so parse_date
            # can continue to generic format-mismatch handling.
            return None
        year = int(match.group("year"))
        day = int(match.group("day"))
        try:
            return date(year, month, day)
        except ValueError:
            # Calendar-invalid textual dates (for example "Feb 29, 2023") are
            # re-raised so parse_date can surface a specific invalid-date reason.
            raise
    return None


def _resolve_datetime_formats(formats: list[str] | None, dayfirst: bool | None) -> tuple[str, ...]:
    """Return datetime formats."""
    if formats is None:
        return _DEFAULT_DATETIME_FORMATS[_resolve_dayfirst(dayfirst)]
    return tuple(formats)


def _parse_datetime_from_formats(
    datetime_str: str, parse_formats: Iterable[str]
) -> tuple[datetime | None, ValueError | None]:
    """Attempt to parse a datetime against the provided formats."""
    calendar_error: ValueError | None = None
    # Exception-driven parsing is expected here while trying multiple datetime layouts.
    for fmt in parse_formats:
        try:
            dt = datetime.strptime(datetime_str, fmt)
            if dt.tzinfo is None and _LITERAL_UTC_FORMAT_SUFFIX.search(fmt):
                dt = dt.replace(tzinfo=UTC)
            return dt, None
        except ValueError as e:
            if calendar_error is None and _is_calendar_date_value_error(e):
                calendar_error = e
            continue
    return None, calendar_error


def parse_datetime(
    datetime_str: str,
    formats: list[str] | None = None,
    dayfirst: bool | None = None,
    *,
    ambiguous: str = "locale",
) -> datetime:
    """
    Parse a datetime string using multiple possible formats.

    Supports timezone-aware values in default parsing, including:
    - UTC designator `Z`, or `z` in T-separated formats
    - Numeric offsets with or without a colon (for example `+02:00`, `-0500`)

    Default parsing accepts one to six fractional-second digits for supported
    seconds forms.

    Args:
        datetime_str: The datetime string to parse
        formats: List of format strings to try (if None, uses common formats).
            If provided, `dayfirst` and `ambiguous` are ignored.
        dayfirst: If True, ambiguous dates are parsed as day/month/year (European).
            If False, they are parsed as month/day/year (US). If None (default),
            the current locale determines the order, falling back to month/day/year.
            Only applies when `formats` is None.
        ambiguous: `"locale"` (default) accepts ambiguous numeric dates using the
            selected order. `"reject"` raises ParseError for those dates. Only
            applies when `formats` is None.

    Returns:
        A parsed datetime object.

    Raises:
        ParseError: If the input cannot be parsed.
    """
    datetime_str = datetime_str.strip()

    ambiguous_mode = _validate_ambiguous_mode(ambiguous) if formats is None else "locale"
    parse_formats = _resolve_datetime_formats(formats, dayfirst)

    if not parse_formats:
        raise ParseError(parser="datetime", value=datetime_str, reason="no formats were provided")
    if formats is None and ambiguous_mode == "reject" and _is_ambiguous_numeric_date(datetime_str):
        raise ParseError(parser="datetime", value=datetime_str, reason="ambiguous numeric date")

    parsed, calendar_error = _parse_datetime_from_formats(datetime_str, parse_formats)
    if parsed is not None:
        return parsed
    if calendar_error is not None:
        raise ParseError(
            parser="datetime",
            value=datetime_str,
            reason=f"invalid calendar date ({calendar_error})",
            attempted_formats=parse_formats,
        ) from calendar_error

    raise ParseError(
        parser="datetime",
        value=datetime_str,
        reason="value did not match any supported format",
        attempted_formats=parse_formats,
    )


def parse_iso8601(iso_str: str) -> datetime:
    """
    Parse an ISO 8601 formatted date/time string.

    This handles these ISO 8601 / RFC 3339 shapes:
    - Date only: 2023-01-31
    - Date and time: 2023-01-31T14:30:45, 2023-01-31T14:30 (seconds optional)
    - Space or lowercase separator: 2023-01-31 14:30:45, 2023-01-31t14:30:45
    - With fractional seconds: 2023-01-31T14:30:45.123
    - With timezone: 2023-01-31T14:30:45Z (or z), +02:00, -0500

    Note:
        Fractional seconds are limited to microsecond precision (6 digits).
        Any digits beyond 6 are silently truncated. For example,
        ".123456789" (nanoseconds) becomes ".123456" (microseconds).

    Examples:
        >>> parse_iso8601("2024-06-06 12:30Z")
        datetime.datetime(2024, 6, 6, 12, 30, tzinfo=datetime.timezone.utc)

    Args:
        iso_str: The ISO 8601 string to parse

    Returns:
        A parsed datetime object.

    Raises:
        ParseError: If the input does not match supported ISO 8601 shapes.
    """
    normalized = iso_str.strip()
    try:
        return _parse_iso8601_unchecked(normalized)
    except ValueError as e:
        raise ParseError(parser="ISO 8601 datetime", value=normalized, reason=str(e)) from e


def _parse_iso8601_unchecked(iso_str: str) -> datetime:
    """Parse ISO 8601 string and raise ValueError on invalid inputs."""
    match = _ISO8601_PATTERN.match(iso_str)
    if not match:
        raise ValueError("value does not match supported pattern YYYY-MM-DD[THH:MM[:SS[.fraction]][Z|±HH:MM|±HHMM]]")

    tz_part = match.group("tz")
    if tz_part and tz_part.upper() != "Z":
        tz_digits = tz_part.replace(":", "")
        hours = int(tz_digits[1:3])
        minutes = int(tz_digits[3:5])
        if hours > _MAX_TZ_OFFSET_HOURS or minutes > _MAX_TZ_OFFSET_MINUTES:
            raise ValueError(f"timezone offset is out of range: {tz_part}")

    normalized = match.group("date")
    if match.group("time") is not None:
        normalized += f"T{match.group('time')}{(tz_part or '').upper()}"
    # fromisoformat truncates fractional seconds beyond microseconds on 3.11+.
    return datetime.fromisoformat(normalized)


def format_date(dt: date | datetime, format_str: str = "%Y-%m-%d") -> str:
    """
    Format a date or datetime object using the specified format.

    Args:
        dt: The date or datetime to format
        format_str: Format string (default ISO format)

    Returns:
        Formatted date string
    """
    if isinstance(dt, datetime):
        dt = dt.date()

    return dt.strftime(format_str)


def format_datetime(dt: datetime, format_str: str = "%Y-%m-%d %H:%M:%S") -> str:
    """
    Format a datetime object using the specified format.

    Args:
        dt: The datetime to format
        format_str: Format string (default ISO format without T)

    Returns:
        Formatted datetime string
    """
    return dt.strftime(format_str)


def to_iso8601(dt: date | datetime) -> str:
    """
    Convert a date or datetime to ISO 8601 format.

    Args:
        dt: Date or datetime to convert

    Returns:
        ISO 8601 formatted string
    """
    if isinstance(dt, date) and not isinstance(dt, datetime):
        return dt.isoformat()

    # It's a datetime
    if not _is_aware_datetime(dt):
        # Assume UTC for datetimes without a usable UTC offset.
        dt = dt.replace(tzinfo=UTC)

    return dt.isoformat()
