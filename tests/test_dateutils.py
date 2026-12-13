import datetime as dt
import locale
import tomllib
from collections.abc import Callable
from dataclasses import FrozenInstanceError
from importlib.metadata import PackageNotFoundError
from pathlib import Path
from typing import Any, cast
from zoneinfo import ZoneInfo

import pytest
from freezegun import freeze_time

import dateutils
from dateutils import (
    add_business_days,
    age_in_years,
    date_range,
    date_range_generator,
    date_to_quarter,
    date_to_start_of_quarter,
    datetime_end_of_day,
    datetime_start_of_day,
    days_since_weekend,
    days_until_weekend,
    end_of_month,
    end_of_quarter,
    end_of_year,
    epoch_s,
    generate_months,
    generate_quarters,
    generate_weeks,
    generate_years,
    get_days_in_month,
    get_quarter_start_end,
    get_us_federal_holidays,
    get_us_federal_holidays_between,
    get_us_federal_holidays_list,
    get_week_number,
    httpdate,
    is_business_day,
    is_leap_year,
    is_weekend,
    next_business_day,
    next_occurrence,
    previous_business_day,
    start_of_month,
    start_of_quarter,
    start_of_year,
    time_until_next_occurrence,
    utc_from_timestamp,
    utc_truncate_epoch_day,
    workdays_between,
)
from dateutils.dateutils import BusinessCalendar, end_of_week, start_of_week


class _IndeterminateTimezone(dt.tzinfo):
    """A tzinfo attached to a datetime that still has no UTC offset."""

    def utcoffset(self, dt: dt.datetime | None) -> None:
        return None

    def dst(self, dt: dt.datetime | None) -> None:
        return None

    def tzname(self, dt: dt.datetime | None) -> None:
        return None


def test_package_version_matches_pyproject() -> None:
    """Package __version__ should be derived from the pyproject source-of-truth."""
    pyproject_path = Path(__file__).resolve().parent.parent / "pyproject.toml"
    pyproject_version = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))["project"]["version"]
    assert dateutils.__version__ == pyproject_version


def test_version_from_pyproject_helper() -> None:
    """The helper should parse the version from pyproject.toml."""
    assert dateutils._version_from_pyproject() == dateutils.__version__


def test_version_from_pyproject_helper_handles_io_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """The helper should return None when pyproject cannot be read."""

    def _raise_oserror(*_args: object, **_kwargs: object) -> str:
        raise OSError("read failure")

    monkeypatch.setattr(Path, "read_text", _raise_oserror)
    assert dateutils._version_from_pyproject() is None


def test_version_from_pyproject_helper_handles_missing_version_line(monkeypatch: pytest.MonkeyPatch) -> None:
    """The helper should return None if no version line exists in pyproject content."""
    monkeypatch.setattr(Path, "read_text", lambda *_args, **_kwargs: '[project]\nname = "dateutils-python"\n')
    assert dateutils._version_from_pyproject() is None


def test_resolve_version_falls_back_to_pyproject(monkeypatch: pytest.MonkeyPatch) -> None:
    """If package metadata is unavailable, resolve version from pyproject helper."""

    def _raise_not_found(_distribution_name: str) -> str:
        raise PackageNotFoundError

    monkeypatch.setattr(dateutils, "_distribution_version", _raise_not_found)
    monkeypatch.setattr(dateutils, "_version_from_pyproject", lambda: "9.9.9")
    assert dateutils._resolve_version() == "9.9.9"


def test_resolve_version_returns_unknown_when_no_sources(monkeypatch: pytest.MonkeyPatch) -> None:
    """If no version source is available, return the sentinel unknown version."""

    def _raise_not_found(_distribution_name: str) -> str:
        raise PackageNotFoundError

    monkeypatch.setattr(dateutils, "_distribution_version", _raise_not_found)
    monkeypatch.setattr(dateutils, "_version_from_pyproject", lambda: None)
    assert dateutils._resolve_version() == "0+unknown"


@pytest.mark.parametrize(
    "pyproject_contents",
    [
        '[project]\nversion = "1.2.3"\n',
        "[project]\nversion = '1.2.3'\n",
        '# leading comment\n[project]  # table comment\nversion = "1.2.3"  # inline comment\n',
        'version = "9.9.9"\n[tool.example]\nversion = "9.9.9"\n[project]\nversion = "1.2.3"\n',
        '[project]\nversion = "1.2.3"\n[tool.example]\nversion = "9.9.9"\n',
    ],
)
def test_version_from_pyproject_accepts_valid_toml(monkeypatch: pytest.MonkeyPatch, pyproject_contents: str) -> None:
    """The fallback should parse any valid PEP 621 spelling of project.version."""
    monkeypatch.setattr(Path, "read_text", lambda *_args, **_kwargs: pyproject_contents)
    assert dateutils._version_from_pyproject() == "1.2.3"


@pytest.mark.parametrize(
    "pyproject_contents",
    [
        '[project\nversion = "1.2.3"\n',  # malformed TOML
        '[project]\nname = "example"\n',  # missing version
        '[project]\nversion = ""\n',  # empty version
        "[project]\nversion = ''\n",  # empty version
        "[project]\nversion = 7\n",  # non-string version
        "[project]\nversion = true\n",  # non-string version
        "[project]\nversion = ['1.2.3']\n",  # non-string version
        "",
        "[]",
    ],
)
def test_version_from_pyproject_returns_none_for_invalid(
    monkeypatch: pytest.MonkeyPatch, pyproject_contents: str
) -> None:
    """The fallback should return None for malformed or versionless content."""
    monkeypatch.setattr(Path, "read_text", lambda *_args, **_kwargs: pyproject_contents)
    assert dateutils._version_from_pyproject() is None


def test_resolve_version_prefers_distribution_metadata(monkeypatch: pytest.MonkeyPatch) -> None:
    """Distribution metadata wins and the source fallback must not run."""

    def _fail_fallback() -> str:
        raise AssertionError("fallback must not be called when metadata exists")

    monkeypatch.setattr(dateutils, "_distribution_version", lambda _name: "9.9.9")
    monkeypatch.setattr(dateutils, "_version_from_pyproject", _fail_fallback)
    assert dateutils._resolve_version() == "9.9.9"


@freeze_time("2024-03-27")
def test_utc_today() -> None:
    """Test that utc_today returns the current UTC date."""
    from dateutils import utc_today

    assert utc_today() == dt.date(2024, 3, 27)


@freeze_time("2024-03-27 14:30:45", tz_offset=0)
def test_utc_now_seconds() -> None:
    """Test that utc_now_seconds returns the correct Unix timestamp."""
    from dateutils import utc_now_seconds

    expected_timestamp = 1711549845
    assert utc_now_seconds() == expected_timestamp


def test_utc_truncate_epoch_day() -> None:
    """Test truncating a timestamp to the start of the day in UTC."""
    from dateutils import utc_truncate_epoch_day

    # Timestamp for 2024-03-28 15:30:45 UTC
    ts = 1711639845

    # Expected: 2024-03-28 00:00:00 UTC
    expected = 1711584000

    assert utc_truncate_epoch_day(ts) == expected


def test_epoch_s() -> None:
    assert epoch_s(dt.datetime(2014, 4, 14, 15, 16, 44)) == 1397488604


def test_epoch_s_handles_fractional_seconds_without_float_rounding() -> None:
    """Whole epoch seconds should floor exactly on both sides of the epoch."""
    just_before_epoch = dt.datetime(1969, 12, 31, 23, 59, 59, 999999, tzinfo=dt.UTC)
    assert epoch_s(just_before_epoch) == -1

    latest = dt.datetime.max.replace(tzinfo=dt.UTC)
    latest_whole_second = 253402300799
    assert epoch_s(latest) == latest_whole_second
    assert utc_from_timestamp(latest_whole_second) == dt.datetime(9999, 12, 31, 23, 59, 59, tzinfo=dt.UTC)


def test_epoch_s_treats_indeterminate_timezones_as_naive_utc() -> None:
    """A datetime without a usable offset must follow the naive UTC policy."""
    indeterminate = dt.datetime(2024, 1, 1, 12, 0, tzinfo=_IndeterminateTimezone())

    assert epoch_s(indeterminate) == epoch_s(indeterminate.replace(tzinfo=None))


def test_utc_from_timestamp() -> None:
    """Test converting a timestamp to a datetime in UTC timezone."""
    from dateutils import utc_from_timestamp

    # Timestamp for 2024-03-28 15:30:45 UTC
    ts = 1711639845

    result = utc_from_timestamp(ts)
    assert result.year == 2024
    assert result.month == 3
    assert result.day == 28
    assert result.hour == 15
    assert result.minute == 30
    assert result.second == 45
    assert result.tzinfo == dt.UTC


def test_datetime_start_of_day() -> None:
    day = dt.datetime(2016, 11, 23, 5, 4, 3).date()
    assert datetime_start_of_day(day) == dt.datetime(2016, 11, 23, 0, 0, 0)


def test_datetime_end_of_day() -> None:
    day = dt.datetime(2016, 11, 23, 5, 4, 3).date()
    assert datetime_end_of_day(day) == dt.datetime(2016, 11, 23, 23, 59, 59, 999999)


def test_start_of_year() -> None:
    assert dt.datetime(2018, 1, 1) == start_of_year(2018)


def test_end_of_year() -> None:
    assert dt.datetime(2018, 12, 31, 23, 59, 59, 999999) == end_of_year(2018)


@freeze_time("2018-10-12")
def test_generate_years() -> None:
    assert list(generate_years(until=2014)) == [2018, 2017, 2016, 2015, 2014]


def test_generate_years_forward() -> None:
    assert list(generate_years(until=2022, start_year=2020)) == [2020, 2021, 2022]


def test_generate_years_same_year() -> None:
    """Test generate_years when start_year equals until (same year)."""
    assert list(generate_years(until=2024, start_year=2024)) == [2024]


def test_is_leap_year() -> None:
    assert is_leap_year(2020)
    assert not is_leap_year(2021)


@freeze_time("2018-9-12")
def test_generate_quarters() -> None:
    assert list(generate_quarters(until_year=2016, until_q=2)) == [
        (3, 2018),
        (2, 2018),
        (1, 2018),
        (4, 2017),
        (3, 2017),
        (2, 2017),
        (1, 2017),
        (4, 2016),
        (3, 2016),
        (2, 2016),
    ]


@freeze_time("2024-01-15")
def test_generate_quarters_natural_loop_exit() -> None:
    """Test generate_quarters when loop completes naturally without early return."""
    # Start from Q1 2024, generate until Q1 2024 (same quarter) - should yield just one
    quarters = list(generate_quarters(until_year=2024, until_q=1))
    assert quarters == [(1, 2024)]


def test_generate_quarters_forward_custom_start() -> None:
    quarters = list(generate_quarters(until_year=2025, until_q=2, start_year=2024, start_quarter=3))
    assert quarters == [(3, 2024), (4, 2024), (1, 2025), (2, 2025)]


def test_generate_quarters_invalid_until_q() -> None:
    """Invalid until_q values should raise ValueError."""
    with pytest.raises(ValueError, match="until_q must be between 1 and 4, got 0"):
        list(generate_quarters(until_year=2024, until_q=0))

    with pytest.raises(ValueError, match="until_q must be between 1 and 4, got 5"):
        list(generate_quarters(until_year=2024, until_q=5))


def test_generate_quarters_invalid_start_quarter() -> None:
    """Invalid start_quarter values should raise ValueError."""
    with pytest.raises(ValueError, match="start_quarter must be between 1 and 4, got 0"):
        list(generate_quarters(until_year=2024, until_q=1, start_year=2024, start_quarter=0))

    with pytest.raises(ValueError, match="start_quarter must be between 1 and 4, got -1"):
        list(generate_quarters(until_year=2024, until_q=1, start_year=2024, start_quarter=-1))

    with pytest.raises(ValueError, match="start_quarter must be between 1 and 4, got 5"):
        list(generate_quarters(until_year=2024, until_q=1, start_year=2024, start_quarter=5))


@pytest.mark.parametrize("value", [True, False])
def test_generate_quarters_rejects_boolean_until_q(value: bool) -> None:
    """Boolean until_q values must be rejected, not coerced to quarter 0 or 1."""
    with pytest.raises(ValueError, match="until_q must be between 1 and 4, got"):
        list(generate_quarters(until_year=2024, until_q=value, start_year=2024, start_quarter=1))


@pytest.mark.parametrize("value", [True, False])
def test_generate_quarters_rejects_boolean_start_quarter(value: bool) -> None:
    """Boolean start_quarter values must be rejected, not coerced to quarter 0 or 1."""
    with pytest.raises(ValueError, match="start_quarter must be between 1 and 4, got"):
        list(generate_quarters(until_year=2024, until_q=1, start_year=2024, start_quarter=value))


@pytest.mark.parametrize("value", [cast(Any, 2024.5), cast(Any, 2024.0), True, False])
def test_generate_quarters_rejects_non_integer_years(value: Any) -> None:
    with pytest.raises(TypeError, match="year must be an integer"):
        next(generate_quarters(until_year=value, until_q=2, start_year=2024, start_quarter=1))

    with pytest.raises(TypeError, match="year must be an integer"):
        next(generate_quarters(until_year=2024, until_q=2, start_year=value, start_quarter=1))


@pytest.mark.parametrize("value", [cast(Any, 1.5), cast(Any, 1.0), True, False])
def test_generate_quarters_rejects_non_integer_periods(value: Any) -> None:
    with pytest.raises(ValueError, match="until_q must be between 1 and 4, got"):
        next(generate_quarters(until_year=2024, until_q=value, start_year=2024, start_quarter=1))

    with pytest.raises(ValueError, match="start_quarter must be between 1 and 4, got"):
        next(generate_quarters(until_year=2024, until_q=1, start_year=2024, start_quarter=value))


def test_generate_years_honors_zero_start_year() -> None:
    """A falsy but explicit start_year should not be replaced by the default."""
    assert list(generate_years(until=2, start_year=0)) == [0, 1, 2]


@pytest.mark.parametrize("value", [cast(Any, 2024.5), cast(Any, 2024.0), True, False])
def test_generate_years_rejects_non_integer_endpoints(value: Any) -> None:
    with pytest.raises(TypeError, match="year must be an integer"):
        next(generate_years(until=value, start_year=2024))

    with pytest.raises(TypeError, match="year must be an integer"):
        next(generate_years(until=2024, start_year=value))


@freeze_time("2018-9-12")
def test_generate_months() -> None:
    assert list(generate_months(until_year=2017, until_m=8)) == [
        (9, 2018),
        (8, 2018),
        (7, 2018),
        (6, 2018),
        (5, 2018),
        (4, 2018),
        (3, 2018),
        (2, 2018),
        (1, 2018),
        (12, 2017),
        (11, 2017),
        (10, 2017),
        (9, 2017),
        (8, 2017),
    ]


@freeze_time("2024-03-15")
def test_generate_months_natural_loop_exit() -> None:
    """Test generate_months when loop completes naturally without early return."""
    # Start from March 2024, generate until January 2024
    # This ensures we exhaust the outer loop (only year 2024) without early return
    # because until_m=1 means we yield all months from 3 down to 1
    months = list(generate_months(until_year=2024, until_m=1))
    assert months == [(3, 2024), (2, 2024), (1, 2024)]


def test_generate_months_same_month() -> None:
    """Test generate_months when start month equals target month."""
    start = dt.date(2024, 6, 15)
    months = list(generate_months(until_year=2024, until_m=6, start_date=start))
    assert months == [(6, 2024)]


def test_generate_months_forward_custom_start() -> None:
    start = dt.date(2023, 11, 15)
    months = list(generate_months(until_year=2024, until_m=2, start_date=start))
    assert months == [
        (11, 2023),
        (12, 2023),
        (1, 2024),
        (2, 2024),
    ]


@freeze_time("2018-9-12")
def test_generate_weeks() -> None:
    weeks = list(generate_weeks(count=2))
    assert weeks == [
        (dt.date(2018, 9, 9), dt.date(2018, 9, 15)),
        (dt.date(2018, 9, 2), dt.date(2018, 9, 8)),
    ]


@freeze_time("2018-9-12")
def test_generate_weeks_start_on_monday() -> None:
    weeks = list(generate_weeks(count=2, start_on_monday=True))
    assert weeks == [
        (dt.date(2018, 9, 10), dt.date(2018, 9, 16)),
        (dt.date(2018, 9, 3), dt.date(2018, 9, 9)),
    ]


@freeze_time("2024-07-22")
def test_generate_weeks_with_until_date() -> None:
    """Test generate_weeks with until_date parameter."""
    until = dt.date(2024, 7, 10)
    weeks = list(generate_weeks(count=5, until_date=until))
    assert weeks == [
        (dt.date(2024, 7, 21), dt.date(2024, 7, 27)),
        (dt.date(2024, 7, 14), dt.date(2024, 7, 20)),
        (dt.date(2024, 7, 7), dt.date(2024, 7, 13)),
    ]

    # When until_date is in the future we walk forward
    future_until = dt.date(2024, 8, 10)
    future_weeks = list(generate_weeks(count=5, until_date=future_until))
    assert future_weeks == [
        (dt.date(2024, 7, 21), dt.date(2024, 7, 27)),
        (dt.date(2024, 7, 28), dt.date(2024, 8, 3)),
        (dt.date(2024, 8, 4), dt.date(2024, 8, 10)),
    ]


def test_generate_weeks_custom_start_forward() -> None:
    """Custom start_date moving forward toward until_date."""
    start = dt.date(2024, 1, 3)  # Wednesday
    until = dt.date(2024, 1, 20)
    weeks = list(generate_weeks(count=4, start_date=start, until_date=until))
    assert weeks == [
        (dt.date(2023, 12, 31), dt.date(2024, 1, 6)),
        (dt.date(2024, 1, 7), dt.date(2024, 1, 13)),
        (dt.date(2024, 1, 14), dt.date(2024, 1, 20)),
    ]


def test_generate_weeks_custom_start_backward_monday() -> None:
    """Custom start_date moving backward with Monday-based weeks."""
    start = dt.date(2024, 1, 20)
    until = dt.date(2023, 12, 31)
    weeks = list(generate_weeks(count=5, start_date=start, until_date=until, start_on_monday=True))
    # Should include week containing until_date (Dec 25-31 contains Dec 31)
    assert weeks == [
        (dt.date(2024, 1, 15), dt.date(2024, 1, 21)),
        (dt.date(2024, 1, 8), dt.date(2024, 1, 14)),
        (dt.date(2024, 1, 1), dt.date(2024, 1, 7)),
        (dt.date(2023, 12, 25), dt.date(2023, 12, 31)),
    ]


def test_generate_weeks_start_equals_until() -> None:
    """Test generate_weeks when start_date equals until_date.

    When both dates are the same, direction=0 and exactly one week should be yielded.
    """
    same_date = dt.date(2024, 7, 17)  # Wednesday

    # Sunday-based weeks (default)
    weeks = list(generate_weeks(count=10, start_date=same_date, until_date=same_date))
    assert len(weeks) == 1
    # July 17, 2024 (Wed) falls in week Sun Jul 14 - Sat Jul 20
    assert weeks == [(dt.date(2024, 7, 14), dt.date(2024, 7, 20))]

    # Monday-based weeks
    weeks_monday = list(generate_weeks(count=10, start_date=same_date, until_date=same_date, start_on_monday=True))
    assert len(weeks_monday) == 1
    # July 17, 2024 (Wed) falls in week Mon Jul 15 - Sun Jul 21
    assert weeks_monday == [(dt.date(2024, 7, 15), dt.date(2024, 7, 21))]

    # Test with a weekend date
    saturday = dt.date(2024, 7, 20)
    weeks_sat = list(generate_weeks(count=10, start_date=saturday, until_date=saturday))
    assert len(weeks_sat) == 1
    # Saturday Jul 20 falls in week Sun Jul 14 - Sat Jul 20
    assert weeks_sat == [(dt.date(2024, 7, 14), dt.date(2024, 7, 20))]

    # Test with Sunday (week boundary)
    sunday = dt.date(2024, 7, 14)
    weeks_sun = list(generate_weeks(count=10, start_date=sunday, until_date=sunday))
    assert len(weeks_sun) == 1
    assert weeks_sun == [(dt.date(2024, 7, 14), dt.date(2024, 7, 20))]


def test_generate_weeks_negative_count_validation() -> None:
    """generate_weeks should reject negative count values."""
    with pytest.raises(ValueError, match=r"count must be >= 0, got -1"):
        list(generate_weeks(count=-1))


def test_generate_weeks_clips_unrepresentable_boundary_days() -> None:
    """Weeks at the representable date boundaries include only valid dates."""
    assert list(generate_weeks(count=0, start_date=dt.date.min)) == []
    assert list(generate_weeks(count=1, start_date=dt.date.min)) == [(dt.date.min, dt.date(1, 1, 6))]
    assert list(generate_weeks(count=1, start_date=dt.date.max)) == [(dt.date(9999, 12, 26), dt.date.max)]


def test_generate_weeks_stops_at_lower_boundary() -> None:
    """Backward Monday-based iteration stops after the one representable week."""
    assert list(
        generate_weeks(
            count=3,
            start_date=dt.date.min,
            start_on_monday=True,
        )
    ) == [(dt.date.min, dt.date(1, 1, 7))]


def test_generate_weeks_yields_clipped_week_containing_lower_boundary_target() -> None:
    """Backward Sunday-based iteration includes the clipped week containing date.min."""
    assert list(
        generate_weeks(
            count=2,
            start_date=dt.date(1, 1, 7),
            until_date=dt.date.min,
        )
    ) == [
        (dt.date(1, 1, 7), dt.date(1, 1, 13)),
        (dt.date.min, dt.date(1, 1, 6)),
    ]


def test_start_of_week_defaults_to_sunday_start() -> None:
    """The default convention runs Sunday to Saturday, matching generate_weeks."""
    value = dt.date(2024, 7, 17)  # Wednesday
    assert start_of_week(value) == dt.date(2024, 7, 14)
    assert end_of_week(value) == dt.date(2024, 7, 20)


def test_week_helpers_start_on_monday() -> None:
    """start_on_monday switches the week to Monday through Sunday."""
    value = dt.date(2024, 7, 17)  # Wednesday
    assert start_of_week(value, start_on_monday=True) == dt.date(2024, 7, 15)
    assert end_of_week(value, start_on_monday=True) == dt.date(2024, 7, 21)


def test_week_helpers_accept_boundary_days() -> None:
    """Dates already on a week boundary are returned unchanged for that side."""
    sunday = dt.date(2024, 7, 14)
    monday = dt.date(2024, 7, 15)
    saturday = dt.date(2024, 7, 20)
    # Sunday is the default start; Saturday is the default end.
    assert start_of_week(sunday) == sunday
    assert start_of_week(monday) == sunday
    assert end_of_week(sunday) == saturday
    assert end_of_week(saturday) == saturday
    # Monday is the Monday-mode start; Sunday is the Monday-mode end.
    assert start_of_week(monday, start_on_monday=True) == monday
    assert end_of_week(sunday, start_on_monday=True) == sunday


def test_week_helpers_cross_month_and_year_boundaries() -> None:
    """Weeks spanning a month or year boundary use the enclosing calendar week."""
    assert start_of_week(dt.date(2024, 1, 3)) == dt.date(2023, 12, 31)
    assert end_of_week(dt.date(2024, 1, 3)) == dt.date(2024, 1, 6)
    assert start_of_week(dt.date(2024, 5, 29)) == dt.date(2024, 5, 26)
    assert end_of_week(dt.date(2024, 5, 29)) == dt.date(2024, 6, 1)


def test_week_helpers_use_local_date_of_datetime_input() -> None:
    """A datetime input is normalized to its local calendar date without UTC conversion."""
    local_midnight_sunday = dt.datetime(2024, 7, 14, 1, 0, tzinfo=dt.timezone(dt.timedelta(hours=14)))
    # 2024-07-14 01:00 +14 is 2024-07-13 11:00 UTC; the local Sunday must win.
    assert start_of_week(local_midnight_sunday) == dt.date(2024, 7, 14)


def test_week_helpers_clip_at_representable_limits() -> None:
    """date.min and date.max follow generate_weeks clipping instead of overflowing."""
    assert start_of_week(dt.date.min) == dt.date.min
    assert start_of_week(dt.date.min, start_on_monday=True) == dt.date.min
    assert end_of_week(dt.date.max) == dt.date.max
    assert end_of_week(dt.date.max, start_on_monday=True) == dt.date.max
    # Partial boundary weeks: the end ordinal derives from the unclipped start.
    assert end_of_week(dt.date.min) == dt.date(1, 1, 6)
    assert end_of_week(dt.date.min, start_on_monday=True) == dt.date(1, 1, 7)
    assert start_of_week(dt.date.max) == dt.date(9999, 12, 26)
    assert start_of_week(dt.date.max, start_on_monday=True) == dt.date(9999, 12, 27)


@pytest.mark.parametrize("value", ["2024-07-17", 7, None])
def test_week_helpers_reject_non_date_inputs(value: Any) -> None:
    """Non-date values raise TypeError instead of being coerced or defaulted."""
    with pytest.raises(TypeError, match="dt must be a date or datetime"):
        start_of_week(value)
    with pytest.raises(TypeError, match="dt must be a date or datetime"):
        end_of_week(value)


@pytest.mark.parametrize("flag", [1, 0, None])
def test_week_helpers_require_boolean_start_on_monday(flag: Any) -> None:
    """Truthy/falsy substitutes are rejected for the keyword-only flag."""
    with pytest.raises(TypeError, match="start_on_monday must be a bool"):
        start_of_week(dt.date(2024, 7, 17), start_on_monday=flag)
    with pytest.raises(TypeError, match="start_on_monday must be a bool"):
        end_of_week(dt.date(2024, 7, 17), start_on_monday=flag)


@pytest.mark.parametrize(
    ("value", "start_on_monday"),
    [
        (dt.date(2024, 7, 17), False),
        (dt.date(2024, 7, 17), True),
        (dt.date(2024, 1, 3), False),
        (dt.date.min, False),
        (dt.date.min, True),
        (dt.date.max, False),
        (dt.date.max, True),
    ],
)
def test_week_helpers_match_first_generated_week(value: dt.date, start_on_monday: bool) -> None:
    """The helpers agree with generate_weeks for ordinary and boundary dates."""
    first_week = next(generate_weeks(count=1, start_date=value, start_on_monday=start_on_monday))
    assert (
        start_of_week(value, start_on_monday=start_on_monday),
        end_of_week(value, start_on_monday=start_on_monday),
    ) == first_week


def test_date_to_quarter() -> None:
    def to_date(m: int, d: int) -> dt.datetime:
        return dt.datetime(2018, m, d)

    assert date_to_quarter(to_date(1, 6)) == 1
    assert date_to_quarter(to_date(3, 31)) == 1

    assert date_to_quarter(to_date(4, 1)) == 2
    assert date_to_quarter(to_date(6, 30)) == 2

    assert date_to_quarter(to_date(7, 30)) == 3
    assert date_to_quarter(to_date(9, 3)) == 3

    assert date_to_quarter(to_date(10, 1)) == 4
    assert date_to_quarter(to_date(12, 31)) == 4


def test_date_to_start_of_quarter() -> None:
    def to_datetime(m: int, d: int) -> dt.datetime:
        return dt.datetime(2018, m, d, 12, 34, 56, tzinfo=dt.UTC)

    assert dt.date(2018, 1, 1) == date_to_start_of_quarter(to_datetime(1, 6))
    assert dt.date(2018, 1, 1) == date_to_start_of_quarter(to_datetime(3, 31))
    assert dt.date(2018, 4, 1) == date_to_start_of_quarter(to_datetime(4, 1))
    assert dt.date(2018, 4, 1) == date_to_start_of_quarter(to_datetime(6, 30))
    assert dt.date(2018, 7, 1) == date_to_start_of_quarter(to_datetime(7, 30))
    assert dt.date(2018, 7, 1) == date_to_start_of_quarter(to_datetime(9, 3))
    assert dt.date(2018, 10, 1) == date_to_start_of_quarter(to_datetime(10, 1))
    assert dt.date(2018, 10, 1) == date_to_start_of_quarter(to_datetime(12, 31))


def test_date_only_apis_normalize_datetime_inputs() -> None:
    """Date-domain functions should use and return plain local calendar dates."""
    start = dt.datetime(2024, 7, 3, 23, 30, tzinfo=ZoneInfo("America/New_York"))
    end = dt.datetime(2024, 7, 5, 0, 30, tzinfo=ZoneInfo("America/New_York"))
    july_fourth = dt.date(2024, 7, 4)

    assert date_range(start, end) == [
        dt.date(2024, 7, 3),
        dt.date(2024, 7, 4),
        dt.date(2024, 7, 5),
    ]
    assert list(date_range_generator(start, end)) == date_range(start, end)
    assert workdays_between(start, end, holidays=[july_fourth]) == 2
    assert add_business_days(start, 1, holidays=[july_fourth]) == dt.date(2024, 7, 5)
    assert next_business_day(start, holidays=[july_fourth]) == dt.date(2024, 7, 5)
    assert previous_business_day(end, holidays=[july_fourth]) == dt.date(2024, 7, 3)
    assert not is_business_day(dt.datetime(2024, 7, 4, 12, tzinfo=dt.UTC), holidays=[july_fourth])


def test_start_of_quarter() -> None:
    assert start_of_quarter(2024, 1) == dt.datetime(2024, 1, 1)


def test_end_of_quarter() -> None:
    """Test getting the end of a quarter."""
    from dateutils import end_of_quarter

    # Q1 should end on March 31
    assert end_of_quarter(2024, 1) == dt.datetime(2024, 3, 31, 23, 59, 59, 999999)

    # Q2 should end on June 30
    assert end_of_quarter(2024, 2) == dt.datetime(2024, 6, 30, 23, 59, 59, 999999)

    # Q3 should end on September 30
    assert end_of_quarter(2024, 3) == dt.datetime(2024, 9, 30, 23, 59, 59, 999999)

    # Q4 should end on December 31
    assert end_of_quarter(2024, 4) == dt.datetime(2024, 12, 31, 23, 59, 59, 999999)

    # Test non-leap year February (Q1 of 2023)
    assert end_of_quarter(2023, 1) == dt.datetime(2023, 3, 31, 23, 59, 59, 999999)

    # Test leap year February (Q1 of 2024)
    assert end_of_quarter(2024, 1) == dt.datetime(2024, 3, 31, 23, 59, 59, 999999)


def test_start_of_month() -> None:
    """Test getting the start of a month."""
    from dateutils import start_of_month

    assert start_of_month(2024, 2) == dt.datetime(2024, 2, 1)
    assert start_of_month(2023, 12) == dt.datetime(2023, 12, 1)


def test_end_of_month() -> None:
    """Test getting the end of a month."""
    from dateutils import end_of_month

    assert end_of_month(2024, 2) == dt.datetime(2024, 2, 29, 23, 59, 59, 999999)  # Leap year
    assert end_of_month(2023, 2) == dt.datetime(2023, 2, 28, 23, 59, 59, 999999)  # Non-leap year
    assert end_of_month(2024, 4) == dt.datetime(2024, 4, 30, 23, 59, 59, 999999)
    assert end_of_month(2024, 12) == dt.datetime(2024, 12, 31, 23, 59, 59, 999999)


def test_get_days_in_month() -> None:
    """Test getting the number of days in a month."""
    from dateutils import get_days_in_month

    assert get_days_in_month(2024, 2) == 29  # Leap year
    assert get_days_in_month(2023, 2) == 28  # Non-leap year
    assert get_days_in_month(2024, 4) == 30
    assert get_days_in_month(2024, 12) == 31


def test_date_range() -> None:
    """Test generating a range of dates."""
    from dateutils import date_range

    start = dt.date(2024, 3, 1)
    end = dt.date(2024, 3, 5)

    expected = [
        dt.date(2024, 3, 1),
        dt.date(2024, 3, 2),
        dt.date(2024, 3, 3),
        dt.date(2024, 3, 4),
        dt.date(2024, 3, 5),
    ]

    assert date_range(start, end) == expected


def test_workdays_between() -> None:
    """Test counting workdays between dates."""
    from dateutils import workdays_between

    # Monday to Friday (5 workdays)
    start = dt.date(2024, 3, 25)  # Monday
    end = dt.date(2024, 3, 29)  # Friday
    assert workdays_between(start, end) == 5

    # Monday to Monday (6 workdays - excludes weekends)
    start = dt.date(2024, 3, 25)  # Monday
    end = dt.date(2024, 4, 1)  # Monday
    assert workdays_between(start, end) == 6

    # Friday to Monday (2 workdays - excludes weekend)
    start = dt.date(2024, 3, 1)  # Friday
    end = dt.date(2024, 3, 4)  # Monday
    assert workdays_between(start, end) == 2

    # Edge cases

    # Same day (weekday)
    start = end = dt.date(2024, 3, 25)  # Monday
    assert workdays_between(start, end) == 1

    # Same day (weekend)
    start = end = dt.date(2024, 3, 23)  # Saturday
    assert workdays_between(start, end) == 0

    # Same day (holiday)
    holiday = dt.date(2024, 3, 25)  # Monday
    assert workdays_between(holiday, holiday, [holiday]) == 0

    # End date before start date (should raise ValueError now)
    start = dt.date(2024, 3, 4)  # Monday
    end = dt.date(2024, 3, 1)  # Friday of previous week
    with pytest.raises(ValueError, match="must be <= end_date"):
        workdays_between(start, end)


def test_add_business_days() -> None:
    """Test adding business days to a date."""
    from dateutils import add_business_days

    # Add 5 business days from Monday (should be next Monday)
    start = dt.date(2024, 3, 25)  # Monday
    assert add_business_days(start, 5) == dt.date(2024, 4, 1)  # Next Monday

    # Add 3 business days from Wednesday (should be next Monday)
    start = dt.date(2024, 3, 27)  # Wednesday
    assert add_business_days(start, 3) == dt.date(2024, 4, 1)  # Monday

    # Add 1 business day on Friday (should be next Monday)
    start = dt.date(2024, 3, 29)  # Friday
    assert add_business_days(start, 1) == dt.date(2024, 4, 1)  # Monday


@freeze_time("2024-03-27 12:00:00")
def test_pretty_date() -> None:
    """Test pretty date formatting."""
    from dateutils import pretty_date

    # Test "just now"
    now = dt.datetime(2024, 3, 27, 12, 0, 0)
    assert pretty_date(now) == "just now"

    # Test seconds
    seconds_ago = dt.datetime(2024, 3, 27, 11, 59, 30)
    assert pretty_date(seconds_ago) == "30 seconds ago"

    # Test minutes
    minute_ago = dt.datetime(2024, 3, 27, 11, 59, 0)
    assert pretty_date(minute_ago) == "a minute ago"

    # Test hours
    hours_ago = dt.datetime(2024, 3, 27, 10, 0, 0)
    assert pretty_date(hours_ago) == "2 hours ago"

    # Test yesterday
    yesterday = dt.datetime(2024, 3, 26, 12, 0, 0)
    assert pretty_date(yesterday) == "Yesterday"

    # Test days
    days_ago = dt.datetime(2024, 3, 23, 12, 0, 0)
    assert pretty_date(days_ago) == "4 days ago"


@freeze_time("2024-03-27 12:00:00")
def test_pretty_date_future() -> None:
    """Test pretty date formatting for future dates."""
    from dateutils import pretty_date

    # Test "just now" for very near future
    almost_now = dt.datetime(2024, 3, 27, 12, 0, 5)
    assert pretty_date(almost_now) == "just now"

    # Test seconds in future
    seconds_future = dt.datetime(2024, 3, 27, 12, 0, 30)
    assert pretty_date(seconds_future) == "in 30 seconds"

    # Test minutes in future
    minute_future = dt.datetime(2024, 3, 27, 12, 1, 0)
    assert pretty_date(minute_future) == "in a minute"

    # Test hours in future
    hours_future = dt.datetime(2024, 3, 27, 14, 0, 0)
    assert pretty_date(hours_future) == "in 2 hours"

    # Test tomorrow
    tomorrow = dt.datetime(2024, 3, 28, 12, 0, 0)
    assert pretty_date(tomorrow) == "Tomorrow"

    # Test days in future
    days_future = dt.datetime(2024, 3, 31, 12, 0, 0)
    assert pretty_date(days_future) == "in 4 days"

    # Test weeks in future
    weeks_future = dt.datetime(2024, 4, 10, 12, 0, 0)
    assert pretty_date(weeks_future) == "in 2 weeks"


def test_pretty_date_with_now_override_and_timestamp() -> None:
    """Test pretty_date with now_override and integer timestamp."""
    from dateutils import pretty_date

    # Test with now_override and integer timestamp
    now_ts = 1711540800  # 2024-03-27 12:00:00 UTC
    # 30 seconds ago
    past_ts = now_ts - 30
    assert pretty_date(past_ts, now_override=now_ts) == "30 seconds ago"


def test_pretty_date_with_none_timestamp() -> None:
    """Test pretty_date with None timestamp."""
    from dateutils import pretty_date

    # None timestamp should return "just now"
    assert pretty_date(None) == "just now"


def test_pretty_date_with_invalid_timestamp() -> None:
    """Test pretty_date with invalid integer timestamp."""
    from dateutils import pretty_date

    # Very large invalid timestamp should raise ValueError
    invalid_ts = 2**63
    with pytest.raises(ValueError, match=f"Invalid timestamp: {invalid_ts}"):
        pretty_date(invalid_ts)


def test_pretty_date_with_invalid_now_override() -> None:
    """Test pretty_date with invalid now_override timestamp."""
    from dateutils import pretty_date

    invalid_now = 2**63
    with pytest.raises(ValueError, match=f"Invalid now_override timestamp: {invalid_now}"):
        pretty_date(dt.datetime(2024, 3, 27, 12, 0, 0), now_override=invalid_now)


def test_pretty_date_with_datetime_now_override() -> None:
    """Datetime now_override values follow the same naive-UTC and aware-instant rules as timestamp."""
    from dateutils import pretty_date

    # Naive references are treated as UTC, not host-local time.
    naive_reference = dt.datetime(2024, 3, 27, 12, 0, 0)
    assert pretty_date(dt.datetime(2024, 3, 27, 11, 59, 30), naive_reference) == "30 seconds ago"

    # Aware references are compared by instant: 14:00+02:00 is 12:00 UTC.
    aware_reference = dt.datetime(2024, 3, 27, 14, 0, 0, tzinfo=dt.timezone(dt.timedelta(hours=2)))
    assert pretty_date(dt.datetime(2024, 3, 27, 10, 0, 0, tzinfo=dt.UTC), aware_reference) == "2 hours ago"
    assert pretty_date(dt.datetime(2024, 3, 27, 14, 0, 0, tzinfo=dt.UTC), aware_reference) == "in 2 hours"


def test_pretty_date_treats_indeterminate_datetime_now_override_as_naive_utc() -> None:
    """A datetime reference without a usable offset must match its naive replacement."""
    from dateutils import pretty_date

    naive_reference = dt.datetime(2024, 3, 27, 12, 0, 0)
    indeterminate_reference = naive_reference.replace(tzinfo=_IndeterminateTimezone())
    value = dt.datetime(2024, 3, 27, 11, 59, 30)

    assert pretty_date(value, now_override=indeterminate_reference) == pretty_date(value, now_override=naive_reference)


def test_pretty_date_naive_datetime() -> None:
    """Test pretty_date with naive datetime (no tzinfo)."""
    from dateutils import pretty_date

    # Test with naive datetime - should be treated as UTC
    now_ts = 1711540800  # 2024-03-27 12:00:00 UTC
    naive_dt = dt.datetime(2024, 3, 27, 11, 59, 30)  # Naive, 30 seconds before
    result = pretty_date(naive_dt, now_override=now_ts)
    assert result == "30 seconds ago"


def test_pretty_date_treats_indeterminate_timezones_as_naive_utc() -> None:
    """A datetime without a usable offset must not mix naive and aware values."""
    from dateutils import pretty_date

    indeterminate = dt.datetime(2024, 3, 27, 11, 59, 30, tzinfo=_IndeterminateTimezone())
    naive = indeterminate.replace(tzinfo=None)

    assert pretty_date(indeterminate, now_override=1711540800) == pretty_date(naive, now_override=1711540800)


def test_pretty_date_future_extended() -> None:
    """Test pretty_date for extended future date ranges."""
    from dateutils import pretty_date

    now_ts = 1711540800  # 2024-03-27 12:00:00 UTC

    # Test "in X minutes"
    minutes_future = dt.datetime(2024, 3, 27, 12, 15, 0, tzinfo=dt.UTC)
    assert pretty_date(minutes_future, now_override=now_ts) == "in 15 minutes"

    # Test "in an hour"
    one_hour_future = dt.datetime(2024, 3, 27, 13, 30, 0, tzinfo=dt.UTC)
    assert pretty_date(one_hour_future, now_override=now_ts) == "in an hour"

    # Test singular forms for weeks/months/years
    week_future = dt.datetime(2024, 4, 3, 12, 0, 0, tzinfo=dt.UTC)
    assert pretty_date(week_future, now_override=now_ts) == "in 1 week"

    month_future = dt.datetime(2024, 4, 27, 12, 0, 0, tzinfo=dt.UTC)
    assert pretty_date(month_future, now_override=now_ts) == "in 1 month"

    year_future = dt.datetime(2025, 3, 27, 12, 0, 0, tzinfo=dt.UTC)
    assert pretty_date(year_future, now_override=now_ts) == "in 1 year"

    # Test "in X months"
    months_future = dt.datetime(2024, 6, 27, 12, 0, 0, tzinfo=dt.UTC)
    result = pretty_date(months_future, now_override=now_ts)
    assert result == "in 3 months"

    # Test "in X years"
    years_future = dt.datetime(2026, 3, 27, 12, 0, 0, tzinfo=dt.UTC)
    result = pretty_date(years_future, now_override=now_ts)
    assert result == "in 2 years"


def test_pretty_date_past_extended() -> None:
    """Test pretty_date for extended past date ranges."""
    from dateutils import pretty_date

    now_ts = 1711540800  # 2024-03-27 12:00:00 UTC

    # Test "X minutes ago"
    minutes_ago = dt.datetime(2024, 3, 27, 11, 45, 0, tzinfo=dt.UTC)
    assert pretty_date(minutes_ago, now_override=now_ts) == "15 minutes ago"

    # Test "an hour ago"
    one_hour_ago = dt.datetime(2024, 3, 27, 10, 30, 0, tzinfo=dt.UTC)
    assert pretty_date(one_hour_ago, now_override=now_ts) == "an hour ago"

    # Test singular forms for weeks/months/years
    week_ago = dt.datetime(2024, 3, 20, 12, 0, 0, tzinfo=dt.UTC)
    assert pretty_date(week_ago, now_override=now_ts) == "1 week ago"

    month_ago = dt.datetime(2024, 2, 25, 12, 0, 0, tzinfo=dt.UTC)
    assert pretty_date(month_ago, now_override=now_ts) == "1 month ago"

    year_ago = dt.datetime(2023, 3, 28, 12, 0, 0, tzinfo=dt.UTC)
    assert pretty_date(year_ago, now_override=now_ts) == "1 year ago"

    # Test "X weeks ago"
    weeks_ago = dt.datetime(2024, 3, 13, 12, 0, 0, tzinfo=dt.UTC)
    result = pretty_date(weeks_ago, now_override=now_ts)
    assert result == "2 weeks ago"

    # Test "X months ago"
    months_ago = dt.datetime(2023, 12, 27, 12, 0, 0, tzinfo=dt.UTC)
    result = pretty_date(months_ago, now_override=now_ts)
    assert result == "3 months ago"

    # Test "X years ago"
    years_ago = dt.datetime(2022, 3, 27, 12, 0, 0, tzinfo=dt.UTC)
    result = pretty_date(years_ago, now_override=now_ts)
    assert result == "2 years ago"


def test_pretty_date_accepts_float_timestamps() -> None:
    """Test pretty_date accepts float Unix timestamps."""
    from dateutils import pretty_date

    assert pretty_date(1711540800.0 - 3600.5, now_override=1711540800.0) == "an hour ago"
    assert pretty_date(1711540800 - 30.25, now_override=1711540800) == "30 seconds ago"


@pytest.mark.parametrize("value", [float("nan"), float("inf")])
def test_pretty_date_rejects_non_finite_float_timestamps(value: float) -> None:
    """Test pretty_date rejects NaN and infinite timestamps."""
    from dateutils import pretty_date

    with pytest.raises(ValueError, match="Invalid timestamp"):
        pretty_date(value, now_override=1711540800)


def test_pretty_date_rejects_unsupported_timestamp_types() -> None:
    """Test pretty_date rejects unsupported timestamp types."""
    from dateutils import pretty_date

    with pytest.raises(TypeError, match=r"got str"):
        pretty_date(cast(Any, "yesterday"))


@pytest.mark.parametrize("value", [True, False])
def test_pretty_date_rejects_boolean_timestamp(value: bool) -> None:
    """Boolean timestamps must be rejected, not coerced to 0 or 1 seconds."""
    from dateutils import pretty_date

    with pytest.raises(TypeError, match="timestamp must not be a boolean"):
        pretty_date(value, now_override=1711540800)


@pytest.mark.parametrize("value", [True, False])
def test_pretty_date_rejects_boolean_now_override(value: bool) -> None:
    """Boolean now_override values must be rejected, not coerced to 0 or 1 seconds."""
    from dateutils import pretty_date

    with pytest.raises(TypeError, match="now_override must not be a boolean"):
        pretty_date(1711540800, value)


def test_pretty_date_caps_months_below_one_year() -> None:
    """Test pretty_date never prints 12 months before the one year threshold."""
    from dateutils import pretty_date

    now_ts = 1711540800  # 2024-03-27 12:00:00 UTC
    day = 86400

    assert pretty_date(now_ts - 330 * day, now_override=now_ts) == "11 months ago"
    assert pretty_date(now_ts - 360 * day, now_override=now_ts) == "11 months ago"
    assert pretty_date(now_ts - 364 * day, now_override=now_ts) == "11 months ago"
    assert pretty_date(now_ts + 364 * day, now_override=now_ts) == "in 11 months"
    assert pretty_date(now_ts - 365 * day, now_override=now_ts) == "1 year ago"


def test_httpdate_with_utc_aware_datetime() -> None:
    """Test httpdate with a UTC-aware datetime."""
    dt_utc = dt.datetime(2015, 4, 14, 19, 16, 44, tzinfo=dt.UTC)
    result = httpdate(dt_utc)
    assert result == "Tue, 14 Apr 2015 19:16:44 GMT"


def test_httpdate_with_naive_datetime() -> None:
    """Test httpdate with a naive datetime (assumed UTC)."""
    dt_naive = dt.datetime(2025, 12, 31, 23, 59, 59)
    result = httpdate(dt_naive)
    assert result == "Wed, 31 Dec 2025 23:59:59 GMT"


def test_httpdate_treats_indeterminate_timezones_as_naive_utc() -> None:
    """HTTP dates from an indeterminate timezone use the documented naive UTC policy."""
    indeterminate = dt.datetime(2025, 12, 31, 23, 59, 59, tzinfo=_IndeterminateTimezone())

    assert httpdate(indeterminate) == httpdate(indeterminate.replace(tzinfo=None))


def test_httpdate_with_non_utc_timezone() -> None:
    """Test httpdate with a non-UTC timezone converted to UTC."""
    dt_ny = dt.datetime(2015, 4, 14, 15, 16, 44, tzinfo=ZoneInfo("America/New_York"))
    result = httpdate(dt_ny)  # Function converts to UTC before formatting
    assert result == "Tue, 14 Apr 2015 19:16:44 GMT"  # 15:16:44 EDT = 19:16:44 UTC


def test_httpdate_edge_case_leap_year() -> None:
    """Test httpdate with a leap year date."""
    dt_leap = dt.datetime(2020, 2, 29, 12, 0, 0, tzinfo=dt.UTC)
    result = httpdate(dt_leap)
    assert result == "Sat, 29 Feb 2020 12:00:00 GMT"


def test_httpdate_invalid_input() -> None:
    """Test httpdate with invalid input raises an appropriate exception."""
    with pytest.raises(AttributeError):
        httpdate(cast(Any, "not a datetime"))  # Should fail due to missing datetime attrs


def test_httpdate_locale_independence() -> None:
    """httpdate should not be affected by the process locale."""
    test_dt = dt.datetime(2024, 7, 22, 14, 30, 0, tzinfo=dt.UTC)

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

        assert httpdate(test_dt) == "Mon, 22 Jul 2024 14:30:00 GMT"
    finally:
        locale.setlocale(locale.LC_TIME, original_locale)


##################
# Holiday and business day tests
##################


def test_is_weekend() -> None:
    """Test checking if a date falls on a weekend."""
    # Test a Monday (not weekend)
    monday = dt.date(2024, 3, 25)
    assert not is_weekend(monday)

    # Test a Friday (not weekend)
    friday = dt.date(2024, 3, 29)
    assert not is_weekend(friday)

    # Test a Saturday (weekend)
    saturday = dt.date(2024, 3, 30)
    assert is_weekend(saturday)

    # Test a Sunday (weekend)
    sunday = dt.date(2024, 3, 31)
    assert is_weekend(sunday)


def test_workdays_between_with_holidays() -> None:
    """Test counting workdays between dates with holiday exclusions."""
    # Set up a date range spanning multiple weeks
    start = dt.date(2024, 3, 25)  # Monday
    end = dt.date(2024, 4, 5)  # Friday, 2 weeks later

    # Without holidays, should be 10 workdays (Mon-Fri for 2 weeks)
    assert workdays_between(start, end) == 10

    # Define holidays
    holidays = [
        dt.date(2024, 3, 29),  # Good Friday
        dt.date(2024, 4, 1),  # Easter Monday
    ]

    # With holidays, should be 8 workdays (10 - 2 holidays)
    assert workdays_between(start, end, holidays) == 8

    # Test with weekend start/end dates
    weekend_start = dt.date(2024, 3, 23)  # Saturday
    weekend_end = dt.date(2024, 3, 31)  # Sunday

    # Should still count only workdays between (5 days, minus 1 holiday)
    assert workdays_between(weekend_start, weekend_end, holidays) == 4

    # Test with a single day range
    single_day = dt.date(2024, 3, 27)  # Wednesday
    assert workdays_between(single_day, single_day) == 1  # Same day counts as 1

    # Test with holiday on the single day
    holiday_day = dt.date(2024, 3, 29)  # Friday (Good Friday)
    assert workdays_between(holiday_day, holiday_day, holidays) == 0  # Holiday doesn't count


def test_workdays_between_duplicate_holidays() -> None:
    """Test that duplicate holidays are handled correctly (not double-counted)."""
    start = dt.date(2024, 3, 25)  # Monday
    end = dt.date(2024, 3, 29)  # Friday

    # Without holidays: 5 workdays
    assert workdays_between(start, end) == 5

    # With one holiday on Wednesday
    wednesday = dt.date(2024, 3, 27)
    assert workdays_between(start, end, holidays=[wednesday]) == 4

    # With duplicate holidays - should still be 4, not 3
    assert workdays_between(start, end, holidays=[wednesday, wednesday]) == 4
    assert workdays_between(start, end, holidays=[wednesday, wednesday, wednesday]) == 4

    # With multiple different holidays, some duplicated
    thursday = dt.date(2024, 3, 28)
    holidays_with_dupes = [wednesday, thursday, wednesday, thursday, wednesday]
    assert workdays_between(start, end, holidays=holidays_with_dupes) == 3  # 5 - 2 unique holidays


def test_workdays_between_with_generator() -> None:
    """Test that workdays_between works with generator-based holiday inputs."""
    start = dt.date(2024, 3, 25)  # Monday
    end = dt.date(2024, 3, 29)  # Friday

    # Create a generator that yields holidays
    def holiday_generator():
        yield dt.date(2024, 3, 27)  # Wednesday
        yield dt.date(2024, 3, 28)  # Thursday

    # Should work with generator
    assert workdays_between(start, end, holidays=holiday_generator()) == 3


def test_business_day_functions_with_datetime_holidays() -> None:
    """Datetime holiday inputs should be normalized to date values consistently."""
    start = dt.date(2024, 7, 1)  # Monday
    end = dt.date(2024, 7, 5)  # Friday
    holiday_dt = dt.datetime(2024, 7, 4, 12, 0, 0)  # Midday on Thursday

    # Thursday holiday removes one workday.
    assert workdays_between(start, end, holidays=[holiday_dt]) == 4
    # Adding one business day from Wednesday should skip Thursday holiday and land Friday.
    assert add_business_days(dt.date(2024, 7, 3), 1, holidays=[holiday_dt]) == dt.date(2024, 7, 5)
    # The holiday itself should not be considered a business day.
    assert is_business_day(dt.date(2024, 7, 4), holidays=[holiday_dt]) is False


def test_business_day_functions_invalid_holiday_input_type() -> None:
    """Non-date holiday values should raise TypeError."""
    with pytest.raises(TypeError, match="holidays must contain date or datetime values"):
        workdays_between(dt.date(2024, 7, 1), dt.date(2024, 7, 5), holidays=["2024-07-04"])  # ty: ignore[invalid-argument-type]


def test_add_business_days_empty_holiday_generator_uses_fast_path() -> None:
    """An empty holiday generator should behave like no holidays."""

    def empty_holidays():
        if False:
            yield dt.date(2024, 1, 1)

    start = dt.date(2024, 7, 3)  # Wednesday
    assert add_business_days(start, 1, holidays=empty_holidays()) == dt.date(2024, 7, 4)


def test_normalize_holiday_dates_accepts_none() -> None:
    """Internal holiday normalization should handle None as empty input."""
    from dateutils.dateutils import _normalize_holiday_dates

    assert _normalize_holiday_dates(None) == set()


def test_add_business_days_with_holidays() -> None:
    """Test adding business days with holiday exclusions."""
    # Start on a Monday
    start = dt.date(2024, 3, 25)  # Monday

    # Define holidays
    holidays = [
        dt.date(2024, 3, 29),  # Good Friday
        dt.date(2024, 4, 1),  # Easter Monday
    ]

    # Without holidays, adding 5 days should be the next Monday (skipping weekend)
    assert add_business_days(start, 5) == dt.date(2024, 4, 1)  # Monday

    # With holidays, adding 5 days should be Wednesday (skipping weekend and holidays)
    assert add_business_days(start, 5, holidays) == dt.date(2024, 4, 3)  # Wednesday

    # Test adding negative days (going backwards)
    end = dt.date(2024, 4, 5)  # Friday

    # Without holidays, subtracting 5 days should be previous Friday
    assert add_business_days(end, -5) == dt.date(2024, 3, 29)  # Friday

    # With holidays, subtracting 5 days should be Wednesday (skipping holidays)
    assert add_business_days(end, -5, holidays) == dt.date(2024, 3, 27)  # Wednesday

    # Test starting on a weekend
    weekend_start = dt.date(2024, 3, 30)  # Saturday

    # Adding business days from weekend should start from next business day
    assert add_business_days(weekend_start, 1) == dt.date(2024, 4, 1)  # Monday
    assert add_business_days(weekend_start, 1, holidays) == dt.date(2024, 4, 2)  # Tuesday (Monday is holiday)

    # Subtracting business days from weekend (no-holidays fast path)
    assert add_business_days(weekend_start, -1) == dt.date(2024, 3, 29)  # Friday
    sunday_start = dt.date(2024, 3, 31)  # Sunday
    assert add_business_days(sunday_start, 1) == dt.date(2024, 4, 1)  # Monday
    assert add_business_days(sunday_start, -1) == dt.date(2024, 3, 29)  # Friday

    # Test adding 0 days (should return same day if business day, or error/next business day if not)
    assert add_business_days(start, 0) == start  # Monday stays Monday

    # Edge case: adding a large number of days
    assert add_business_days(start, 10, holidays) == dt.date(2024, 4, 10)  # Wednesday, 2 weeks later


def test_add_business_days_negative_cross_year_with_holidays() -> None:
    """Test subtracting business days across year boundary with holidays.

    This tests an edge case where negative business days span multiple years
    and holidays from both years need to be considered.
    """
    # Start on Jan 3, 2025 (Friday)
    start = dt.date(2025, 1, 3)

    # Define holidays spanning both years
    holidays_2024 = [dt.date(2024, 12, 25)]  # Christmas 2024 (Thursday)
    holidays_2025 = [dt.date(2025, 1, 1)]  # New Year's Day 2025 (Wednesday)
    combined_holidays = holidays_2024 + holidays_2025

    # Without holidays: subtract 5 business days from Friday Jan 3, 2025
    # Working backwards: Jan 2 (Thu), Jan 1 (Wed), Dec 31 (Tue), Dec 30 (Mon), Dec 27 (Fri)
    # Skips Dec 28-29 (weekend)
    assert add_business_days(start, -5) == dt.date(2024, 12, 27)

    # With holidays: subtract 5 business days, skipping Jan 1 and Dec 25
    # Working backwards from Jan 3:
    # 1: Jan 2 (Thu) - count
    # 2: Jan 1 (Wed) - HOLIDAY skip, Dec 31 (Tue) - count
    # 3: Dec 30 (Mon) - count
    # 4: Dec 29-28 WEEKEND skip, Dec 27 (Fri) - count
    # 5: Dec 26 (Thu) - count (Dec 25 is holiday but we already passed it)
    assert add_business_days(start, -5, holidays=combined_holidays) == dt.date(2024, 12, 26)

    # Test with more business days to cross the Christmas holiday
    # From Jan 6, 2025 (Monday), subtract 8 business days with holidays
    start2 = dt.date(2025, 1, 6)
    # Working backwards:
    # -1: Jan 3 (Fri)
    # -2: Jan 2 (Thu)
    # -3: Dec 31 (Tue) - skipped Jan 1 holiday
    # -4: Dec 30 (Mon)
    # -5: Dec 27 (Fri) - skipped Dec 28-29 weekend
    # -6: Dec 26 (Thu)
    # -7: Dec 24 (Tue) - skipped Dec 25 holiday
    # -8: Dec 23 (Mon)
    result = add_business_days(start2, -8, holidays=combined_holidays)
    assert result == dt.date(2024, 12, 23)


def test_next_business_day() -> None:
    """Test finding the next business day."""
    # From a Monday
    monday = dt.date(2024, 3, 25)
    assert next_business_day(monday) == dt.date(2024, 3, 26)  # Tuesday

    # From a Friday
    friday = dt.date(2024, 3, 29)
    assert next_business_day(friday) == dt.date(2024, 4, 1)  # Monday (skipping weekend)

    # From a weekend
    saturday = dt.date(2024, 3, 30)
    assert next_business_day(saturday) == dt.date(2024, 4, 1)  # Monday

    # With holidays
    holidays = [dt.date(2024, 4, 1)]  # Easter Monday
    assert next_business_day(friday, holidays) == dt.date(2024, 4, 2)  # Tuesday (skipping weekend and holiday)
    assert next_business_day(saturday, holidays) == dt.date(2024, 4, 2)  # Tuesday


def test_previous_business_day() -> None:
    """Test finding the previous business day."""
    # From a Tuesday
    tuesday = dt.date(2024, 3, 26)
    assert previous_business_day(tuesday) == dt.date(2024, 3, 25)  # Monday

    # From a Monday
    monday = dt.date(2024, 4, 1)
    assert previous_business_day(monday) == dt.date(2024, 3, 29)  # Friday (skipping weekend)

    # From a weekend
    sunday = dt.date(2024, 3, 31)
    assert previous_business_day(sunday) == dt.date(2024, 3, 29)  # Friday

    # With holidays
    holidays = [dt.date(2024, 3, 29)]  # Good Friday
    assert previous_business_day(monday, holidays) == dt.date(2024, 3, 28)  # Thursday (skipping weekend and holiday)
    assert previous_business_day(sunday, holidays) == dt.date(2024, 3, 28)  # Thursday


def test_get_us_federal_holidays_all_2024() -> None:
    """Test getting all US federal holidays for 2024."""
    holidays_2024 = get_us_federal_holidays(2024)
    # Expected count: 5 fixed + 6 floating = 11
    assert len(holidays_2024) == 11
    assert holidays_2024 == sorted(holidays_2024)

    # Check fixed holidays
    assert dt.date(2024, 1, 1) in holidays_2024  # New Year's Day
    assert dt.date(2024, 6, 19) in holidays_2024  # Juneteenth
    assert dt.date(2024, 7, 4) in holidays_2024  # Independence Day
    assert dt.date(2024, 11, 11) in holidays_2024  # Veterans Day
    assert dt.date(2024, 12, 25) in holidays_2024  # Christmas Day

    # Check floating holidays for 2024
    assert dt.date(2024, 1, 15) in holidays_2024  # MLK Day (3rd Mon Jan)
    assert dt.date(2024, 2, 19) in holidays_2024  # Presidents Day (3rd Mon Feb)
    assert dt.date(2024, 5, 27) in holidays_2024  # Memorial Day (Last Mon May)
    assert dt.date(2024, 9, 2) in holidays_2024  # Labor Day (1st Mon Sep)
    assert dt.date(2024, 10, 14) in holidays_2024  # Columbus Day (2nd Mon Oct)
    assert dt.date(2024, 11, 28) in holidays_2024  # Thanksgiving (4th Thu Nov)


def test_get_us_federal_holidays_all_2025() -> None:
    """Test getting all US federal holidays for 2025 (different floating dates)."""
    holidays_2025 = get_us_federal_holidays(2025)
    assert len(holidays_2025) == 11

    # Check a few floating holidays for 2025
    assert dt.date(2025, 1, 20) in holidays_2025  # MLK Day
    assert dt.date(2025, 2, 17) in holidays_2025  # Presidents Day
    assert dt.date(2025, 5, 26) in holidays_2025  # Memorial Day
    assert dt.date(2025, 9, 1) in holidays_2025  # Labor Day
    assert dt.date(2025, 10, 13) in holidays_2025  # Columbus Day
    assert dt.date(2025, 11, 27) in holidays_2025  # Thanksgiving

    # Check fixed holidays remain the same date (different year)
    assert dt.date(2025, 1, 1) in holidays_2025
    assert dt.date(2025, 7, 4) in holidays_2025
    assert dt.date(2025, 12, 25) in holidays_2025


def test_get_us_federal_holidays_rejects_years_before_1971() -> None:
    """Federal holiday rules are only supported from the Uniform Monday era onward."""
    with pytest.raises(ValueError, match="1971"):
        get_us_federal_holidays(1970)

    with pytest.raises(ValueError, match="1971"):
        get_us_federal_holidays_list(1970, observed=True)


@pytest.mark.parametrize(
    ("year", "expected_count"),
    [(1971, 9), (1985, 9), (1986, 10), (2020, 10), (2021, 11)],
)
def test_get_us_federal_holidays_historical_era_counts(year: int, expected_count: int) -> None:
    """The supported eras add MLK Day in 1986 and Juneteenth in 2021."""
    assert len(get_us_federal_holidays(year)) == expected_count


def test_get_us_federal_holidays_uses_historical_veterans_day_schedule() -> None:
    """Veterans Day moved from October back to November in 1978."""
    assert get_us_federal_holidays(1971, ("VETERANS_DAY",)) == [dt.date(1971, 10, 25)]
    assert get_us_federal_holidays(1977, ("VETERANS_DAY",)) == [dt.date(1977, 10, 24)]
    assert get_us_federal_holidays(1978, ("VETERANS_DAY",)) == [dt.date(1978, 11, 11)]
    assert get_us_federal_holidays(1978, ("VETERANS_DAY",), observed=True) == [dt.date(1978, 11, 10)]


def test_get_us_federal_holidays_omits_mlk_day_before_its_first_observance() -> None:
    """Martin Luther King Jr. Day first appears in the federal calendar in 1986."""
    assert get_us_federal_holidays(1985, ("MLK_DAY",)) == []
    assert get_us_federal_holidays(1986, ("MLK_DAY",)) == [dt.date(1986, 1, 20)]


def test_get_us_federal_holidays_excludes_juneteenth_before_2021() -> None:
    """Juneteenth was not a US federal holiday before 2021."""
    holidays_2020 = get_us_federal_holidays(2020)

    assert len(holidays_2020) == 10
    assert dt.date(2020, 6, 19) not in holidays_2020


def test_get_us_federal_holidays_juneteenth_filter_is_empty_before_2021() -> None:
    """JUNETEENTH remains a valid filter but is inactive before 2021."""
    assert get_us_federal_holidays(2020, holiday_types=("JUNETEENTH",)) == []
    assert get_us_federal_holidays(2020, holiday_types=("JUNETEENTH",), observed=True) == []


def test_get_us_federal_holidays_includes_juneteenth_starting_2021() -> None:
    """Juneteenth starts appearing in the federal holiday set in 2021."""
    assert dt.date(2021, 6, 19) in get_us_federal_holidays(2021)
    assert get_us_federal_holidays(2021, holiday_types=("JUNETEENTH",), observed=True) == [dt.date(2021, 6, 18)]


def test_get_us_federal_holidays_filter_fixed() -> None:
    """Test filtering for only fixed holidays."""
    fixed_types = ("NEW_YEARS_DAY", "JUNETEENTH", "INDEPENDENCE_DAY", "VETERANS_DAY", "CHRISTMAS")
    holidays = get_us_federal_holidays(2024, holiday_types=fixed_types)
    assert len(holidays) == 5
    assert dt.date(2024, 1, 1) in holidays
    assert dt.date(2024, 6, 19) in holidays
    assert dt.date(2024, 7, 4) in holidays
    assert dt.date(2024, 11, 11) in holidays
    assert dt.date(2024, 12, 25) in holidays
    # Ensure floating are excluded
    assert dt.date(2024, 1, 15) not in holidays  # MLK Day
    assert dt.date(2024, 11, 28) not in holidays  # Thanksgiving


def test_get_us_federal_holidays_filter_floating() -> None:
    """Test filtering for only floating holidays."""
    floating_types = ("MLK_DAY", "PRESIDENTS_DAY", "MEMORIAL_DAY", "LABOR_DAY", "COLUMBUS_DAY", "THANKSGIVING")
    holidays = get_us_federal_holidays(2024, holiday_types=floating_types)
    assert len(holidays) == 6
    assert dt.date(2024, 1, 15) in holidays
    assert dt.date(2024, 2, 19) in holidays
    assert dt.date(2024, 5, 27) in holidays
    assert dt.date(2024, 9, 2) in holidays
    assert dt.date(2024, 10, 14) in holidays
    assert dt.date(2024, 11, 28) in holidays
    # Ensure fixed are excluded
    assert dt.date(2024, 1, 1) not in holidays  # New Year's Day
    assert dt.date(2024, 7, 4) not in holidays  # Independence Day


def test_get_us_federal_holidays_filter_subset() -> None:
    """Test filtering for a specific subset of holidays."""
    subset_types = ("THANKSGIVING", "CHRISTMAS", "NEW_YEARS_DAY")
    holidays = get_us_federal_holidays(2024, holiday_types=subset_types)
    assert len(holidays) == 3
    assert dt.date(2024, 11, 28) in holidays  # Thanksgiving
    assert dt.date(2024, 12, 25) in holidays  # Christmas
    assert dt.date(2024, 1, 1) in holidays  # New Year's Day
    assert dt.date(2024, 7, 4) not in holidays  # Independence Day (not requested)
    assert dt.date(2024, 1, 15) not in holidays  # MLK Day (not requested)


def test_get_us_federal_holidays_filter_empty() -> None:
    """Test filtering with an empty tuple."""
    holidays = get_us_federal_holidays(2024, holiday_types=())
    assert len(holidays) == 0


def test_get_us_federal_holidays_filter_invalid_type() -> None:
    """Test filtering with an invalid holiday type raises ValueError."""
    with pytest.raises(ValueError, match="Invalid holiday type\\(s\\): INVALID_HOLIDAY"):
        get_us_federal_holidays(2024, holiday_types=("INVALID_HOLIDAY", "CHRISTMAS"))


def test_get_us_federal_holidays_filter_deduplicates_types() -> None:
    """Duplicate holiday types should not produce duplicate dates."""
    holidays = get_us_federal_holidays(2024, holiday_types=("CHRISTMAS", "CHRISTMAS", "NEW_YEARS_DAY"))
    assert holidays == [dt.date(2024, 1, 1), dt.date(2024, 12, 25)]


def test_get_us_federal_holidays_observed_shifts_weekend_fixed_dates() -> None:
    """Observed mode should shift weekend fixed holidays to Friday/Monday."""
    holidays = get_us_federal_holidays(2021, observed=True)
    assert len(holidays) == 11

    # Weekend fixed dates in 2021 are shifted to observed weekdays.
    assert dt.date(2021, 6, 18) in holidays  # Juneteenth observed (Jun 19 is Saturday)
    assert dt.date(2021, 7, 5) in holidays  # Independence Day observed (Jul 4 is Sunday)
    assert dt.date(2021, 12, 24) in holidays  # Christmas observed (Dec 25 is Saturday)

    # Actual weekend fixed dates should not be present in observed mode.
    assert dt.date(2021, 6, 19) not in holidays
    assert dt.date(2021, 7, 4) not in holidays
    assert dt.date(2021, 12, 25) not in holidays


def test_get_us_federal_holidays_observed_new_years_cross_year_boundary() -> None:
    """Observed New Year's Day may fall in the previous calendar year."""
    holidays = get_us_federal_holidays(2022, holiday_types=("NEW_YEARS_DAY",), observed=True)
    assert holidays == [dt.date(2021, 12, 31)]


def test_get_us_federal_holidays_between_includes_observed_new_year_from_next_year() -> None:
    """Observed New Year's Day 2028 (Fri 2027-12-31) is included in a December 2027 range."""
    holidays = get_us_federal_holidays_between(dt.date(2027, 12, 1), dt.date(2027, 12, 31), observed=True)
    assert holidays == [dt.date(2027, 12, 24), dt.date(2027, 12, 31)]


def test_get_us_federal_holidays_between_unobserved_uses_actual_dates() -> None:
    """Without observed=True, holidays keep their actual calendar dates."""
    holidays = get_us_federal_holidays_between(dt.date(2027, 12, 1), dt.date(2027, 12, 31), observed=False)
    assert holidays == [dt.date(2027, 12, 25)]


def test_get_us_federal_holidays_between_matches_union_of_years() -> None:
    """A multi-year range equals the union of the per-year holiday lists."""
    holidays = get_us_federal_holidays_between(dt.date(2023, 1, 1), dt.date(2024, 12, 31))
    assert holidays == sorted(get_us_federal_holidays(2023) + get_us_federal_holidays(2024))


def test_get_us_federal_holidays_between_fixes_workdays_at_year_boundary() -> None:
    """Using the range helper avoids counting the observed New Year's Day as a workday."""
    start, end = dt.date(2027, 12, 1), dt.date(2027, 12, 31)
    holidays = get_us_federal_holidays_between(start, end, observed=True)
    assert workdays_between(start, end, holidays=holidays) == 21


def test_get_us_federal_holidays_between_filters_types_and_accepts_datetimes() -> None:
    """Datetimes use their calendar date and holiday_types filters the result."""
    holidays = get_us_federal_holidays_between(dt.datetime(2024, 1, 1, 9), dt.datetime(2024, 12, 31, 17), ["CHRISTMAS"])
    assert holidays == [dt.date(2024, 12, 25)]


def test_get_us_federal_holidays_between_rejects_reversed_range() -> None:
    """A start date after the end date is rejected."""
    with pytest.raises(ValueError, match=r"must be <= end_date"):
        get_us_federal_holidays_between(dt.date(2024, 12, 31), dt.date(2024, 1, 1))


def test_get_us_federal_holidays_between_rejects_years_before_1971() -> None:
    """Ranges starting before 1971 are unsupported."""
    with pytest.raises(ValueError, match="supported from 1971"):
        get_us_federal_holidays_between(dt.date(1970, 12, 1), dt.date(1971, 12, 31))


def test_get_us_federal_holidays_between_handles_date_max_when_observed() -> None:
    """Observed lookups at date.max must not request year 10000."""
    holidays = get_us_federal_holidays_between(dt.date(9999, 12, 1), dt.date.max, observed=True)
    assert holidays[-1] == dt.date(9999, 12, 24)


def test_get_us_federal_holidays_accepts_any_iterable_of_types() -> None:
    """Lists and sets of holiday types are accepted, not just tuples."""
    assert get_us_federal_holidays(2024, ["MLK_DAY"]) == [dt.date(2024, 1, 15)]
    assert get_us_federal_holidays(2024, {"MLK_DAY"}) == [dt.date(2024, 1, 15)]


def test_get_us_federal_holidays_rejects_string_holiday_types() -> None:
    """A bare string is rejected instead of being split into characters."""
    with pytest.raises(TypeError, match="not a single string"):
        get_us_federal_holidays(2024, cast(Any, "MLK_DAY"))


def test_get_us_federal_holidays_rejects_non_string_holiday_types() -> None:
    """Non-string holiday type entries are rejected."""
    with pytest.raises(TypeError, match="must contain strings, got int"):
        get_us_federal_holidays(2024, cast(Any, ["MLK_DAY", 1]))


def test_get_us_federal_holidays_returns_copy() -> None:
    """Mutating the returned list should not corrupt the cached data."""
    holidays = get_us_federal_holidays(2024)
    assert len(holidays) == 11
    holidays.pop()

    # Subsequent call should still return the full set
    assert len(get_us_federal_holidays(2024)) == 11


##################
# Property-based tests
##################


@pytest.mark.parametrize(
    "date_input",
    [
        dt.date(2024, 1, 1),  # New Year
        dt.date(2024, 2, 29),  # Leap day
        dt.date(2024, 3, 15),  # Regular day
        dt.date(2024, 12, 31),  # Year end
    ],
)
def test_date_add_business_days_properties(date_input: dt.date) -> None:
    """Test mathematical properties of adding business days."""
    from dateutils import add_business_days

    # Property 1: Adding 0 business days returns the same date (if it's a business day)
    if not is_weekend(date_input):
        assert add_business_days(date_input, 0) == date_input

    # Property 2: Adding then subtracting the same number of business days returns original date
    for days in [1, 5, 10]:
        assert add_business_days(add_business_days(date_input, days), -days) == date_input

    # Property 3: Adding days in sequence is the same as adding the sum
    assert add_business_days(add_business_days(date_input, 3), 2) == add_business_days(date_input, 5)


@pytest.mark.parametrize(
    ("year", "expected"),
    [
        (2020, True),  # Divisible by 4 and 400
        (2024, True),  # Divisible by 4 but not 100
        (2100, False),  # Divisible by 100 but not 400
        (2000, True),  # Divisible by 400
        (1900, False),  # Divisible by 100 but not 400
    ],
)
def test_is_leap_year_properties(year: int, expected: bool) -> None:
    """Test mathematical properties of leap year calculations."""
    from dateutils import get_days_in_month, is_leap_year

    assert is_leap_year(year) == expected

    # Property: February has 29 days in leap years, 28 in non-leap years
    if expected:
        assert get_days_in_month(year, 2) == 29
    else:
        assert get_days_in_month(year, 2) == 28


@pytest.mark.parametrize(
    ("date1", "date2", "expected_days"),
    [
        # One week apart, 5 business days
        (dt.date(2024, 3, 25), dt.date(2024, 3, 29), 5),
        # Weekend in between
        (dt.date(2024, 3, 22), dt.date(2024, 3, 25), 2),
        # Same day
        (dt.date(2024, 3, 26), dt.date(2024, 3, 26), 1),
    ],
)
def test_workdays_between_properties(date1: dt.date, date2: dt.date, expected_days: int) -> None:
    """Test mathematical properties of counting business days."""
    from dateutils import workdays_between

    # Property 1: Valid date order should work
    if date1 <= date2:
        assert workdays_between(date1, date2) == expected_days

        # Property 2: Reversed order should raise ValueError (with new validation)
        if date1 < date2:
            with pytest.raises(ValueError, match="must be <= end_date"):
                workdays_between(date2, date1)

    # Property 3: Consistency with next_business_day
    if date1 < date2 and workdays_between(date1, date2) > 0:
        from dateutils import next_business_day

        # The next business day from date1 should be included in the count
        next_day = next_business_day(date1)
        assert workdays_between(next_day, date2) == expected_days - 1


##################
# Validation and Error Handling Tests
##################


def test_start_of_quarter_validation() -> None:
    """Test that start_of_quarter validates quarter input."""
    # Valid quarters should work
    assert start_of_quarter(2024, 1) == dt.datetime(2024, 1, 1)
    assert start_of_quarter(2024, 4) == dt.datetime(2024, 10, 1)

    # Invalid quarters should raise ValueError
    with pytest.raises(ValueError, match="Quarter must be between 1 and 4, got 0"):
        start_of_quarter(2024, 0)

    with pytest.raises(ValueError, match="Quarter must be between 1 and 4, got 5"):
        start_of_quarter(2024, 5)

    with pytest.raises(ValueError, match="Quarter must be between 1 and 4, got -1"):
        start_of_quarter(2024, -1)


def test_end_of_quarter_validation() -> None:
    """Test that end_of_quarter validates quarter input."""
    # Valid quarters should work
    assert end_of_quarter(2024, 1) == dt.datetime(2024, 3, 31, 23, 59, 59, 999999)
    assert end_of_quarter(2024, 4) == dt.datetime(2024, 12, 31, 23, 59, 59, 999999)

    # Invalid quarters should raise ValueError
    with pytest.raises(ValueError, match="Quarter must be between 1 and 4, got 0"):
        end_of_quarter(2024, 0)

    with pytest.raises(ValueError, match="Quarter must be between 1 and 4, got 6"):
        end_of_quarter(2024, 6)


@pytest.mark.parametrize("value", [True, False])
@pytest.mark.parametrize(
    "quarter_fn",
    [start_of_quarter, end_of_quarter, get_quarter_start_end],
)
def test_quarter_functions_reject_boolean_values(quarter_fn: Callable[[int, int], object], value: bool) -> None:
    """Boolean quarter values must be rejected, not coerced to quarter 0 or 1."""
    with pytest.raises(ValueError, match="Quarter must be between 1 and 4, got"):
        quarter_fn(2024, value)


def test_workdays_between_validation() -> None:
    """Test that workdays_between validates date ordering."""
    start = dt.date(2024, 1, 1)
    end = dt.date(2024, 1, 10)

    # Valid order should work
    assert workdays_between(start, end) >= 0

    # Invalid order should raise ValueError
    with pytest.raises(ValueError, match="start_date .* must be <= end_date"):
        workdays_between(end, start)


def test_add_business_days_validation() -> None:
    """Test that add_business_days validates num_days range."""
    start_date = dt.date(2024, 1, 1)

    # Valid ranges should work
    assert add_business_days(start_date, 100) is not None
    assert add_business_days(start_date, -100) is not None

    # Invalid ranges should raise ValueError
    with pytest.raises(ValueError, match="num_days must be between -10000 and 10000, got 10001"):
        add_business_days(start_date, 10001)

    with pytest.raises(ValueError, match="num_days must be between -10000 and 10000, got -10001"):
        add_business_days(start_date, -10001)


def test_add_business_days_rejects_boolean_and_non_integer_num_days() -> None:
    """Module-level add_business_days must reject booleans and non-integers like BusinessCalendar."""
    start_date = dt.date(2024, 1, 1)

    for invalid in (True, False, cast(Any, 1.5), cast(Any, "3"), cast(Any, None)):
        with pytest.raises(TypeError, match="num_days must be an integer between -10000 and 10000"):
            add_business_days(start_date, invalid)


def test_month_function_validation() -> None:
    """Test that month functions validate year and month inputs."""
    # Valid inputs should work
    assert start_of_month(2024, 6) == dt.datetime(2024, 6, 1)
    assert end_of_month(2024, 6) == dt.datetime(2024, 6, 30, 23, 59, 59, 999999)
    assert get_days_in_month(2024, 6) == 30

    # Invalid month should raise ValueError
    with pytest.raises(ValueError, match="Month must be between 1 and 12, got 0"):
        start_of_month(2024, 0)

    with pytest.raises(ValueError, match="Month must be between 1 and 12, got 13"):
        end_of_month(2024, 13)

    with pytest.raises(ValueError, match="Month must be between 1 and 12, got -1"):
        get_days_in_month(2024, -1)

    # Invalid year should raise ValueError
    with pytest.raises(ValueError, match="Year must be a positive integer, got 0"):
        start_of_month(0, 6)

    with pytest.raises(ValueError, match="Year must be a positive integer, got -1"):
        end_of_month(-1, 6)

    # Bool inputs should be rejected explicitly, even though bool is an int subclass
    with pytest.raises(ValueError, match=r"Year must be a positive integer, got True"):
        start_of_month(True, 1)

    with pytest.raises(ValueError, match=r"Month must be between 1 and 12, got True"):
        end_of_month(2024, True)

    with pytest.raises(ValueError, match=r"Year must be a positive integer, got False"):
        get_days_in_month(False, 6)


def test_generate_months_validation() -> None:
    """Test that generate_months validates until_m parameter."""
    # Valid month should work
    list(generate_months(until_year=2023, until_m=6))  # Should not raise

    # Invalid month should raise ValueError
    with pytest.raises(ValueError, match="until_m must be between 1 and 12, got 0"):
        list(generate_months(until_year=2023, until_m=0))

    with pytest.raises(ValueError, match="until_m must be between 1 and 12, got 13"):
        list(generate_months(until_year=2023, until_m=13))


@pytest.mark.parametrize("value", [cast(Any, 2024.5), cast(Any, 2024.0), True, False])
def test_generate_months_rejects_non_integer_years(value: Any) -> None:
    with pytest.raises(TypeError, match="year must be an integer"):
        next(generate_months(until_year=value, until_m=6, start_date=dt.date(2024, 1, 1)))


@pytest.mark.parametrize("value", [cast(Any, 1.5), cast(Any, 1.0), True, False])
def test_generate_months_rejects_non_integer_target_month(value: Any) -> None:
    with pytest.raises(ValueError, match="until_m must be between 1 and 12, got"):
        next(generate_months(until_year=2024, until_m=value, start_date=dt.date(2024, 1, 1)))


def test_utc_functions_error_handling() -> None:
    """Test that UTC functions handle invalid timestamps."""
    # Valid timestamp should work
    valid_ts = 1640995200  # 2022-01-01 00:00:00 UTC
    assert utc_from_timestamp(valid_ts) is not None
    assert utc_truncate_epoch_day(valid_ts) is not None

    # Invalid timestamp should raise ValueError
    # Use a timestamp that's definitely out of range for most systems
    invalid_ts = 2**63  # Very large timestamp that will cause overflow
    with pytest.raises(ValueError, match=f"Invalid timestamp: {invalid_ts}"):
        utc_from_timestamp(invalid_ts)

    with pytest.raises(ValueError, match=f"Invalid timestamp: {invalid_ts}"):
        utc_truncate_epoch_day(invalid_ts)


def test_date_range_validation() -> None:
    """Test that date_range validates inputs and size limits."""
    start = dt.date(2024, 1, 1)
    end = dt.date(2024, 1, 10)

    # Valid range should work
    dates = date_range(start, end)
    assert len(dates) == 10
    assert dates[0] == start
    assert dates[-1] == end

    # Invalid order should raise ValueError
    with pytest.raises(ValueError, match="start_date .* must be <= end_date"):
        date_range(end, start)

    # Large range should raise ValueError
    large_end = start + dt.timedelta(days=4000)
    with pytest.raises(ValueError, match="Date range too large .* Consider using a generator"):
        date_range(start, large_end)


def test_date_range_allows_ten_calendar_years() -> None:
    """The list-range limit is ten calendar years, including leap-day handling."""
    decade = date_range(dt.date(2000, 1, 1), dt.date(2010, 1, 1))
    assert decade[0] == dt.date(2000, 1, 1)
    assert decade[-1] == dt.date(2010, 1, 1)

    with pytest.raises(ValueError, match="Date range too large"):
        date_range(dt.date(2000, 1, 1), dt.date(2010, 1, 2))

    leap_decade = date_range(dt.date(2000, 2, 29), dt.date(2010, 2, 28))
    assert leap_decade[-1] == dt.date(2010, 2, 28)

    with pytest.raises(ValueError, match="Date range too large"):
        date_range(dt.date(2000, 2, 29), dt.date(2010, 3, 1))

    near_max = date_range(dt.date(9990, 1, 1), dt.date.max)
    assert near_max[-1] == dt.date.max


##################
# New Utility Function Tests
##################


def test_is_business_day() -> None:
    """Test the is_business_day function."""
    # Monday is a business day
    monday = dt.date(2024, 7, 22)
    assert is_business_day(monday) is True

    # Friday is a business day
    friday = dt.date(2024, 7, 26)
    assert is_business_day(friday) is True

    # Saturday is not a business day
    saturday = dt.date(2024, 7, 27)
    assert is_business_day(saturday) is False

    # Sunday is not a business day
    sunday = dt.date(2024, 7, 28)
    assert is_business_day(sunday) is False

    # Business day with holiday (list)
    july_4th = dt.date(2024, 7, 4)  # Thursday
    assert is_business_day(july_4th) is True  # Without holidays
    assert is_business_day(july_4th, holidays=[july_4th]) is False  # With holiday as list

    # Business day with holiday (set) - O(1) lookup
    holiday_set = {july_4th, dt.date(2024, 12, 25)}
    assert is_business_day(july_4th, holidays=holiday_set) is False
    assert is_business_day(dt.date(2024, 7, 5), holidays=holiday_set) is True  # Friday, not a holiday

    # Business day with holiday (tuple)
    holiday_tuple = (july_4th, dt.date(2024, 12, 25))
    assert is_business_day(july_4th, holidays=holiday_tuple) is False

    # Business day with holiday (frozenset)
    holiday_frozenset = frozenset({july_4th, dt.date(2024, 12, 25)})
    assert is_business_day(july_4th, holidays=holiday_frozenset) is False

    # Business day with holiday (generator)
    def holiday_gen():
        yield july_4th
        yield dt.date(2024, 12, 25)

    assert is_business_day(july_4th, holidays=holiday_gen()) is False
    assert is_business_day(dt.date(2024, 7, 5), holidays=holiday_gen()) is True


def test_days_until_weekend() -> None:
    """Test the days_until_weekend function."""
    # Monday (0) -> 5 days until Saturday
    monday = dt.date(2024, 7, 22)
    assert days_until_weekend(monday) == 5

    # Friday (4) -> 1 day until Saturday
    friday = dt.date(2024, 7, 26)
    assert days_until_weekend(friday) == 1

    # Saturday (5) -> 0 days (already weekend)
    saturday = dt.date(2024, 7, 27)
    assert days_until_weekend(saturday) == 0

    # Sunday (6) -> 0 days (already weekend)
    sunday = dt.date(2024, 7, 28)
    assert days_until_weekend(sunday) == 0


def test_days_since_weekend() -> None:
    """Test the days_since_weekend function."""
    # Monday (0) -> 1 day since Sunday
    monday = dt.date(2024, 7, 22)
    assert days_since_weekend(monday) == 1

    # Friday (4) -> 5 days since Sunday
    friday = dt.date(2024, 7, 26)
    assert days_since_weekend(friday) == 5

    # Saturday (5) -> 0 days (currently weekend)
    saturday = dt.date(2024, 7, 27)
    assert days_since_weekend(saturday) == 0

    # Sunday (6) -> 0 days (currently weekend)
    sunday = dt.date(2024, 7, 28)
    assert days_since_weekend(sunday) == 0


def test_get_week_number() -> None:
    """Test the get_week_number function."""
    # January 1, 2024 is in week 1
    jan_1 = dt.date(2024, 1, 1)
    assert get_week_number(jan_1) == 1

    # July 22, 2024 is in week 30
    july_22 = dt.date(2024, 7, 22)
    assert get_week_number(july_22) == 30

    # December 31, 2024 is in week 1 of 2025 (ISO week date)
    dec_31 = dt.date(2024, 12, 31)
    assert get_week_number(dec_31) == 1


def test_get_week_number_jan1_in_previous_year_week() -> None:
    """Test ISO week numbers when January 1 belongs to the previous year's week.

    ISO 8601 defines week 1 as the week with the year's first Thursday.
    This means January 1 can belong to week 52 or 53 of the previous year
    if it falls on a Friday, Saturday, or Sunday.
    """
    # Jan 1, 2016 is Friday - belongs to week 53 of 2015
    jan1_2016 = dt.date(2016, 1, 1)
    assert get_week_number(jan1_2016) == 53
    assert jan1_2016.isocalendar() == (2015, 53, 5)  # (year, week, day)

    # Jan 1, 2021 is Friday - belongs to week 53 of 2020
    jan1_2021 = dt.date(2021, 1, 1)
    assert get_week_number(jan1_2021) == 53
    assert jan1_2021.isocalendar() == (2020, 53, 5)

    # Jan 1, 2022 is Saturday - belongs to week 52 of 2021
    jan1_2022 = dt.date(2022, 1, 1)
    assert get_week_number(jan1_2022) == 52
    assert jan1_2022.isocalendar() == (2021, 52, 6)

    # Jan 1, 2023 is Sunday - belongs to week 52 of 2022
    jan1_2023 = dt.date(2023, 1, 1)
    assert get_week_number(jan1_2023) == 52
    assert jan1_2023.isocalendar() == (2022, 52, 7)

    # Jan 1, 2024 is Monday - belongs to week 1 of 2024 (normal case)
    jan1_2024 = dt.date(2024, 1, 1)
    assert get_week_number(jan1_2024) == 1
    assert jan1_2024.isocalendar() == (2024, 1, 1)


def test_get_quarter_start_end() -> None:
    """Test the get_quarter_start_end function."""
    # Q1 2024
    start, end = get_quarter_start_end(2024, 1)
    assert start == dt.date(2024, 1, 1)
    assert end == dt.date(2024, 3, 31)

    # Q4 2024
    start, end = get_quarter_start_end(2024, 4)
    assert start == dt.date(2024, 10, 1)
    assert end == dt.date(2024, 12, 31)

    # Invalid quarter should raise ValueError
    with pytest.raises(ValueError, match="Quarter must be between 1 and 4, got 5"):
        get_quarter_start_end(2024, 5)


def test_age_in_years() -> None:
    """Test the age_in_years function."""
    birth_date = dt.date(1990, 6, 15)

    # Age on exact birthday
    birthday_2024 = dt.date(2024, 6, 15)
    assert age_in_years(birth_date, birthday_2024) == 34

    # Age before birthday
    before_birthday = dt.date(2024, 6, 14)
    assert age_in_years(birth_date, before_birthday) == 33

    # Age after birthday
    after_birthday = dt.date(2024, 6, 16)
    assert age_in_years(birth_date, after_birthday) == 34

    # Future birth date should raise ValueError
    future_birth = dt.date(2025, 1, 1)
    with pytest.raises(ValueError, match="Birth date cannot be in the future"):
        age_in_years(future_birth, dt.date(2024, 1, 1))


@freeze_time("2024-07-22")
def test_age_in_years_without_as_of_date() -> None:
    """Test age_in_years without providing as_of_date (uses today)."""
    # Birth date - will calculate age as of frozen date (2024-07-22)
    birth_date = dt.date(1990, 7, 22)
    assert age_in_years(birth_date) == 34  # Exact birthday

    birth_date_before = dt.date(1990, 7, 23)
    assert age_in_years(birth_date_before) == 33  # Birthday tomorrow

    birth_date_after = dt.date(1990, 7, 21)
    assert age_in_years(birth_date_after) == 34  # Birthday was yesterday


def test_age_in_years_leap_year_birthday() -> None:
    """Test age_in_years for someone born on Feb 29 (leap day).

    This tests the edge case where a birthday only exists in leap years.
    The implementation treats Feb 28 as the effective birthday in non-leap years,
    meaning on Feb 28 of a non-leap year, the person has already had their birthday.
    """
    # Born on Feb 29, 2000 (leap year)
    leap_birthday = dt.date(2000, 2, 29)

    # === In a leap year (2024) ===
    # Day before birthday (Feb 28)
    assert age_in_years(leap_birthday, dt.date(2024, 2, 28)) == 23

    # Exact birthday (Feb 29)
    assert age_in_years(leap_birthday, dt.date(2024, 2, 29)) == 24

    # Day after birthday (Mar 1)
    assert age_in_years(leap_birthday, dt.date(2024, 3, 1)) == 24

    # === In a non-leap year (2023) ===
    # Feb 27 - day before the effective birthday (Feb 28)
    assert age_in_years(leap_birthday, dt.date(2023, 2, 27)) == 22

    # Feb 28 - the effective birthday in non-leap year (birthday has occurred)
    assert age_in_years(leap_birthday, dt.date(2023, 2, 28)) == 23

    # Mar 1 - day after effective birthday
    assert age_in_years(leap_birthday, dt.date(2023, 3, 1)) == 23

    # === Edge case: born on Feb 29, checking on Feb 29 of same year ===
    assert age_in_years(leap_birthday, dt.date(2000, 2, 29)) == 0

    # === Edge case: one year later in non-leap year (2001) ===
    # Feb 27, 2001: birthday (treated as Feb 28) hasn't occurred yet
    assert age_in_years(leap_birthday, dt.date(2001, 2, 27)) == 0

    # Feb 28, 2001: birthday (treated as Feb 28) has occurred
    assert age_in_years(leap_birthday, dt.date(2001, 2, 28)) == 1

    # Mar 1, 2001: after birthday
    assert age_in_years(leap_birthday, dt.date(2001, 3, 1)) == 1

    # === Verify leap vs non-leap year boundary behavior ===
    # Someone born Feb 29, 2000 turning 4 years old
    # In leap year 2004: birthday is Feb 29
    assert age_in_years(leap_birthday, dt.date(2004, 2, 28)) == 3  # Day before
    assert age_in_years(leap_birthday, dt.date(2004, 2, 29)) == 4  # Birthday
    assert age_in_years(leap_birthday, dt.date(2004, 3, 1)) == 4  # Day after


@freeze_time("2024-07-22 10:00:00")
def test_time_until_next_occurrence() -> None:
    """Test the time_until_next_occurrence function."""
    # Target time today at 14:00
    target = dt.datetime(2024, 7, 22, 14, 0, 0)
    delta = time_until_next_occurrence(target)
    assert delta == dt.timedelta(hours=4)

    # Target time that already passed today (should be tomorrow)
    past_target = dt.datetime(2024, 7, 22, 8, 0, 0)
    delta = time_until_next_occurrence(past_target)
    assert delta == dt.timedelta(hours=22)  # Next day at 8:00


def test_next_occurrence_returns_the_next_naive_datetime() -> None:
    """The datetime API should preserve the time-until function's strictly-future policy."""
    from_time = dt.datetime(2024, 7, 22, 10, 0, 0)

    assert next_occurrence(dt.time(14, 0), from_time) == dt.datetime(2024, 7, 22, 14, 0)
    assert next_occurrence(dt.datetime(2024, 1, 1, 10, 0), from_time) == dt.datetime(2024, 7, 23, 10, 0)


def test_next_occurrence_applies_dst_policy() -> None:
    """The datetime API should return the same normalized DST occurrence used for durations."""
    ny_tz = ZoneInfo("America/New_York")
    from_time = dt.datetime(2024, 3, 10, 3, 15, 0, tzinfo=ny_tz)
    gap_target = dt.datetime(2024, 1, 1, 2, 30, 0, tzinfo=ny_tz)

    assert next_occurrence(gap_target, from_time) == dt.datetime(2024, 3, 10, 3, 30, 0, tzinfo=ny_tz)

    fall_back_from = dt.datetime(2024, 11, 3, 0, 30, 0, tzinfo=ny_tz)
    second_occurrence = dt.datetime(2024, 1, 1, 1, 30, 0, tzinfo=ny_tz).replace(fold=1)
    result = next_occurrence(second_occurrence, fall_back_from)

    assert result == dt.datetime(2024, 11, 3, 1, 30, 0, tzinfo=ny_tz).replace(fold=1)
    assert result.fold == 1


def test_time_until_next_occurrence_timezone_branches() -> None:
    """Test time_until_next_occurrence with various timezone combinations."""
    # Test when from_time is None and target_time has tzinfo
    target_with_tz = dt.datetime(2024, 7, 22, 14, 0, 0, tzinfo=dt.UTC)
    # This path uses datetime.now(target_time.tzinfo) internally
    delta = time_until_next_occurrence(target_with_tz)
    assert isinstance(delta, dt.timedelta)

    # Test when from_time is None and target_time has no tzinfo
    target_naive = dt.datetime(2024, 7, 22, 14, 0, 0)
    delta = time_until_next_occurrence(target_naive)
    assert isinstance(delta, dt.timedelta)

    # Test when target_time has no tzinfo but from_time does
    target_naive = dt.datetime(2024, 7, 22, 14, 0, 0)
    from_time_with_tz = dt.datetime(2024, 7, 22, 10, 0, 0, tzinfo=dt.UTC)
    delta = time_until_next_occurrence(target_naive, from_time_with_tz)
    assert delta == dt.timedelta(hours=4)

    # Test when target_time has tzinfo but from_time doesn't
    target_with_tz = dt.datetime(2024, 7, 22, 14, 0, 0, tzinfo=dt.UTC)
    from_time_naive = dt.datetime(2024, 7, 22, 10, 0, 0)
    delta = time_until_next_occurrence(target_with_tz, from_time_naive)
    assert delta == dt.timedelta(hours=4)


def test_time_until_next_occurrence_can_exceed_24_hours_across_dst_fall_back() -> None:
    """A DST fall-back between now and the next occurrence adds an hour."""
    new_york = ZoneInfo("America/New_York")
    target = dt.datetime(2024, 11, 2, 15, 0, tzinfo=new_york)
    from_time = dt.datetime(2024, 11, 2, 15, 0, 0, 1, tzinfo=new_york)

    assert time_until_next_occurrence(target, from_time) == dt.timedelta(hours=25, microseconds=-1)


def test_time_until_next_occurrence_accepts_time_objects() -> None:
    """A time object should be accepted directly when only the time-of-day matters."""
    from_time = dt.datetime(2024, 7, 22, 10, 0, 0)

    delta = time_until_next_occurrence(dt.time(14, 0, 0), from_time)
    assert delta == dt.timedelta(hours=4)

    past_delta = time_until_next_occurrence(dt.time(8, 0, 0), from_time)
    assert past_delta == dt.timedelta(hours=22)


def test_next_occurrence_treats_indeterminate_datetimes_as_naive() -> None:
    """Datetime targets and references without offsets follow naive scheduling behavior."""
    target = dt.datetime(2024, 1, 1, 14, 0, tzinfo=_IndeterminateTimezone())
    from_time = dt.datetime(2024, 7, 22, 10, 0, tzinfo=_IndeterminateTimezone())

    assert next_occurrence(target, from_time) == next_occurrence(
        target.replace(tzinfo=None), from_time.replace(tzinfo=None)
    )


def test_next_occurrence_treats_indeterminate_time_objects_as_naive() -> None:
    """Time targets without an offset follow naive scheduling after date resolution."""
    target = dt.time(14, 0, tzinfo=_IndeterminateTimezone())
    from_time = dt.datetime(2024, 7, 22, 10, 0)

    assert next_occurrence(target, from_time) == next_occurrence(target.replace(tzinfo=None), from_time)


def test_next_occurrence_preserves_zoneinfo_time_support() -> None:
    """A standalone ZoneInfo time remains aware once combined with its reference date."""
    ny_tz = ZoneInfo("America/New_York")
    target = dt.time(14, 0, tzinfo=ny_tz)
    from_time = dt.datetime(2024, 7, 22, 10, 0, tzinfo=ny_tz)

    assert next_occurrence(target, from_time) == dt.datetime(2024, 7, 22, 14, 0, tzinfo=ny_tz)


def test_time_until_next_occurrence_across_timezones() -> None:
    """Cross-timezone comparisons should never produce negative durations."""
    target_auckland = dt.datetime(2023, 6, 1, 9, 30, 0, tzinfo=ZoneInfo("Pacific/Auckland"))
    from_utc = dt.datetime(2024, 1, 1, 21, 0, 0, tzinfo=dt.UTC)

    delta = time_until_next_occurrence(target_auckland, from_utc)
    assert delta == dt.timedelta(hours=23, minutes=30)

    time_delta = time_until_next_occurrence(target_auckland.timetz(), from_utc)
    assert time_delta == dt.timedelta(hours=23, minutes=30)


def test_time_until_next_occurrence_normalizes_dst_gap_forward() -> None:
    """Nonexistent spring-forward target times should roll to the next valid local time."""
    ny_tz = ZoneInfo("America/New_York")
    target = dt.datetime(2024, 1, 1, 2, 30, 0, tzinfo=ny_tz)
    from_time = dt.datetime(2024, 3, 10, 3, 15, 0, tzinfo=ny_tz)

    delta = time_until_next_occurrence(target, from_time)
    assert delta == dt.timedelta(minutes=15)


def test_time_until_next_occurrence_clears_inherited_fold_for_dst_gap() -> None:
    """Spring-forward gap targets should ignore inherited fold=1 state."""
    ny_tz = ZoneInfo("America/New_York")
    from_time = dt.datetime(2024, 3, 10, 0, 0, 0, tzinfo=ny_tz)
    inherited_fold = dt.datetime(2024, 11, 3, 1, 30, 0, tzinfo=ny_tz).replace(fold=1)
    target = inherited_fold.replace(year=2024, month=1, day=1, hour=2, minute=30)

    assert target.fold == 1
    assert time_until_next_occurrence(target, from_time) == dt.timedelta(hours=2, minutes=30)


def test_time_until_next_occurrence_counts_fall_back_extra_hour() -> None:
    """Elapsed time should be computed on the UTC timeline across fall-back transitions."""
    ny_tz = ZoneInfo("America/New_York")
    target = dt.datetime(2024, 1, 1, 2, 30, 0, tzinfo=ny_tz)
    from_time = dt.datetime(2024, 11, 3, 0, 30, 0, tzinfo=ny_tz)

    delta = time_until_next_occurrence(target, from_time)
    assert delta == dt.timedelta(hours=3)


def test_time_until_next_occurrence_honors_fold_for_ambiguous_times() -> None:
    """Ambiguous fall-back times default to the first occurrence unless fold=1 is set."""
    ny_tz = ZoneInfo("America/New_York")
    from_time = dt.datetime(2024, 11, 3, 0, 30, 0, tzinfo=ny_tz)

    first_target = dt.datetime(2024, 1, 1, 1, 30, 0, tzinfo=ny_tz)
    second_target = first_target.replace(fold=1)

    assert time_until_next_occurrence(first_target, from_time) == dt.timedelta(hours=1)
    assert time_until_next_occurrence(second_target, from_time) == dt.timedelta(hours=2)


def test_date_range_generator() -> None:
    """Test the date_range_generator function."""
    start = dt.date(2024, 1, 1)
    end = dt.date(2024, 1, 5)

    # Generate dates and convert to list
    dates = list(date_range_generator(start, end))
    assert len(dates) == 5
    assert dates[0] == start
    assert dates[-1] == end
    assert dates[2] == dt.date(2024, 1, 3)

    # Invalid order should raise ValueError
    with pytest.raises(ValueError, match="start_date .* must be <= end_date"):
        list(date_range_generator(end, start))

    # Test memory efficiency for large ranges (generator shouldn't consume memory upfront)
    large_end = start + dt.timedelta(days=10000)
    gen = date_range_generator(start, large_end)
    # Just getting the generator shouldn't raise or consume memory
    first_date = next(gen)
    assert first_date == start


def test_date_range_generator_stops_at_date_max() -> None:
    """The inclusive endpoint is yielded without stepping past date.max."""
    assert list(date_range_generator(dt.date.max, dt.date.max)) == [dt.date.max]


def test_get_us_federal_holidays_list_wrapper() -> None:
    """Test the list wrapper for US federal holidays."""
    # Test with list (should work via wrapper)
    holidays_list = get_us_federal_holidays_list(2024, ["NEW_YEARS_DAY", "CHRISTMAS"])
    assert len(holidays_list) == 2
    assert dt.date(2024, 1, 1) in holidays_list
    assert dt.date(2024, 12, 25) in holidays_list

    # Test without arguments (should get all holidays)
    all_holidays = get_us_federal_holidays_list(2024)
    assert len(all_holidays) == 11

    # Should produce same results as tuple version
    holidays_tuple = get_us_federal_holidays(2024, ("NEW_YEARS_DAY", "CHRISTMAS"))
    assert holidays_list == holidays_tuple

    # Observed mode should also match tuple version.
    observed_list = get_us_federal_holidays_list(2021, ["JUNETEENTH", "INDEPENDENCE_DAY"], observed=True)
    observed_tuple = get_us_federal_holidays(2021, ("JUNETEENTH", "INDEPENDENCE_DAY"), observed=True)
    assert observed_list == observed_tuple


######################
# BusinessCalendar
######################
def test_business_calendar_defaults() -> None:
    """The default calendar is a Monday-Friday workweek with no holidays."""
    calendar = BusinessCalendar()
    assert calendar.weekdays == frozenset(range(5))
    assert calendar.holidays == frozenset()


def test_business_calendar_normalizes_weekdays_and_holidays() -> None:
    """Lists and generators are consumed; duplicates collapse."""
    calendar = BusinessCalendar(
        weekdays=iter([1, 3, 1, 5]), holidays=[dt.date(2024, 1, 1), dt.date(2024, 5, 27), dt.date(2024, 1, 1)]
    )
    assert calendar.weekdays == frozenset({1, 3, 5})
    assert calendar.holidays == frozenset({dt.date(2024, 1, 1), dt.date(2024, 5, 27)})


def test_business_calendar_holidays_use_local_dates() -> None:
    """Aware datetimes become plain local dates, never UTC-converted."""
    evening_before_new_year = dt.datetime(2024, 1, 1, 23, 30, tzinfo=dt.timezone(dt.timedelta(hours=-5)))
    # 2024-01-01 23:30 -05 is 2024-01-02 04:30 UTC; the local date must win.
    calendar = BusinessCalendar(holidays=[evening_before_new_year])
    assert calendar.holidays == frozenset({dt.date(2024, 1, 1)})


def test_business_calendar_rejects_empty_workweek() -> None:
    """A calendar with no working days is rejected."""
    with pytest.raises(ValueError, match="weekdays must contain at least one weekday"):
        BusinessCalendar(weekdays=[])


@pytest.mark.parametrize("bad_weekdays", [[True], [False, 1], [1, "2"], [1, 2.5]])
def test_business_calendar_rejects_non_integer_weekdays(bad_weekdays: Any) -> None:
    """Booleans and non-integers are rejected with a TypeError."""
    with pytest.raises(TypeError, match=r"weekdays must contain only integers from 0 \(Monday\) through 6 \(Sunday\)"):
        BusinessCalendar(weekdays=bad_weekdays)


@pytest.mark.parametrize("bad_weekdays", [[1, 7], [-1, 2], [8], [-1]])
def test_business_calendar_rejects_out_of_range_weekdays(bad_weekdays: list[int]) -> None:
    """Integers outside 0-6 are rejected with a ValueError."""
    with pytest.raises(ValueError, match=r"weekdays must contain only integers from 0 \(Monday\) through 6 \(Sunday\)"):
        BusinessCalendar(weekdays=bad_weekdays)


@pytest.mark.parametrize("bad_holidays", [cast(Any, ["2024-01-01"]), cast(Any, [2024]), cast(Any, [None])])
def test_business_calendar_rejects_non_date_holidays(bad_holidays: Any) -> None:
    """Holiday values that are neither dates nor datetimes are rejected."""
    with pytest.raises(TypeError, match="holidays must contain only date or datetime values"):
        BusinessCalendar(holidays=bad_holidays)


def test_business_calendar_holidays_none_means_empty() -> None:
    """holidays=None is the same as passing nothing."""
    calendar = BusinessCalendar(holidays=None)
    assert calendar.holidays == frozenset()


def test_business_calendar_value_equality_and_immutability() -> None:
    """Equivalent inputs compare and hash equal; the value object is frozen."""
    a = BusinessCalendar(weekdays=(4, 3, 2, 1, 0), holidays=[dt.date(2024, 12, 25), dt.date(2024, 1, 1)])
    b = BusinessCalendar(weekdays=[0, 1, 2, 3, 4], holidays=[dt.date(2024, 1, 1), dt.date(2024, 12, 25)])
    assert a == b
    assert hash(a) == hash(b)
    with pytest.raises(FrozenInstanceError):
        a.__setattr__("weekdays", frozenset())
    with pytest.raises(FrozenInstanceError):
        a.__setattr__("holidays", frozenset())


def test_business_calendar_does_not_retain_caller_owned_inputs() -> None:
    """Mutating the original inputs after construction cannot change the calendar."""
    weekdays_in = [0, 1, 2]
    holidays_in = [dt.date(2024, 1, 1)]
    calendar = BusinessCalendar(weekdays=weekdays_in, holidays=holidays_in)
    weekdays_in.append(3)
    holidays_in.append(dt.date(2024, 12, 25))
    assert calendar.weekdays == frozenset({0, 1, 2})
    assert calendar.holidays == frozenset({dt.date(2024, 1, 1)})


@pytest.mark.parametrize(
    ("weekdays", "business_days", "non_business_days"),
    [
        ((0, 1, 2, 3, 4), [dt.date(2024, 7, 1), dt.date(2024, 7, 5)], [dt.date(2024, 7, 6), dt.date(2024, 7, 7)]),
        ((6, 0, 1, 2, 3), [dt.date(2024, 7, 1), dt.date(2024, 7, 7)], [dt.date(2024, 7, 5), dt.date(2024, 7, 6)]),
        ((5, 6), [dt.date(2024, 7, 6), dt.date(2024, 7, 7)], [dt.date(2024, 7, 1), dt.date(2024, 7, 5)]),
        ((0, 1, 2, 3, 4, 5, 6), [dt.date(2024, 7, 6), dt.date(2024, 7, 7)], []),
    ],
)
def test_business_calendar_is_business_day_workweeks(
    weekdays: tuple[int, ...], business_days: list[dt.date], non_business_days: list[dt.date]
) -> None:
    """is_business_day follows the configured workweek."""
    calendar = BusinessCalendar(weekdays=weekdays)
    for day in business_days:
        assert calendar.is_business_day(day)
    for day in non_business_days:
        assert not calendar.is_business_day(day)


def test_business_calendar_is_business_day_holidays() -> None:
    """A configured holiday is non-business even inside the workweek."""
    calendar = BusinessCalendar(holidays=[dt.date(2024, 7, 4)])
    assert not calendar.is_business_day(dt.date(2024, 7, 4))
    assert calendar.is_business_day(dt.date(2024, 7, 5))


def test_business_calendar_workdays_between_inclusive() -> None:
    """Counting is inclusive: same business day is 1, same weekend/holiday is 0."""
    calendar = BusinessCalendar()
    assert calendar.workdays_between(dt.date(2024, 7, 1), dt.date(2024, 7, 1)) == 1
    assert calendar.workdays_between(dt.date(2024, 7, 6), dt.date(2024, 7, 6)) == 0  # Saturday
    with_holiday = BusinessCalendar(holidays=[dt.date(2024, 7, 4)])
    assert with_holiday.workdays_between(dt.date(2024, 7, 4), dt.date(2024, 7, 4)) == 0
    assert calendar.workdays_between(dt.date(2024, 7, 1), dt.date(2024, 7, 7)) == 5
    assert with_holiday.workdays_between(dt.date(2024, 7, 1), dt.date(2024, 7, 7)) == 4


def test_business_calendar_workdays_between_reversed_range() -> None:
    """Reversed ranges raise the same ValueError as the module function."""
    calendar = BusinessCalendar()
    with pytest.raises(ValueError, match=r"start_date \(2024-07-07\) must be <= end_date \(2024-07-01\)"):
        calendar.workdays_between(dt.date(2024, 7, 7), dt.date(2024, 7, 1))


def test_business_calendar_workdays_between_arbitrary_workweek() -> None:
    """A Tuesday/Thursday-only calendar counts only those days and subtracts holidays."""
    calendar = BusinessCalendar(weekdays={1, 3}, holidays=[dt.date(2024, 3, 28)])
    # Tuesday March 26 and Tuesday April 2; Thursday March 28 is excluded as a holiday.
    assert calendar.workdays_between(dt.date(2024, 3, 25), dt.date(2024, 4, 2)) == 2
    assert calendar.workdays_between(dt.date(2024, 3, 25), dt.date(2024, 3, 31)) == 1  # only March 26


def test_business_calendar_seven_day_workweek_skips_holidays_only() -> None:
    """A seven-day calendar counts every non-holiday day."""
    calendar = BusinessCalendar(weekdays={0, 1, 2, 3, 4, 5, 6}, holidays=[dt.date(2024, 7, 4)])
    assert calendar.workdays_between(dt.date(2024, 7, 1), dt.date(2024, 7, 7)) == 6
    assert calendar.add_business_days(dt.date(2024, 7, 3), 1) == dt.date(2024, 7, 5)


def test_business_calendar_add_business_days_movement() -> None:
    """Positive and negative movement works from business and non-business starts."""
    calendar = BusinessCalendar()
    assert calendar.add_business_days(dt.date(2024, 7, 1), 3) == dt.date(2024, 7, 4)
    assert calendar.add_business_days(dt.date(2024, 7, 1), -3) == dt.date(2024, 6, 26)
    # Starting on a weekend still moves the requested number of business days.
    assert calendar.add_business_days(dt.date(2024, 7, 6), 1) == dt.date(2024, 7, 8)
    # The starting date is not counted, even when it is business.
    assert calendar.add_business_days(dt.date(2024, 7, 1), 1) == dt.date(2024, 7, 2)


def test_business_calendar_add_business_days_zero_unchanged() -> None:
    """Zero returns the normalized input even on a weekend or holiday."""
    calendar = BusinessCalendar(holidays=[dt.date(2024, 7, 4)])
    assert calendar.add_business_days(dt.date(2024, 7, 6), 0) == dt.date(2024, 7, 6)  # Saturday
    assert calendar.add_business_days(dt.date(2024, 7, 4), 0) == dt.date(2024, 7, 4)  # holiday
    assert calendar.add_business_days(dt.date(2024, 7, 3), 0) == dt.date(2024, 7, 3)


def test_business_calendar_add_business_days_arbitrary_workweek() -> None:
    """A Tuesday/Thursday-only calendar honors its workweek and holidays."""
    calendar = BusinessCalendar(weekdays={1, 3}, holidays=[dt.date(2024, 3, 28)])
    assert calendar.add_business_days(dt.date(2024, 3, 27), 1) == dt.date(2024, 4, 2)
    assert calendar.add_business_days(dt.date(2024, 3, 30), 0) == dt.date(2024, 3, 30)
    assert calendar.add_business_days(dt.date(2024, 4, 2), -1) == dt.date(2024, 3, 26)


def test_business_calendar_add_business_days_skips_holidays() -> None:
    """Holidays are skipped in addition."""
    calendar = BusinessCalendar(holidays=[dt.date(2024, 7, 4)])
    assert calendar.add_business_days(dt.date(2024, 7, 3), 1) == dt.date(2024, 7, 5)
    assert calendar.add_business_days(dt.date(2024, 7, 5), -1) == dt.date(2024, 7, 3)


def test_business_calendar_add_business_days_validation() -> None:
    """Non-integers and out-of-range counts are rejected."""
    calendar = BusinessCalendar()
    with pytest.raises(TypeError, match="num_days must be an integer between -10000 and 10000"):
        calendar.add_business_days(dt.date(2024, 7, 1), cast(Any, "3"))
    with pytest.raises(TypeError, match="num_days must be an integer between -10000 and 10000"):
        calendar.add_business_days(dt.date(2024, 7, 1), cast(Any, 1.5))
    with pytest.raises(TypeError, match="num_days must be an integer between -10000 and 10000"):
        calendar.add_business_days(dt.date(2024, 7, 1), cast(Any, None))
    with pytest.raises(TypeError, match="num_days must be an integer between -10000 and 10000"):
        calendar.add_business_days(dt.date(2024, 7, 1), True)
    with pytest.raises(TypeError, match="num_days must be an integer between -10000 and 10000"):
        calendar.add_business_days(dt.date(2024, 7, 1), False)
    with pytest.raises(ValueError, match="num_days must be between -10000 and 10000, got 10001"):
        calendar.add_business_days(dt.date(2024, 7, 1), 10001)
    with pytest.raises(ValueError, match="num_days must be between -10000 and 10000, got -10001"):
        calendar.add_business_days(dt.date(2024, 7, 1), -10001)


def test_business_calendar_next_previous_business_day_strict() -> None:
    """next/previous always move strictly away from the input."""
    calendar = BusinessCalendar(weekdays={1, 3}, holidays=[dt.date(2024, 3, 28)])
    # From a business day and from a non-business day.
    assert calendar.next_business_day(dt.date(2024, 3, 26)) == dt.date(2024, 4, 2)
    assert calendar.next_business_day(dt.date(2024, 3, 29)) == dt.date(2024, 4, 2)
    assert calendar.previous_business_day(dt.date(2024, 3, 28)) == dt.date(2024, 3, 26)
    assert calendar.previous_business_day(dt.date(2024, 3, 29)) == dt.date(2024, 3, 26)


def test_business_calendar_methods_normalize_datetimes_to_local_dates() -> None:
    """All five methods use the displayed local date, never the UTC date."""
    calendar = BusinessCalendar()
    local_monday_night = dt.datetime(2024, 7, 1, 23, 30, tzinfo=dt.timezone(dt.timedelta(hours=-5)))
    # 2024-07-01 23:30 -05 is 2024-07-02 04:30 UTC; the local Monday must win.
    assert calendar.is_business_day(local_monday_night)
    assert calendar.workdays_between(local_monday_night, dt.date(2024, 7, 1)) == 1
    assert calendar.add_business_days(local_monday_night, 1) == dt.date(2024, 7, 2)
    assert calendar.next_business_day(local_monday_night) == dt.date(2024, 7, 2)
    assert calendar.previous_business_day(local_monday_night) == dt.date(2024, 6, 28)


def test_business_calendar_readme_example() -> None:
    """The README Sun-Thursday example: Mon-Thu and Sun are workdays, July 4 is a holiday."""
    calendar = BusinessCalendar(weekdays={6, 0, 1, 2, 3}, holidays=get_us_federal_holidays(2024))
    # Mon Jul 1, Tue Jul 2, Wed Jul 3, Thu Jul 4, Sun Jul 7 are the workdays in range; Jul 4 is a holiday.
    assert calendar.workdays_between(dt.date(2024, 7, 1), dt.date(2024, 7, 7)) == 4
    assert not calendar.is_business_day(dt.date(2024, 7, 4))
    assert calendar.add_business_days(dt.date(2024, 7, 3), 1) == dt.date(2024, 7, 7)


def test_business_calendar_default_parity_with_module_functions() -> None:
    """The default calendar agrees with the unchanged module-level functions."""
    calendar = BusinessCalendar()
    calendar_with_holidays = BusinessCalendar(holidays=get_us_federal_holidays(2024))
    start, end = dt.date(2024, 7, 1), dt.date(2024, 7, 14)
    for day in (dt.date(2024, 7, 1), dt.date(2024, 7, 4), dt.date(2024, 7, 6), dt.date(2024, 7, 8)):
        assert calendar.is_business_day(day) == is_business_day(day)
    assert calendar_with_holidays.is_business_day(dt.date(2024, 7, 4)) == is_business_day(
        dt.date(2024, 7, 4), holidays=get_us_federal_holidays(2024)
    )
    assert calendar.workdays_between(start, end) == workdays_between(start, end)
    assert calendar_with_holidays.workdays_between(start, end) == workdays_between(
        start, end, holidays=get_us_federal_holidays(2024)
    )
    for num_days in (-3, 0, 3):
        assert calendar.add_business_days(start, num_days) == add_business_days(start, num_days)
    assert calendar.next_business_day(start) == next_business_day(start)
    assert calendar.previous_business_day(start) == previous_business_day(start)
