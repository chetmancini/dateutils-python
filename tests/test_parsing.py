import datetime as dt
import locale
import multiprocessing
import pickle
from concurrent.futures import ProcessPoolExecutor
from typing import cast
from zoneinfo import ZoneInfo

import pytest

from dateutils import (
    ParseError,
    format_date,
    format_datetime,
    parse_date,
    parse_datetime,
    parse_iso8601,
    to_iso8601,
)

##################
# Parsing and formatting tests
##################


class _IndeterminateTimezone(dt.tzinfo):
    """A tzinfo attached to a datetime that still has no UTC offset."""

    def utcoffset(self, dt: dt.datetime | None) -> None:
        return None

    def dst(self, dt: dt.datetime | None) -> None:
        return None

    def tzname(self, dt: dt.datetime | None) -> None:
        return None


def _parse_error(exc_info: pytest.ExceptionInfo[BaseException]) -> ParseError:
    return cast(ParseError, exc_info.value)


def test_parse_date() -> None:
    """Test parsing date strings in various formats."""
    assert parse_date(" 2024-03-27 ") == dt.date(2024, 3, 27)

    # Test ISO format
    assert parse_date("2024-03-27") == dt.date(2024, 3, 27)

    # Test various formats
    assert parse_date("27/03/2024") == dt.date(2024, 3, 27)  # DD/MM/YYYY
    assert parse_date("03/27/2024", dayfirst=False) == dt.date(2024, 3, 27)  # MM/DD/YYYY
    assert parse_date("27-03-2024") == dt.date(2024, 3, 27)  # DD-MM-YYYY
    assert parse_date("03-27-2024", dayfirst=False) == dt.date(2024, 3, 27)  # MM-DD-YYYY
    assert parse_date("27.03.2024") == dt.date(2024, 3, 27)  # DD.MM.YYYY
    assert parse_date("2024/03/27") == dt.date(2024, 3, 27)  # YYYY/MM/DD

    # Test text formats
    assert parse_date("March 27, 2024") == dt.date(2024, 3, 27)  # Month DD, YYYY
    assert parse_date("27 March 2024") == dt.date(2024, 3, 27)  # DD Month YYYY
    assert parse_date("Mar 27, 2024") == dt.date(2024, 3, 27)  # Mon DD, YYYY
    assert parse_date("27 Mar 2024") == dt.date(2024, 3, 27)  # DD Mon YYYY

    # Test with custom format
    assert parse_date("2024 03 27", formats=["%Y %m %d"]) == dt.date(2024, 3, 27)

    # Test invalid date
    with pytest.raises(ParseError):
        parse_date("not a date")
    with pytest.raises(ParseError):
        parse_date("2024-13-45")  # Invalid month and day


def test_parse_date_dayfirst() -> None:
    """Test parse_date with dayfirst parameter for ambiguous dates."""
    # Unambiguous dates work the same either way
    assert parse_date("2024-07-22") == dt.date(2024, 7, 22)
    assert parse_date("2024-07-22", dayfirst=True) == dt.date(2024, 7, 22)

    # Ambiguous date: 03/04/2024 could be March 4th or April 3rd
    # Explicit dayfirst=False: US style, month first -> March 4th
    assert parse_date("03/04/2024", dayfirst=False) == dt.date(2024, 3, 4)

    # dayfirst=True: European style, day first -> April 3rd
    assert parse_date("03/04/2024", dayfirst=True) == dt.date(2024, 4, 3)

    # Same with dashes
    assert parse_date("03-04-2024", dayfirst=False) == dt.date(2024, 3, 4)  # Explicit month-first behavior
    assert parse_date("03-04-2024", dayfirst=True) == dt.date(2024, 4, 3)  # European

    # Unambiguous because day > 12 (must be day, not month)
    assert parse_date("22/07/2024") == dt.date(2024, 7, 22)  # Unambiguous day-first result
    assert parse_date("22/07/2024", dayfirst=True) == dt.date(2024, 7, 22)

    # Text formats are unambiguous
    assert parse_date("July 22, 2024") == dt.date(2024, 7, 22)
    assert parse_date("22 Jul 2024") == dt.date(2024, 7, 22)
    assert parse_date("July 22, 2024", dayfirst=True) == dt.date(2024, 7, 22)

    # Custom formats ignore dayfirst
    assert parse_date("2024|07|22", formats=["%Y|%m|%d"]) == dt.date(2024, 7, 22)
    assert parse_date("2024|07|22", formats=["%Y|%m|%d"], dayfirst=True) == dt.date(2024, 7, 22)


def test_parse_date_uses_locale_order_when_dayfirst_is_not_specified(monkeypatch: pytest.MonkeyPatch) -> None:
    """Default numeric date parsing should follow the locale's date-order directive."""
    monkeypatch.setattr(locale, "nl_langinfo", lambda _: "%d/%m/%Y")
    assert parse_date("03/04/2024") == dt.date(2024, 4, 3)

    monkeypatch.setattr(locale, "nl_langinfo", lambda _: "%m/%d/%Y")
    assert parse_date("03/04/2024") == dt.date(2024, 3, 4)


def test_parse_datetime_uses_locale_order_when_dayfirst_is_not_specified(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Default numeric datetime parsing should follow the locale's date-order directive."""
    monkeypatch.setattr(locale, "nl_langinfo", lambda _: "%d/%m/%Y")
    assert parse_datetime("03/04/2024 12:00:00") == dt.datetime(2024, 4, 3, 12, 0, 0)

    monkeypatch.setattr(locale, "nl_langinfo", lambda _: "%m/%d/%Y")
    assert parse_datetime("03/04/2024 12:00:00") == dt.datetime(2024, 3, 4, 12, 0, 0)


@pytest.mark.parametrize(
    "locale_format",
    ["%Y.%j", AttributeError, ValueError],
)
def test_parse_date_locale_falls_back_to_monthfirst(
    monkeypatch: pytest.MonkeyPatch, locale_format: str | type[Exception]
) -> None:
    """Unknown or unavailable locale formats retain the historic month-first behavior."""
    if isinstance(locale_format, str):
        monkeypatch.setattr(locale, "nl_langinfo", lambda _: locale_format)
    else:

        def raise_locale_error(_: int) -> str:
            raise locale_format()

        monkeypatch.setattr(locale, "nl_langinfo", raise_locale_error)
    assert parse_date("03/04/2024") == dt.date(2024, 3, 4)


def test_parse_date_locale_errors_fall_back_to_monthfirst(monkeypatch: pytest.MonkeyPatch) -> None:
    """Locale lookup failures retain the historic month-first behavior."""

    def _raise_value_error(_: int) -> str:
        raise ValueError

    monkeypatch.setattr(locale, "nl_langinfo", _raise_value_error)
    assert parse_date("03/04/2024") == dt.date(2024, 3, 4)


def test_parse_date_rejects_ambiguous_numeric_dates() -> None:
    """Import callers can opt into rejecting dates valid in either numeric order."""
    with pytest.raises(ParseError, match="ambiguous numeric date") as exc_info:
        parse_date("03/04/2024", ambiguous="reject")
    assert _parse_error(exc_info).reason == "ambiguous numeric date"

    assert parse_date("22/07/2024", ambiguous="reject") == dt.date(2024, 7, 22)
    assert parse_date("2024-03-04", ambiguous="reject") == dt.date(2024, 3, 4)
    assert parse_date("03/04/2024", formats=["%m/%d/%Y"], ambiguous="reject") == dt.date(2024, 3, 4)
    assert parse_date("03/04/2024", formats=["%m/%d/%Y"], ambiguous="prefer-us") == dt.date(2024, 3, 4)


def test_parse_date_reject_mode_allows_nonmatching_values_to_raise_normal_parse_errors() -> None:
    """Reject mode only changes handling for ambiguous numeric dates."""
    with pytest.raises(ParseError) as exc_info:
        parse_date("not a date", ambiguous="reject")
    assert _parse_error(exc_info).reason != "ambiguous numeric date"


def test_parse_date_rejects_unknown_ambiguous_mode() -> None:
    """Ambiguity handling must use a supported mode."""
    with pytest.raises(ValueError, match="ambiguous must be"):
        parse_date("03/04/2024", ambiguous="prefer-us")


def test_parse_date_english_month_names_locale_independent() -> None:
    """English month-name parsing should not depend on process locale."""
    original_locale = locale.setlocale(locale.LC_TIME)
    try:
        switched = False
        for candidate in ("fr_FR.UTF-8", "de_DE.UTF-8", "es_ES.UTF-8"):
            try:
                locale.setlocale(locale.LC_TIME, candidate)
                switched = True
                break
            except locale.Error:
                continue
        if not switched:
            pytest.skip("No non-English locale available for testing")

        assert parse_date("March 27, 2024") == dt.date(2024, 3, 27)
        assert parse_date("27 Mar 2024") == dt.date(2024, 3, 27)
    finally:
        locale.setlocale(locale.LC_TIME, original_locale)


def test_parse_date_custom_formats_do_not_use_default_fallbacks() -> None:
    """When custom formats are supplied, default format/text parsing should be skipped."""
    with pytest.raises(ParseError):
        parse_date("March 27, 2024", formats=["%Y/%m/%d"])


def test_parse_date_invalid_english_month_name() -> None:
    """Unknown month names should raise ParseError."""
    with pytest.raises(ParseError):
        parse_date("Foober 27, 2024")


def test_parse_date_invalid_calendar_dates() -> None:
    """Invalid but recognizable calendar dates should raise ParseError."""
    # Feb 29 in non-leap year
    with pytest.raises(ParseError):
        parse_date("2023-02-29")  # 2023 is not a leap year
    with pytest.raises(ParseError) as exc_info:
        parse_date("Feb 29, 2023")
    assert "invalid calendar date" in _parse_error(exc_info).reason

    # Feb 30 never exists
    with pytest.raises(ParseError):
        parse_date("2024-02-30")
    with pytest.raises(ParseError):
        parse_date("February 30, 2024")

    # April, June, September, November have 30 days (not 31)
    with pytest.raises(ParseError) as exc_info:
        parse_date("2024-04-31")  # April has 30 days
    assert "invalid calendar date" in _parse_error(exc_info).reason
    with pytest.raises(ParseError):
        parse_date("2024-06-31")  # June has 30 days
    with pytest.raises(ParseError):
        parse_date("2024-09-31")  # September has 30 days
    with pytest.raises(ParseError):
        parse_date("2024-11-31")  # November has 30 days

    # Invalid month
    with pytest.raises(ParseError):
        parse_date("2024-13-01")
    with pytest.raises(ParseError):
        parse_date("2024-00-15")

    # Invalid day
    with pytest.raises(ParseError):
        parse_date("2024-01-32")
    with pytest.raises(ParseError):
        parse_date("2024-01-00")

    # Valid leap year Feb 29 should work
    assert parse_date("2024-02-29") == dt.date(2024, 2, 29)  # 2024 is a leap year
    assert parse_date("Feb 29, 2024") == dt.date(2024, 2, 29)


def test_parse_date_errors_include_details() -> None:
    """Date parsing should raise ParseError with useful details."""
    assert parse_date("03/04/2024", dayfirst=True) == dt.date(2024, 4, 3)
    assert parse_date("2024|03|27", formats=["%Y|%m|%d"]) == dt.date(2024, 3, 27)

    with pytest.raises(ParseError, match="Failed to parse date") as exc_info:
        parse_date("not a date")

    err = _parse_error(exc_info)
    assert err.parser == "date"
    assert err.value == "not a date"
    assert "supported format" in err.reason
    assert "%Y-%m-%d" in err.attempted_formats

    with pytest.raises(ParseError, match="no formats were provided"):
        parse_date("2024-03-27", formats=[])


@pytest.mark.parametrize("formats", [[], ["%Y-%m-%d", "%d/%m/%Y"]])
def test_parse_error_pickle_round_trip(formats: list[str]) -> None:
    with pytest.raises(ParseError) as exc_info:
        parse_date("not a date", formats=formats)

    err = _parse_error(exc_info)
    # The test only loads pickle data it created locally.
    restored = pickle.loads(pickle.dumps(err))  # noqa: S301
    assert type(restored) is ParseError
    assert str(restored) == str(err)
    assert restored.args == err.args
    assert restored.parser == err.parser
    assert restored.value == err.value
    assert restored.reason == err.reason
    assert restored.attempted_formats == err.attempted_formats == tuple(formats)


def test_parse_error_does_not_break_process_pool() -> None:
    with ProcessPoolExecutor(max_workers=1, mp_context=multiprocessing.get_context("spawn")) as executor:
        invalid = executor.submit(parse_date, "not a date")
        with pytest.raises(ParseError, match="Failed to parse date"):
            invalid.result(timeout=15)

        valid = executor.submit(parse_date, "2024-03-27")
        assert valid.result(timeout=15) == dt.date(2024, 3, 27)


def test_parse_datetime() -> None:
    """Test parsing datetime strings in various formats."""
    assert parse_datetime(" 2024-03-27T14:30:45Z ") == dt.datetime(2024, 3, 27, 14, 30, 45, tzinfo=dt.UTC)

    # Test ISO format with space separator
    assert parse_datetime("2024-03-27 14:30:45") == dt.datetime(2024, 3, 27, 14, 30, 45)

    # Test ISO format with T separator
    assert parse_datetime("2024-03-27T14:30:45") == dt.datetime(2024, 3, 27, 14, 30, 45)

    # Test with milliseconds
    expected_with_ms = dt.datetime(2024, 3, 27, 14, 30, 45, 123456)
    assert parse_datetime("2024-03-27T14:30:45.123456") == expected_with_ms

    # Test with timezone offset with colon (ISO)
    with_tz_colon = parse_datetime("2024-03-27T14:30:45+02:00")
    assert with_tz_colon is not None
    assert with_tz_colon.tzinfo is not None
    assert with_tz_colon.tzinfo.utcoffset(None) == dt.timedelta(hours=2)

    # Test with timezone offset without colon (ISO)
    with_tz_no_colon = parse_datetime("2024-03-27T14:30:45-0500")
    assert with_tz_no_colon is not None
    assert with_tz_no_colon.tzinfo is not None
    assert with_tz_no_colon.tzinfo.utcoffset(None) == dt.timedelta(hours=-5)

    # Test other date formats with time
    assert parse_datetime("27/03/2024 14:30:45") == dt.datetime(2024, 3, 27, 14, 30, 45)  # DD/MM/YYYY
    assert parse_datetime("03/27/2024 14:30:45", dayfirst=False) == dt.datetime(2024, 3, 27, 14, 30, 45)  # MM/DD/YYYY
    assert parse_datetime("27-03-2024 14:30:45") == dt.datetime(2024, 3, 27, 14, 30, 45)  # DD-MM-YYYY
    assert parse_datetime("2024/03/27 14:30:45") == dt.datetime(2024, 3, 27, 14, 30, 45)  # YYYY/MM/DD
    assert parse_datetime("03/27/2024 14:30:45-0500", dayfirst=False) == dt.datetime(
        2024,
        3,
        27,
        14,
        30,
        45,
        tzinfo=dt.timezone(dt.timedelta(hours=-5)),
    )
    assert parse_datetime("03/27/2024 14:30:45 +02:00", dayfirst=False) == dt.datetime(
        2024,
        3,
        27,
        14,
        30,
        45,
        tzinfo=dt.timezone(dt.timedelta(hours=2)),
    )

    # Test with custom format
    assert parse_datetime("2024|03|27|14|30|45", formats=["%Y|%m|%d|%H|%M|%S"]) == dt.datetime(2024, 3, 27, 14, 30, 45)

    # Test ambiguous date with explicit month-first behavior, consistent with parse_date
    assert parse_datetime("03/04/2024 12:00:00", dayfirst=False) == dt.datetime(2024, 3, 4, 12, 0, 0)

    # Test dayfirst=True interprets ambiguous date as European (day first)
    assert parse_datetime("03/04/2024 12:00:00", dayfirst=True) == dt.datetime(2024, 4, 3, 12, 0, 0)

    # Test dayfirst with dash separator
    assert parse_datetime("03-04-2024 12:00:00", dayfirst=False) == dt.datetime(2024, 3, 4, 12, 0, 0)
    assert parse_datetime("03-04-2024 12:00:00", dayfirst=True) == dt.datetime(2024, 4, 3, 12, 0, 0)

    # Import callers can reject numeric dates that have valid values in either order.
    with pytest.raises(ParseError, match="ambiguous numeric date"):
        parse_datetime("03/04/2024 12:00:00", ambiguous="reject")
    assert parse_datetime("22/07/2024 12:00:00", ambiguous="reject") == dt.datetime(2024, 7, 22, 12, 0, 0)

    # Test invalid datetime
    with pytest.raises(ParseError):
        parse_datetime("not a datetime")
    with pytest.raises(ParseError):
        parse_datetime("2024-03-27T25:70:80")  # Invalid hours, minutes, seconds
    with pytest.raises(ParseError):
        parse_datetime("2024-03-27T14:30:45+25:00")  # Invalid timezone offset


@pytest.mark.parametrize("marker", ["Z", "z"])
@pytest.mark.parametrize(("fraction", "microsecond"), [("", 0), (".123456", 123456)])
def test_parse_datetime_utc_designator(marker: str, fraction: str, microsecond: int) -> None:
    assert parse_datetime(f"2024-03-27T14:30:45{fraction}{marker}") == dt.datetime(
        2024, 3, 27, 14, 30, 45, microsecond, tzinfo=dt.UTC
    )


@pytest.mark.parametrize(
    ("suffix", "format_suffix", "tzinfo"),
    [
        (" +0300 XYZ", " %z XYZ", dt.timezone(dt.timedelta(hours=3))),
        (" XYZ", " XYZ", None),
        ("Z", "Z", dt.UTC),
        (" z", " Z", dt.UTC),
        ("%SZ", "%%SZ", None),
    ],
)
def test_parse_datetime_custom_timezone_suffix(suffix: str, format_suffix: str, tzinfo: dt.tzinfo | None) -> None:
    assert parse_datetime(f"2024-03-27 14:30:45{suffix}", formats=[f"%Y-%m-%d %H:%M:%S{format_suffix}"]) == dt.datetime(
        2024, 3, 27, 14, 30, 45, tzinfo=tzinfo
    )


def test_parse_datetime_custom_utc_designator_after_minutes() -> None:
    assert parse_datetime("2024-03-27T14:30Z", formats=["%Y-%m-%dT%H:%MZ"]) == dt.datetime(
        2024, 3, 27, 14, 30, tzinfo=dt.UTC
    )


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("2024-03-27 14:30:45.123456", dt.datetime(2024, 3, 27, 14, 30, 45, 123456)),
        ("2024/03/27 14:30:45.123456", dt.datetime(2024, 3, 27, 14, 30, 45, 123456)),
        (
            "2024-03-27 14:30:45.123456+02:00",
            dt.datetime(2024, 3, 27, 14, 30, 45, 123456, tzinfo=dt.timezone(dt.timedelta(hours=2))),
        ),
        (
            "2024-03-27 14:30:45.123456-0500",
            dt.datetime(2024, 3, 27, 14, 30, 45, 123456, tzinfo=dt.timezone(dt.timedelta(hours=-5))),
        ),
        (
            "2024-03-27 14:30:45.123456 +02:00",
            dt.datetime(2024, 3, 27, 14, 30, 45, 123456, tzinfo=dt.timezone(dt.timedelta(hours=2))),
        ),
    ],
)
def test_parse_datetime_space_fractional_seconds(value: str, expected: dt.datetime) -> None:
    assert parse_datetime(value) == expected


@pytest.mark.parametrize(
    ("dayfirst", "expected"),
    [
        (False, dt.datetime(2024, 3, 4, 12, 0, 0, 123456)),
        (True, dt.datetime(2024, 4, 3, 12, 0, 0, 123456)),
    ],
)
def test_parse_datetime_space_fractional_respects_dayfirst(dayfirst: bool, expected: dt.datetime) -> None:
    assert parse_datetime("03/04/2024 12:00:00.123456", dayfirst=dayfirst) == expected


def test_parse_datetime_space_fractional_ambiguity() -> None:
    assert parse_datetime("22/07/2024 12:00:00.123456", ambiguous="reject") == dt.datetime(
        2024, 7, 22, 12, 0, 0, 123456
    )
    with pytest.raises(ParseError, match="ambiguous numeric date"):
        parse_datetime("03/04/2024 12:00:00.123456", ambiguous="reject")


def test_parse_datetime_space_fractional_invalid_calendar_date() -> None:
    with pytest.raises(ParseError) as exc_info:
        parse_datetime("2024-02-30 12:00:00.123456")

    assert "invalid calendar date" in _parse_error(exc_info).reason


def test_parse_datetime_invalid_calendar_date_preserves_reason() -> None:
    """Invalid but recognizable datetime calendar dates should raise a specific ParseError."""
    with pytest.raises(ParseError) as exc_info:
        parse_datetime("2024-02-30 12:00:00")

    err = _parse_error(exc_info)
    assert err.parser == "datetime"
    assert err.value == "2024-02-30 12:00:00"
    assert "invalid calendar date" in err.reason


def test_parse_datetime_errors_include_details() -> None:
    """Datetime parsing should raise ParseError with format details on failure."""
    assert parse_datetime("2024-03-27T14:30:45Z") == dt.datetime(2024, 3, 27, 14, 30, 45, tzinfo=dt.UTC)

    with pytest.raises(ParseError, match="Failed to parse datetime"):
        parse_datetime("not a datetime")

    with pytest.raises(ParseError) as exc_info:
        parse_datetime("not a datetime", formats=["%Y|%m|%d"])

    err = _parse_error(exc_info)
    assert err.parser == "datetime"
    assert err.value == "not a datetime"
    assert err.attempted_formats == ("%Y|%m|%d",)

    with pytest.raises(ParseError, match="no formats were provided"):
        parse_datetime("2024-03-27 14:30:45", formats=[])


def test_parse_iso8601() -> None:
    """Test parsing ISO 8601 formatted strings."""
    assert parse_iso8601(" 2024-03-27T14:30:45Z ") == dt.datetime(2024, 3, 27, 14, 30, 45, tzinfo=dt.UTC)

    # Test date only
    assert parse_iso8601("2024-03-27") == dt.datetime(2024, 3, 27)

    # Test date and time
    assert parse_iso8601("2024-03-27T14:30:45") == dt.datetime(2024, 3, 27, 14, 30, 45)

    # Test with milliseconds
    expected_with_ms = dt.datetime(2024, 3, 27, 14, 30, 45, 123000)
    assert parse_iso8601("2024-03-27T14:30:45.123") == expected_with_ms

    # Test with timezone designator Z
    with_z = parse_iso8601("2024-03-27T14:30:45Z")
    assert with_z == dt.datetime(2024, 3, 27, 14, 30, 45, tzinfo=dt.UTC)

    # Test with timezone offset with colon
    with_tz_colon = parse_iso8601("2024-03-27T14:30:45+02:00")
    assert with_tz_colon is not None
    assert with_tz_colon.tzinfo is not None
    assert with_tz_colon.hour == 14
    assert with_tz_colon.tzinfo.utcoffset(None) == dt.timedelta(hours=2)

    # Test with timezone offset without colon
    with_tz_no_colon = parse_iso8601("2024-03-27T14:30:45-0500")
    assert with_tz_no_colon is not None
    assert with_tz_no_colon.tzinfo is not None
    assert with_tz_no_colon.hour == 14
    assert with_tz_no_colon.tzinfo.utcoffset(None) == dt.timedelta(hours=-5)

    # Additional edge cases

    # Test with microseconds precision
    with_microseconds = parse_iso8601("2024-03-27T14:30:45.123456")
    assert with_microseconds is not None
    assert with_microseconds.microsecond == 123456

    # Test with negative timezone at half-hour offset
    half_hour_offset = parse_iso8601("2024-03-27T14:30:45-05:30")
    assert half_hour_offset is not None
    assert half_hour_offset.tzinfo is not None
    assert half_hour_offset.tzinfo.utcoffset(None) == dt.timedelta(hours=-5, minutes=-30)

    # Space separator (RFC 3339)
    assert parse_iso8601("2024-03-27 14:30:45") == dt.datetime(2024, 3, 27, 14, 30, 45)

    # Test with partial time specification
    with pytest.raises(ParseError):
        parse_iso8601("2024-03-27T14")
    assert parse_iso8601("2024-03-27T14:30") == dt.datetime(2024, 3, 27, 14, 30)

    # Test invalid patterns
    with pytest.raises(ParseError):
        parse_iso8601("not iso8601")
    with pytest.raises(ParseError):
        parse_iso8601("2024/03/27")  # Wrong date separator
    with pytest.raises(ParseError):
        parse_iso8601("2024-03-27+0200")  # Timezone without time
    with pytest.raises(ParseError):
        parse_iso8601("2024-03-27+02:00")  # Timezone without time
    with pytest.raises(ParseError):
        parse_iso8601("2024-03-27Z")  # UTC designator without time
    with pytest.raises(ParseError):
        parse_iso8601("2024-03-27.123")  # Fractional seconds without time
    with pytest.raises(ParseError):
        parse_iso8601("2024-03-27.123Z")  # Fractional + timezone without time


def test_parse_iso8601_accepts_rfc3339_variants() -> None:
    """Lowercase t/z, space separators, and optional seconds are accepted."""
    assert parse_iso8601("2024-03-27t14:30:45z") == dt.datetime(2024, 3, 27, 14, 30, 45, tzinfo=dt.UTC)

    plus_two = parse_iso8601("2024-03-27 14:30+02:00")
    assert plus_two.hour == 14
    assert plus_two.minute == 30
    assert plus_two.utcoffset() == dt.timedelta(hours=2)

    minus_half = parse_iso8601("2024-03-27T14:30-0530")
    assert minus_half.utcoffset() == -dt.timedelta(hours=5, minutes=30)

    assert parse_iso8601("2024-03-27 14:30:45.123456789Z").microsecond == 123456


@pytest.mark.parametrize(
    "value",
    [
        "2024-03-27T14",
        "2024-03-27T14:30.5",
        "20240327T143045",
        "2024-03-27  14:30",
        "2024-03-27T14:30:45,5",
        "2024-03-27T14:30:45.+05:00",
        "2024-03-27 14:30+25:00",
        "2024-03-27 25:00",
    ],
)
def test_parse_iso8601_rejects_shapes_outside_contract(value: str) -> None:
    """Shapes outside the supported contract raise ParseError."""
    with pytest.raises(ParseError):
        parse_iso8601(value)


def test_parse_iso8601_malformed_edge_cases() -> None:
    """Test that malformed date+tz and date+fraction combinations are handled correctly."""
    # Fractional seconds with non-Z timezone offset (valid ISO 8601)
    result = parse_iso8601("2024-03-27T14:30:45.123+02:00")
    assert result is not None
    assert result.microsecond == 123000
    assert result.tzinfo is not None
    assert result.tzinfo.utcoffset(None) == dt.timedelta(hours=2)

    result = parse_iso8601("2024-03-27T14:30:45.123456-05:30")
    assert result is not None
    assert result.microsecond == 123456
    assert result.tzinfo is not None
    assert result.tzinfo.utcoffset(None) == dt.timedelta(hours=-5, minutes=-30)

    # Invalid timezone offset values (accepted by regex, rejected by validation)
    with pytest.raises(ParseError):
        parse_iso8601("2024-03-27T14:30:45+25:00")  # Hours > 23
    with pytest.raises(ParseError):
        parse_iso8601("2024-03-27T14:30:45+00:60")  # Minutes > 59
    with pytest.raises(ParseError):
        parse_iso8601("2024-03-27T14:30:45.123+25:00")  # Fraction + invalid tz

    # Invalid calendar dates (accepted by regex, rejected by strptime)
    with pytest.raises(ParseError):
        parse_iso8601("2024-13-01T14:30:45")  # Month 13
    with pytest.raises(ParseError):
        parse_iso8601("2024-02-30T14:30:45")  # Feb 30
    with pytest.raises(ParseError):
        parse_iso8601("2024-00-15T14:30:45")  # Month 0

    # Malformed fraction/tz patterns (rejected by regex)
    with pytest.raises(ParseError):
        parse_iso8601("2024-03-27T14:30:45.")  # Trailing dot, no digits
    with pytest.raises(ParseError):
        parse_iso8601("2024-03-27TZ")  # T without time, then Z
    with pytest.raises(ParseError):
        parse_iso8601("2024-03-27T+02:00")  # T without time, then tz offset
    with pytest.raises(ParseError):
        parse_iso8601("2024-03-27T.123")  # T without time, then fraction


def test_parse_iso8601_nanosecond_truncation() -> None:
    """Test that nanosecond precision is truncated to microseconds."""
    # Nanosecond precision (9 digits) should be truncated to microseconds (6 digits)
    result = parse_iso8601("2024-03-27T14:30:45.123456789")
    assert result is not None
    assert result.microsecond == 123456  # Truncated from .123456789

    # 7 digits should be truncated
    result = parse_iso8601("2024-03-27T14:30:45.1234567")
    assert result is not None
    assert result.microsecond == 123456

    # Exactly 6 digits should work as-is
    result = parse_iso8601("2024-03-27T14:30:45.999999")
    assert result is not None
    assert result.microsecond == 999999

    # With timezone and nanoseconds
    result = parse_iso8601("2024-03-27T14:30:45.123456789Z")
    assert result is not None
    assert result.microsecond == 123456
    assert result.tzinfo == dt.UTC


def test_parse_iso8601_invalid_values_raise() -> None:
    """Invalid calendar/time/offset values should raise ParseError."""
    with pytest.raises(ParseError):
        parse_iso8601("2024-02-30")
    with pytest.raises(ParseError):
        parse_iso8601("2024-13-01")
    with pytest.raises(ParseError):
        parse_iso8601("2024-03-27T25:00:00")
    with pytest.raises(ParseError):
        parse_iso8601("2024-03-27T14:30:45+24:00")
    with pytest.raises(ParseError):
        parse_iso8601("2024-03-27T14:30:45+02:99")


def test_parse_iso8601_errors_include_details() -> None:
    """ISO parsing should raise ParseError with clear reasons."""
    assert parse_iso8601("2024-03-27T14:30:45+02:00") == dt.datetime(
        2024,
        3,
        27,
        14,
        30,
        45,
        tzinfo=dt.timezone(dt.timedelta(hours=2)),
    )

    with pytest.raises(ParseError, match="supported pattern"):
        parse_iso8601("2024-03-27T14")

    with pytest.raises(ParseError, match="timezone offset is out of range"):
        parse_iso8601("2024-03-27T14:30:45+25:00")

    with pytest.raises(ParseError) as exc_info:
        parse_iso8601("2024-02-30")

    err = _parse_error(exc_info)
    assert err.parser == "ISO 8601 datetime"
    assert err.value == "2024-02-30"
    assert err.reason
    assert "invalid value" not in err.reason


def test_format_date() -> None:
    """Test formatting dates."""
    test_date = dt.date(2024, 3, 27)

    # Test default ISO format
    assert format_date(test_date) == "2024-03-27"

    # Test custom formats
    assert format_date(test_date, "%d/%m/%Y") == "27/03/2024"
    assert format_date(test_date, "%m/%d/%Y") == "03/27/2024"
    assert format_date(test_date, "%B %d, %Y") == "March 27, 2024"
    assert format_date(test_date, "%A, %d %B %Y") == "Wednesday, 27 March 2024"

    # Test with datetime input
    test_datetime = dt.datetime(2024, 3, 27, 14, 30, 45)
    assert format_date(test_datetime) == "2024-03-27"  # Should extract just the date part


def test_format_datetime() -> None:
    """Test formatting datetimes."""
    test_datetime = dt.datetime(2024, 3, 27, 14, 30, 45)

    # Test default format
    assert format_datetime(test_datetime) == "2024-03-27 14:30:45"

    # Test custom formats
    assert format_datetime(test_datetime, "%Y-%m-%dT%H:%M:%S") == "2024-03-27T14:30:45"
    assert format_datetime(test_datetime, "%d/%m/%Y %H:%M") == "27/03/2024 14:30"
    assert format_datetime(test_datetime, "%B %d, %Y, %I:%M %p") == "March 27, 2024, 02:30 PM"

    # With timezone
    test_datetime_tz = dt.datetime(2024, 3, 27, 14, 30, 45, tzinfo=dt.UTC)
    assert format_datetime(test_datetime_tz, "%Y-%m-%d %H:%M:%S %Z") == "2024-03-27 14:30:45 UTC"


def test_to_iso8601() -> None:
    """Test converting to ISO 8601 format."""
    # Test with date
    test_date = dt.date(2024, 3, 27)
    assert to_iso8601(test_date) == "2024-03-27"

    # Test with naive datetime (should assume UTC)
    test_datetime = dt.datetime(2024, 3, 27, 14, 30, 45)
    # Should add UTC timezone and format with timezone info
    assert to_iso8601(test_datetime) == "2024-03-27T14:30:45+00:00"

    # Test with timezone-aware datetime
    ny_dt = dt.datetime(2024, 3, 27, 10, 30, 45, tzinfo=ZoneInfo("America/New_York"))
    # Should preserve timezone in output
    iso_ny = to_iso8601(ny_dt)
    assert "2024-03-27T10:30:45" in iso_ny
    assert "-04:00" in iso_ny or "-05:00" in iso_ny  # Depending on DST


def test_to_iso8601_treats_indeterminate_timezones_as_naive_utc() -> None:
    """A datetime without a usable offset gets the same UTC suffix as a naive value."""
    indeterminate = dt.datetime(2024, 3, 27, 14, 30, 45, tzinfo=_IndeterminateTimezone())

    assert to_iso8601(indeterminate) == to_iso8601(indeterminate.replace(tzinfo=None))
