import datetime as dt
import errno
import inspect
from typing import Any, cast
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import pytest
from freezegun import freeze_time

from dateutils import (
    InvalidTimezoneError,
    convert_timezone,
    datetime_to_utc,
    format_timezone_offset,
    get_available_timezones,
    get_timezone_offset,
    localize_datetime,
    now_in_timezone,
    timezones,
    today_in_timezone,
)

##################
# Timezone operations tests
##################


class _IndeterminateTimezone(dt.tzinfo):
    """A tzinfo attached to a datetime that still has no UTC offset."""

    def utcoffset(self, dt: dt.datetime | None) -> None:
        return None

    def dst(self, dt: dt.datetime | None) -> None:
        return None

    def tzname(self, dt: dt.datetime | None) -> None:
        return None


def test_get_available_timezones() -> None:
    """Test that get_available_timezones returns a sorted list of timezone names."""
    timezones = get_available_timezones()
    assert isinstance(timezones, list)
    assert len(timezones) > 0
    assert all(isinstance(tz, str) for tz in timezones)
    assert timezones == sorted(timezones)  # Check they're sorted

    # Check for common timezones
    assert "UTC" in timezones
    assert "America/New_York" in timezones
    assert "Europe/London" in timezones


def test_get_available_timezones_returns_fresh_list() -> None:
    """The returned list should be safe to mutate without affecting future calls."""
    first = get_available_timezones()
    first.append("Fake/Timezone")

    second = get_available_timezones()
    assert "Fake/Timezone" not in second


@freeze_time("2024-03-27 12:00:00", tz_offset=0)  # UTC time
def test_now_in_timezone() -> None:
    """Test getting current time in different timezones."""
    # Get NY time (UTC-5 or UTC-4 depending on DST)
    ny_now = now_in_timezone("America/New_York")
    assert ny_now.tzinfo is not None
    assert ny_now.tzname() == "EDT"

    # In March 2024, NY is in EDT (UTC-4)
    assert ny_now.hour == 8  # 12 UTC - 4 = 8 EDT

    # Test Tokyo (UTC+9)
    tokyo_now = now_in_timezone("Asia/Tokyo")
    assert tokyo_now.tzinfo is not None
    assert tokyo_now.tzname() == "JST"
    assert tokyo_now.hour == 21  # 12 UTC + 9 = 21 JST


@freeze_time("2024-03-27 23:30:00", tz_offset=0)  # UTC time near midnight
def test_today_in_timezone() -> None:
    """Test getting current date in different timezones."""
    # UTC date
    assert today_in_timezone("UTC") == dt.date(2024, 3, 27)

    # New York (UTC-4 in March 2024) date
    # 23:30 UTC = 19:30 EDT, still same day
    assert today_in_timezone("America/New_York") == dt.date(2024, 3, 27)

    # Tokyo (UTC+9) date
    # 23:30 UTC = 08:30 next day in Tokyo
    assert today_in_timezone("Asia/Tokyo") == dt.date(2024, 3, 28)


def test_convert_timezone() -> None:
    """Test converting datetime between timezones."""
    # Create a datetime in UTC
    utc_dt = dt.datetime(2024, 3, 27, 12, 0, 0, tzinfo=dt.UTC)

    # Convert to New York (EDT in March 2024, UTC-4)
    ny_dt = convert_timezone(utc_dt, "America/New_York")
    assert ny_dt.tzname() == "EDT"
    assert ny_dt.hour == 8  # 12 - 4 = 8
    assert ny_dt.date() == utc_dt.date()

    # Convert to Tokyo (UTC+9)
    tokyo_dt = convert_timezone(utc_dt, "Asia/Tokyo")
    assert tokyo_dt.tzname() == "JST"
    assert tokyo_dt.hour == 21  # 12 + 9 = 21
    assert tokyo_dt.date() == utc_dt.date()

    # Test with a non-UTC starting timezone
    ny_dt_orig = dt.datetime(2024, 3, 27, 8, 0, 0, tzinfo=ZoneInfo("America/New_York"))
    tokyo_from_ny = convert_timezone(ny_dt_orig, "Asia/Tokyo")
    assert tokyo_from_ny.hour == 21  # 8 EDT = 21 JST

    # Test error case with naive datetime
    with pytest.raises(ValueError, match="timezone information"):
        convert_timezone(dt.datetime(2024, 3, 27, 12, 0, 0), "America/New_York")

    # Test error case with invalid timezone name (now raises ValueError instead of ZoneInfoNotFoundError)
    with pytest.raises(ValueError, match="Invalid timezone name"):
        convert_timezone(utc_dt, "Invalid/Timezone")

    # Test with empty timezone name
    with pytest.raises((ZoneInfoNotFoundError, ValueError)):
        convert_timezone(utc_dt, "")


def test_localize_datetime() -> None:
    """Naive datetimes can be safely localized outside DST transitions."""
    naive = dt.datetime(2024, 7, 22, 10, 30, 15, 123456)

    localized = localize_datetime(naive, "America/New_York")

    assert localized == dt.datetime(2024, 7, 22, 10, 30, 15, 123456, tzinfo=ZoneInfo("America/New_York"))
    assert localized.fold == 0


def test_localize_datetime_accepts_tzinfo_instances() -> None:
    """A tzinfo instance can be used instead of an IANA timezone name."""
    localized = localize_datetime(dt.datetime(2024, 7, 22, 10, 30), dt.UTC)

    assert localized == dt.datetime(2024, 7, 22, 10, 30, tzinfo=dt.UTC)


def test_localize_datetime_accepts_indeterminate_timezones() -> None:
    """A datetime without a usable offset can still be localized as a wall time."""
    indeterminate = dt.datetime(2024, 7, 22, 10, 30, tzinfo=_IndeterminateTimezone())

    assert localize_datetime(indeterminate, "America/New_York") == dt.datetime(
        2024, 7, 22, 10, 30, tzinfo=ZoneInfo("America/New_York")
    )


@freeze_time("2024-07-22 12:00:00", tz_offset=0)  # UTC time
def test_timezone_functions_accept_tzinfo_instances() -> None:
    """All public timezone-parameter APIs accept tzinfo instances as well as names."""
    fixed_offset = dt.timezone(dt.timedelta(hours=5, minutes=30))

    assert now_in_timezone(dt.UTC).tzinfo == dt.UTC
    assert today_in_timezone(dt.UTC) == dt.date(2024, 7, 22)
    assert convert_timezone(dt.datetime(2024, 7, 22, 10, 30, tzinfo=dt.UTC), fixed_offset) == dt.datetime(
        2024, 7, 22, 16, 0, tzinfo=fixed_offset
    )
    assert get_timezone_offset(fixed_offset) == dt.timedelta(hours=5, minutes=30)
    assert format_timezone_offset(fixed_offset) == "+05:30"


def test_localize_datetime_rejects_aware_datetimes_and_invalid_timezones() -> None:
    """Localization only attaches a timezone to naive values."""
    with pytest.raises(ValueError, match="must be naive"):
        localize_datetime(dt.datetime(2024, 7, 22, 10, 30, tzinfo=dt.UTC), "America/New_York")

    with pytest.raises(ValueError, match="Invalid timezone name"):
        localize_datetime(dt.datetime(2024, 7, 22, 10, 30), "Invalid/Timezone")

    with pytest.raises(TypeError, match="timezone name or datetime.tzinfo"):
        localize_datetime(dt.datetime(2024, 7, 22, 10, 30), cast(Any, 42))


def test_localize_datetime_requires_an_ambiguous_time_policy() -> None:
    """Repeated DST wall times require an explicit earliest or latest choice."""
    ambiguous = dt.datetime(2024, 11, 3, 1, 30)

    with pytest.raises(ValueError, match="is ambiguous"):
        localize_datetime(ambiguous, "America/New_York")

    earliest = localize_datetime(ambiguous, "America/New_York", ambiguous="earliest")
    latest = localize_datetime(ambiguous, "America/New_York", ambiguous="latest")
    assert earliest.fold == 0
    assert latest.fold == 1
    assert datetime_to_utc(earliest) == dt.datetime(2024, 11, 3, 5, 30, tzinfo=dt.UTC)
    assert datetime_to_utc(latest) == dt.datetime(2024, 11, 3, 6, 30, tzinfo=dt.UTC)


def test_localize_datetime_requires_a_nonexistent_time_policy() -> None:
    """Missing DST wall times either raise or use convert_timezone's forward normalization."""
    nonexistent = dt.datetime(2024, 3, 10, 2, 30)

    with pytest.raises(ValueError, match="does not exist"):
        localize_datetime(nonexistent, "America/New_York")

    normalized = localize_datetime(nonexistent, "America/New_York", nonexistent="shift_forward")
    assert normalized == dt.datetime(2024, 3, 10, 3, 30, tzinfo=ZoneInfo("America/New_York"))
    assert normalized.fold == 0


@pytest.mark.parametrize(
    ("ambiguous", "nonexistent", "message"),
    [
        ("first", "raise", "ambiguous must be one of"),
        ("raise", "forward", "nonexistent must be one of"),
    ],
)
def test_localize_datetime_rejects_invalid_dst_policies(ambiguous: str, nonexistent: str, message: str) -> None:
    """Policy names are validated even when the local time is unambiguous."""
    with pytest.raises(ValueError, match=message):
        localize_datetime(
            dt.datetime(2024, 7, 22, 10, 30),
            "America/New_York",
            ambiguous=cast(Any, ambiguous),
            nonexistent=cast(Any, nonexistent),
        )


def test_datetime_to_utc() -> None:
    """Test converting datetime to UTC timezone."""
    # Test with timezone-aware datetime
    ny_dt = dt.datetime(2024, 3, 27, 8, 0, 0, tzinfo=ZoneInfo("America/New_York"))
    utc_dt = datetime_to_utc(ny_dt)
    assert utc_dt.tzinfo == dt.UTC
    assert utc_dt.hour == 12  # 8 EDT = 12 UTC

    # Test with naive datetime (assumes UTC, consistent with epoch_s)
    naive_dt = dt.datetime(2024, 3, 27, 12, 0, 0)
    result = datetime_to_utc(naive_dt)
    assert result.tzinfo == dt.UTC
    assert result.hour == 12  # Naive datetime assumed to be UTC, so hour unchanged


def test_datetime_to_utc_treats_indeterminate_timezones_as_naive_utc() -> None:
    """A datetime without a usable offset follows the naive UTC policy."""
    indeterminate = dt.datetime(2024, 3, 27, 12, 0, tzinfo=_IndeterminateTimezone())

    assert datetime_to_utc(indeterminate) == datetime_to_utc(indeterminate.replace(tzinfo=None))


def test_datetime_to_utc_dst_ambiguous_times() -> None:
    """Test and document datetime_to_utc behavior with DST ambiguous times.

    During DST fall-back (Nov 3, 2024 at 2:00 AM → 1:00 AM in US Eastern),
    times like 1:30 AM occur twice. The `fold` attribute determines which:
    - fold=0 (default): First 1:30 AM (EDT, UTC-4) → 5:30 AM UTC
    - fold=1: Second 1:30 AM (EST, UTC-5) → 6:30 AM UTC
    """
    # First 1:30 AM (fold=0 is default, EDT side of transition)
    first_130am = dt.datetime(2024, 11, 3, 1, 30, 0, tzinfo=ZoneInfo("America/New_York"))
    first_130am_utc = datetime_to_utc(first_130am)
    assert first_130am_utc.hour == 5  # 1:30 AM EDT = 5:30 AM UTC
    assert first_130am_utc.minute == 30

    # Second 1:30 AM (fold=1, EST side of transition)
    second_130am = dt.datetime(2024, 11, 3, 1, 30, 0, tzinfo=ZoneInfo("America/New_York")).replace(fold=1)
    second_130am_utc = datetime_to_utc(second_130am)
    assert second_130am_utc.hour == 6  # 1:30 AM EST = 6:30 AM UTC
    assert second_130am_utc.minute == 30

    # The two occurrences are 1 hour apart in UTC
    time_diff = (second_130am_utc - first_130am_utc).total_seconds()
    assert time_diff == 3600  # 1 hour difference


def test_get_timezone_offset() -> None:
    """Test getting the offset from UTC for a timezone."""
    # Test fixed offset for UTC
    utc_offset = get_timezone_offset("UTC")
    assert utc_offset == dt.timedelta(0)

    # Test for New York (could be either EST or EDT)
    ny_offset = get_timezone_offset("America/New_York")
    assert isinstance(ny_offset, dt.timedelta)
    # NY is either UTC-5 (EST) or UTC-4 (EDT)
    assert ny_offset.total_seconds() in (-5 * 3600, -4 * 3600)

    # Test for Tokyo (UTC+9)
    tokyo_offset = get_timezone_offset("Asia/Tokyo")
    assert tokyo_offset == dt.timedelta(hours=9)


def test_format_timezone_offset() -> None:
    """Test formatting timezone offset as string."""
    # Test UTC (always +00:00)
    assert format_timezone_offset("UTC") == "+00:00"

    # Test for a negative offset (NY is UTC-5 or UTC-4)
    ny_offset = format_timezone_offset("America/New_York")
    assert ny_offset in ("-05:00", "-04:00")

    # Test for a positive offset (Tokyo is UTC+9)
    assert format_timezone_offset("Asia/Tokyo") == "+09:00"

    # Test for timezone with half-hour offset (India is UTC+5:30)
    assert format_timezone_offset("Asia/Kolkata") == "+05:30"

    # Test for timezone with 45-minute offset (Nepal is UTC+5:45)
    assert format_timezone_offset("Asia/Kathmandu") == "+05:45"


def test_format_timezone_offset_dst_variance() -> None:
    """Test that format_timezone_offset returns the offset at the current moment.

    For DST zones, the offset varies throughout the year. This test documents
    and verifies this behavior using freezegun.
    """
    # Winter time (EST, UTC-5)
    with freeze_time("2024-01-15 12:00:00", tz_offset=0):
        winter_offset = format_timezone_offset("America/New_York")
        assert winter_offset == "-05:00"

    # Summer time (EDT, UTC-4)
    with freeze_time("2024-07-15 12:00:00", tz_offset=0):
        summer_offset = format_timezone_offset("America/New_York")
        assert summer_offset == "-04:00"

    # Verify UTC is always +00:00 regardless of time
    with freeze_time("2024-01-15 12:00:00", tz_offset=0):
        assert format_timezone_offset("UTC") == "+00:00"
    with freeze_time("2024-07-15 12:00:00", tz_offset=0):
        assert format_timezone_offset("UTC") == "+00:00"


def test_get_timezone_offset_uses_current_moment_by_default() -> None:
    """No-`at` calls keep current-moment behavior for get_timezone_offset."""
    with freeze_time("2024-01-15 12:00:00", tz_offset=0):
        assert get_timezone_offset("America/New_York") == dt.timedelta(hours=-5)
    with freeze_time("2024-07-15 12:00:00", tz_offset=0):
        assert get_timezone_offset("America/New_York") == dt.timedelta(hours=-4)


def test_timezone_offset_explicit_winter_and_summer_wall_times() -> None:
    """Naive explicit `at` values are New York wall times, not UTC instants."""
    assert get_timezone_offset("America/New_York", at=dt.datetime(2024, 1, 15, 12)) == dt.timedelta(hours=-5)
    assert format_timezone_offset("America/New_York", at=dt.datetime(2024, 1, 15, 12)) == "-05:00"
    assert get_timezone_offset("America/New_York", at=dt.datetime(2024, 7, 15, 12)) == dt.timedelta(hours=-4)
    assert format_timezone_offset("America/New_York", at=dt.datetime(2024, 7, 15, 12)) == "-04:00"


def test_timezone_offset_aware_at_converts_across_zones() -> None:
    """An aware `at` is an instant; its source-zone local fields do not matter."""
    tokyo = ZoneInfo("Asia/Tokyo")
    summer_instant = dt.datetime(2024, 7, 15, 21, tzinfo=tokyo)  # 12:00 UTC
    winter_instant = dt.datetime(2024, 1, 15, 21, tzinfo=tokyo)  # 12:00 UTC
    assert get_timezone_offset("America/New_York", at=summer_instant) == dt.timedelta(hours=-4)
    assert format_timezone_offset("America/New_York", at=summer_instant) == "-04:00"
    assert get_timezone_offset("America/New_York", at=winter_instant) == dt.timedelta(hours=-5)


def test_timezone_offset_aware_gap_instant_preserves_instant() -> None:
    """Aware values inside a spring-forward gap keep their attached instant."""
    ny = ZoneInfo("America/New_York")
    gap_dt = dt.datetime(2024, 3, 10, 3, 30, tzinfo=ny).replace(hour=2, fold=1)  # 02:30-04:00
    assert gap_dt.astimezone(dt.UTC) == dt.datetime(2024, 3, 10, 6, 30, tzinfo=dt.UTC)
    # 06:30 UTC is 01:30 EST in New York, before the 07:00 UTC transition.
    assert get_timezone_offset("America/New_York", at=gap_dt) == dt.timedelta(hours=-5)
    assert format_timezone_offset("America/New_York", at=gap_dt) == "-05:00"


def test_format_timezone_offset_retains_sub_minute_seconds() -> None:
    """Offsets with seconds keep them instead of being silently truncated."""
    at_1970 = dt.datetime(1970, 1, 1)
    # Africa/Monrovia used -00:44:30 until 1972-01-07.
    assert get_timezone_offset("Africa/Monrovia", at=at_1970) == dt.timedelta(seconds=-2670)
    assert format_timezone_offset("Africa/Monrovia", at=at_1970) == "-00:44:30"
    # Seconds-bearing fixed tzinfo instances format the same way, with or without `at`.
    secs_zone = dt.timezone(dt.timedelta(hours=5, minutes=45, seconds=30))
    assert format_timezone_offset(secs_zone, at=at_1970) == "+05:45:30"
    assert format_timezone_offset(secs_zone) == "+05:45:30"
    # Whole-minute offsets keep the established +HH:MM/-HH:MM shape.
    assert format_timezone_offset(dt.timezone(dt.timedelta(hours=5, minutes=45)), at=at_1970) == "+05:45"


def test_format_timezone_offset_preserves_fractional_seconds() -> None:
    """Sub-second offsets keep their sign and precision instead of rounding to zero."""
    negative_fraction = dt.timezone(dt.timedelta(microseconds=-500000))
    assert format_timezone_offset(negative_fraction) == "-00:00:00.500000"
    assert format_timezone_offset(negative_fraction, at=dt.datetime(2024, 7, 15, 12)) == "-00:00:00.500000"
    assert format_timezone_offset(dt.timezone(dt.timedelta(microseconds=250000))) == "+00:00:00.250000"
    assert (
        format_timezone_offset(dt.timezone(dt.timedelta(hours=5, minutes=45, seconds=30, microseconds=123000)))
        == "+05:45:30.123000"
    )


def test_timezone_offset_naive_at_matches_localized_equivalent() -> None:
    """A naive non-transition wall time equals its explicitly localized equivalent."""
    wall_time = dt.datetime(2024, 4, 10, 10, 30)
    localized = localize_datetime(wall_time, "America/New_York")
    assert get_timezone_offset("America/New_York", at=wall_time) == (localized.utcoffset() or dt.timedelta(0))

    fixed = dt.timezone(dt.timedelta(hours=5, minutes=30))
    assert get_timezone_offset(fixed, at=dt.datetime(2024, 7, 15, 12)) == dt.timedelta(hours=5, minutes=30)
    assert format_timezone_offset(fixed, at=dt.datetime(2024, 7, 15, 12)) == "+05:30"


@pytest.mark.parametrize(
    ("fold", "expected_offset", "expected_text"),
    [
        (0, dt.timedelta(hours=-4), "-04:00"),
        (1, dt.timedelta(hours=-5), "-05:00"),
    ],
)
def test_timezone_offset_honors_fold_for_ambiguous_wall_times(
    fold: int, expected_offset: dt.timedelta, expected_text: str
) -> None:
    """Repeated fall-back wall times honor `fold` and never raise the ambiguity error."""
    repeated = dt.datetime(2024, 11, 3, 1, 30).replace(fold=fold)
    assert get_timezone_offset("America/New_York", at=repeated) == expected_offset
    assert format_timezone_offset("America/New_York", at=repeated) == expected_text


@pytest.mark.parametrize("fold", [0, 1])
def test_timezone_offset_shifts_nonexistent_wall_time_forward(fold: int) -> None:
    """Spring-forward gaps normalize forward regardless of inherited fold state."""
    gap_wall_time = dt.datetime(2024, 3, 10, 2, 30).replace(fold=fold)
    assert get_timezone_offset("America/New_York", at=gap_wall_time) == dt.timedelta(hours=-4)
    assert format_timezone_offset("America/New_York", at=gap_wall_time) == "-04:00"


@pytest.mark.parametrize("bad_at", [cast(Any, "2024-07-15"), cast(Any, dt.date(2024, 7, 15))])
def test_timezone_offset_rejects_non_datetime_at(bad_at: Any) -> None:
    """Both offset APIs reject non-datetime, non-None `at` values."""
    with pytest.raises(TypeError, match="at must be a datetime or None"):
        get_timezone_offset("America/New_York", at=bad_at)
    with pytest.raises(TypeError, match="at must be a datetime or None"):
        format_timezone_offset("America/New_York", at=bad_at)


def test_timezone_offset_at_is_keyword_only() -> None:
    """Both offset APIs accept `at` only as a keyword argument defaulting to None."""
    for signature in (inspect.signature(get_timezone_offset), inspect.signature(format_timezone_offset)):
        at_parameter = signature.parameters["at"]
        assert at_parameter.kind is inspect.Parameter.KEYWORD_ONLY
        assert at_parameter.default is None


def test_timezone_offset_invalid_zone_with_at_is_unchanged() -> None:
    """Invalid zone names still raise InvalidTimezoneError when `at` is given."""
    with pytest.raises(InvalidTimezoneError, match="Invalid timezone name 'Invalid/Zone'"):
        get_timezone_offset("Invalid/Zone", at=dt.datetime(2024, 7, 15, 12))
    with pytest.raises(InvalidTimezoneError, match="Invalid timezone name 'Bad_TZ'"):
        format_timezone_offset("Bad_TZ", at=dt.datetime(2024, 7, 15, 12))


def test_dst_transitions() -> None:
    """Test handling of DST transitions in timezone functions."""
    # Test converting a datetime during DST transition

    # US DST transition (March 10, 2024, 2am -> 3am)
    # 1:59am (pre-transition)
    pre_dst = dt.datetime(2024, 3, 10, 1, 59, 0, tzinfo=ZoneInfo("America/New_York"))
    # 3:01am (post-transition)
    post_dst = dt.datetime(2024, 3, 10, 3, 1, 0, tzinfo=ZoneInfo("America/New_York"))

    # Convert both to UTC
    from dateutils import datetime_to_utc

    pre_dst_utc = datetime_to_utc(pre_dst)
    post_dst_utc = datetime_to_utc(post_dst)

    # The UTC time difference should be only ~1 hour and 2 minutes, not 2 hours
    # (since 1:59am EST -> 3:01am EDT is actually ~1:02 in real time)
    time_diff = (post_dst_utc - pre_dst_utc).total_seconds()
    assert time_diff == 120  # Only 2 minutes difference in UTC time

    # Explanation: When converting local time to UTC:
    # 1:59am EST = 6:59am UTC
    # 3:01am EDT = 7:01am UTC
    # So the actual difference is just 2 minutes in UTC

    # Test autumn transition (November 3, 2024, 2am -> 1am)
    # 1:30am (first occurrence, EDT)
    before_fallback = dt.datetime(2024, 11, 3, 1, 30, 0, tzinfo=ZoneInfo("America/New_York"))
    # 1:30am (second occurrence, after fallback, EST)
    after_fallback = dt.datetime(2024, 11, 3, 1, 30, 0, tzinfo=ZoneInfo("America/New_York"))
    after_fallback = after_fallback.replace(fold=1)  # Mark as the second occurrence

    # Convert both to UTC
    before_utc = datetime_to_utc(before_fallback)
    after_utc = datetime_to_utc(after_fallback)

    # The second 1:30am should be one hour later in UTC
    assert (after_utc - before_utc).total_seconds() == 3600

    # Test getting current time in a timezone around DST transition
    with freeze_time("2024-03-10 06:30:00", tz_offset=0):  # UTC time during US DST spring forward
        from dateutils import now_in_timezone

        ny_time = now_in_timezone("America/New_York")
        # 6:30 UTC = 1:30 EST (before transition)
        # The DST transition happens at 2:00 AM local time, so at 6:30 UTC
        # it's still 1:30 AM in New York, not 2:30 EDT yet
        assert ny_time.hour == 1
        assert ny_time.minute == 30


def test_dst_midnight_boundary() -> None:
    """Test timezone functions with DST boundaries at or near midnight.

    This tests edge cases where date boundaries and DST transitions interact.
    """
    from dateutils import convert_timezone, now_in_timezone, today_in_timezone

    # === Spring forward: March 10, 2024, 2:00 AM -> 3:00 AM in US Eastern ===

    # Test today_in_timezone right at midnight UTC during spring forward
    # At 2024-03-10 05:00:00 UTC = 2024-03-10 00:00:00 EST (midnight, before transition)
    with freeze_time("2024-03-10 05:00:00", tz_offset=0):
        ny_date = today_in_timezone("America/New_York")
        assert ny_date == dt.date(2024, 3, 10)

    # At 2024-03-10 07:00:00 UTC = 2024-03-10 03:00:00 EDT (after transition)
    with freeze_time("2024-03-10 07:00:00", tz_offset=0):
        ny_date = today_in_timezone("America/New_York")
        assert ny_date == dt.date(2024, 3, 10)
        ny_time = now_in_timezone("America/New_York")
        assert ny_time.hour == 3  # 7 UTC - 4 (EDT) = 3

    # Test convert_timezone across midnight during DST transition
    # 11:30 PM EST on March 9 -> should be 11:30 PM same day
    pre_midnight_utc = dt.datetime(2024, 3, 10, 4, 30, 0, tzinfo=dt.UTC)
    pre_midnight_ny = convert_timezone(pre_midnight_utc, "America/New_York")
    assert pre_midnight_ny.hour == 23
    assert pre_midnight_ny.day == 9  # Still March 9 in NY

    # === Fall back: November 3, 2024, 2:00 AM -> 1:00 AM in US Eastern ===

    # During fall back, 1:00 AM occurs twice. Test the "repeated hour" scenario.
    # At 2024-11-03 05:30:00 UTC = 2024-11-03 01:30:00 EDT (first 1:30 AM)
    with freeze_time("2024-11-03 05:30:00", tz_offset=0):
        ny_time = now_in_timezone("America/New_York")
        assert ny_time.hour == 1
        assert ny_time.minute == 30

    # At 2024-11-03 06:30:00 UTC = 2024-11-03 01:30:00 EST (second 1:30 AM)
    with freeze_time("2024-11-03 06:30:00", tz_offset=0):
        ny_time = now_in_timezone("America/New_York")
        assert ny_time.hour == 1
        assert ny_time.minute == 30

    # Test that date doesn't change incorrectly during fall back midnight
    # At 2024-11-03 04:00:00 UTC = 2024-11-03 00:00:00 EDT (midnight, before fall back)
    with freeze_time("2024-11-03 04:00:00", tz_offset=0):
        ny_date = today_in_timezone("America/New_York")
        assert ny_date == dt.date(2024, 11, 3)

    # At 2024-11-03 08:00:00 UTC = 2024-11-03 03:00:00 EST (after fall back)
    with freeze_time("2024-11-03 08:00:00", tz_offset=0):
        ny_date = today_in_timezone("America/New_York")
        assert ny_date == dt.date(2024, 11, 3)


def test_convert_timezone_dst_nonexistent_time() -> None:
    """Test convert_timezone behavior with times in the DST 'gap'.

    During spring forward (2:00 AM -> 3:00 AM), times like 2:30 AM don't exist.
    Python's ZoneInfo handles this by "folding" forward.
    """
    from dateutils import convert_timezone

    # Create a UTC time that would be 2:30 AM EST (which doesn't exist on March 10, 2024)
    # 2:30 AM EST would be 7:30 UTC, but 7:30 UTC on March 10 is actually 3:30 AM EDT
    utc_time = dt.datetime(2024, 3, 10, 7, 30, 0, tzinfo=dt.UTC)
    ny_time = convert_timezone(utc_time, "America/New_York")

    # 7:30 UTC = 3:30 EDT (since DST has occurred)
    assert ny_time.hour == 3
    assert ny_time.minute == 30
    assert ny_time.tzname() == "EDT"


@pytest.mark.parametrize("fold", [0, 1])
def test_convert_timezone_normalizes_nonexistent_source_time_forward(fold: int) -> None:
    """Gap times normalize forward even for same-zone conversions or inherited fold state."""
    ny_tz = ZoneInfo("America/New_York")
    nonexistent = dt.datetime(2024, 3, 10, 2, 30, tzinfo=ny_tz).replace(fold=fold)

    normalized = convert_timezone(nonexistent, "America/New_York")
    assert normalized == dt.datetime(2024, 3, 10, 3, 30, tzinfo=ny_tz)
    assert normalized.fold == 0

    as_utc = convert_timezone(nonexistent, "UTC")
    assert as_utc == dt.datetime(2024, 3, 10, 7, 30, tzinfo=dt.UTC)


def test_convert_timezone_preserves_ambiguous_source_fold() -> None:
    """Valid repeated wall times should remain distinct on the UTC timeline."""
    ny_tz = ZoneInfo("America/New_York")
    first = dt.datetime(2024, 11, 3, 1, 30, tzinfo=ny_tz)
    second = first.replace(fold=1)

    assert convert_timezone(first, "UTC") == dt.datetime(2024, 11, 3, 5, 30, tzinfo=dt.UTC)
    assert convert_timezone(second, "UTC") == dt.datetime(2024, 11, 3, 6, 30, tzinfo=dt.UTC)


def test_timezone_error_handling() -> None:
    """Test that timezone functions handle invalid timezone names."""
    # Valid timezone should work
    assert now_in_timezone("UTC") is not None
    assert today_in_timezone("America/New_York") is not None

    # now_in_timezone/today_in_timezone still satisfy ZoneInfoNotFoundError handlers
    with pytest.raises(ZoneInfoNotFoundError):
        now_in_timezone("Invalid/Timezone")

    with pytest.raises(ZoneInfoNotFoundError):
        today_in_timezone("Bad_Zone")

    with pytest.raises(ValueError, match="Invalid timezone name 'Invalid/Zone'"):
        get_timezone_offset("Invalid/Zone")

    with pytest.raises(ValueError, match="Invalid timezone name 'Bad_TZ'"):
        format_timezone_offset("Bad_TZ")


@pytest.mark.parametrize(
    ("name", "cause"),
    [
        ("Invalid/Zone", ZoneInfoNotFoundError),
        ("", ValueError),
        ("America/New_York/", (ValueError, ZoneInfoNotFoundError)),
        ("/UTC", (ValueError, ZoneInfoNotFoundError)),
        ("UTC\0", (ValueError, ZoneInfoNotFoundError)),
    ],
)
@pytest.mark.parametrize(
    "call",
    [
        now_in_timezone,
        today_in_timezone,
        get_timezone_offset,
        format_timezone_offset,
        lambda tz: localize_datetime(dt.datetime(2024, 7, 22, 10, 30), tz),
        lambda tz: convert_timezone(dt.datetime(2024, 7, 22, 10, 30, tzinfo=dt.UTC), tz),
    ],
)
def test_invalid_timezone_names_raise_invalid_timezone_error(
    call: Any, name: str, cause: type[Exception] | tuple[type[Exception], ...]
) -> None:
    """Every timezone-name entry point raises the same ValueError/ZoneInfoNotFoundError subclass."""
    with pytest.raises(InvalidTimezoneError) as exc_info:
        call(name)

    assert isinstance(exc_info.value, ValueError)
    assert isinstance(exc_info.value, ZoneInfoNotFoundError)
    assert str(exc_info.value) == f"Invalid timezone name '{name}'. Use get_available_timezones() to see valid options."
    assert isinstance(exc_info.value.__cause__, cause)


def test_timezone_name_too_long_raises_invalid_timezone_error(monkeypatch: pytest.MonkeyPatch) -> None:
    name = "Timezone/" + "x" * 256
    failure = OSError(errno.ENAMETOOLONG, "File name too long")

    def fake_zone_info(key: str) -> ZoneInfo:
        assert key == name
        raise failure

    monkeypatch.setattr(timezones, "ZoneInfo", fake_zone_info)

    with pytest.raises(InvalidTimezoneError) as exc_info:
        now_in_timezone(name)

    assert str(exc_info.value) == f"Invalid timezone name '{name}'. Use get_available_timezones() to see valid options."
    assert exc_info.value.__cause__ is failure


@pytest.mark.parametrize("failure", [OSError(errno.EIO, "I/O error"), ValueError("Invalid TZif file")])
def test_timezone_loading_failures_propagate(monkeypatch: pytest.MonkeyPatch, failure: Exception) -> None:
    def fake_zone_info(_key: str) -> ZoneInfo:
        raise failure

    monkeypatch.setattr(timezones, "ZoneInfo", fake_zone_info)

    with pytest.raises(type(failure)) as exc_info:
        now_in_timezone("America/New_York")

    assert exc_info.value is failure


def test_convert_timezone_validation() -> None:
    """Test that convert_timezone validates inputs properly."""
    utc_dt = dt.datetime(2024, 1, 1, 12, 0, 0, tzinfo=dt.UTC)

    # Valid conversion should work
    result = convert_timezone(utc_dt, "America/New_York")
    assert result.tzinfo is not None

    # Naive datetime should raise ValueError
    naive_dt = dt.datetime(2024, 1, 1, 12, 0, 0)
    with pytest.raises(ValueError, match="Input datetime must include timezone information"):
        convert_timezone(naive_dt, "America/New_York")

    # Invalid timezone should raise ValueError
    with pytest.raises(ValueError, match="Invalid timezone name 'Invalid/Zone'"):
        convert_timezone(utc_dt, "Invalid/Zone")


def test_convert_timezone_rejects_indeterminate_timezones() -> None:
    """Conversion still requires a datetime with a usable UTC offset."""
    indeterminate = dt.datetime(2024, 1, 1, 12, 0, tzinfo=_IndeterminateTimezone())

    with pytest.raises(ValueError, match="Input datetime must include timezone information"):
        convert_timezone(indeterminate, "America/New_York")
