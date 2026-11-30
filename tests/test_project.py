"""Simple tests for the analysis and processing functions."""

import numpy as np
import pandas as pd
import pytest

from weather_report.analysis import (
    add_anomaly,
    city_summary,
    trend_per_decade,
    trend_test,
)
from weather_report.process import (
    hot_day_thresholds,
    load_data,
    yearly_summary,
)


def test_trend_of_straight_line():
    """An increase of 0.1 each year should be 1.0 per decade."""
    years = np.arange(2000, 2010)
    values = 0.1 * years
    assert trend_per_decade(years, values) == pytest.approx(1.0)


def test_trend_test_on_straight_line():
    """A perfect rising line should have a strong trend signal."""
    years = np.arange(2000, 2010)
    values = 0.1 * years
    warming, p_value = trend_test(years, values)
    assert warming == pytest.approx(1.0)
    assert p_value < 0.05


def test_anomaly_is_zero_on_average_in_baseline():
    """Each anomaly is measured from the average of the chosen baseline years."""
    yearly = pd.DataFrame(
        {
            "city": ["Milan"] * 4,
            "year": [2000, 2001, 2002, 2003],
            "temp_mean": [10.0, 12.0, 14.0, 16.0],
        }
    )
    result = add_anomaly(yearly, start=2000, end=2001)
    assert result["anomaly"].tolist() == [-1.0, 1.0, 3.0, 5.0]


def test_hot_days_counts_years_with_zero():
    """Keep a year in the results even when it has no hot days."""
    daily = pd.DataFrame(
        {
            "city": ["Milan"] * 4,
            "date": pd.to_datetime(
                ["2000-07-01", "2000-07-02", "2001-07-01", "2001-07-02"]
            ),
            "temp_mean": [25.0, 26.0, 20.0, 21.0],
            "temp_max": [31.0, 29.0, 25.0, 26.0],
            "rain": [0.0, 2.0, 1.0, 1.0],
        }
    )
    result = yearly_summary(daily)
    assert result["hot_days"].tolist() == [1, 0]
    assert result["rain"].tolist() == [2.0, 2.0]


def test_heavy_rain_days_counts_years_with_zero():
    """Rain equal to the cutoff counts, and zero-count years stay in the table."""
    daily = pd.DataFrame(
        {
            "city": ["Milan"] * 4,
            "date": pd.to_datetime(
                ["2000-10-01", "2000-10-02", "2001-10-01", "2001-10-02"]
            ),
            "temp_mean": [15.0, 15.0, 15.0, 15.0],
            "temp_max": [20.0, 20.0, 20.0, 20.0],
            "rain": [25.0, 20.0, 19.9, 0.0],
        }
    )
    result = yearly_summary(daily)
    assert result["heavy_rain_days"].tolist() == [2, 0]


def test_threshold_uses_only_baseline_years():
    """Very hot days outside 1961-1990 must not change the city's limit."""
    daily = pd.DataFrame(
        {
            "city": ["Milan"] * 4,
            "date": pd.to_datetime(
                ["1961-07-01", "1961-07-02", "2020-07-01", "2020-07-02"]
            ),
            "temp_max": [20.0, 20.0, 45.0, 45.0],
        }
    )
    thresholds = hot_day_thresholds(daily)
    assert thresholds["Milan"] == pytest.approx(20.0)


def test_relative_hot_days_keeps_years_with_zero():
    """A year with no day above the city's limit stays in the table."""
    daily = pd.DataFrame(
        {
            "city": ["Milan"] * 4,
            "date": pd.to_datetime(
                ["1961-07-01", "1961-07-02", "2000-07-01", "2000-07-02"]
            ),
            "temp_mean": [20.0, 20.0, 20.0, 20.0],
            "temp_max": [25.0, 35.0, 20.0, 21.0],
            "rain": [0.0, 0.0, 0.0, 0.0],
        }
    )
    result = yearly_summary(daily)
    assert result["year"].tolist() == [1961, 2000]
    assert result["hot_days_relative"].tolist() == [1, 0]


def test_about_five_percent_of_baseline_days_are_hot():
    """Each city gets its own limit, so both have about 5 % hot days."""
    rng = np.random.default_rng(0)
    dates = pd.date_range("1961-01-01", "1990-12-31")
    cities = []
    for city, average in [("Riga", 10.0), ("Delhi", 32.0)]:
        cities.append(
            pd.DataFrame(
                {
                    "city": city,
                    "date": dates,
                    "temp_mean": average,
                    "temp_max": rng.normal(average, 5.0, len(dates)),
                    "rain": 0.0,
                }
            )
        )
    daily = pd.concat(cities, ignore_index=True)
    result = yearly_summary(daily)
    hot_share = result.groupby("city")["hot_days_relative"].sum() / len(dates)
    assert hot_share["Riga"] == pytest.approx(0.05, abs=0.002)
    assert hot_share["Delhi"] == pytest.approx(0.05, abs=0.002)


def test_city_summary_gives_p_values_for_day_counts():
    """A clear rise in a day count is significant, ups and downs are not."""
    years = list(range(2000, 2020))
    yearly = pd.DataFrame(
        {
            "city": "Milan",
            "year": years,
            "temp_mean": 12.0,
            "rain": 800.0,
            # Only goes up and down, with no real trend.
            "heavy_rain_days": [10, 11] * 10,
            # 2 more hot days every year, so 20 more every 10 years.
            "hot_days": [2 * i for i in range(20)],
            # Only goes up and down, with no real trend.
            "hot_days_relative": [5, 6] * 10,
        }
    )
    row = city_summary(yearly, period=10).iloc[0]
    assert row["hot_days_change_per_decade"] == pytest.approx(20.0)
    assert row["hot_days_p_value"] < 0.05
    assert row["hot_days_relative_p_value"] > 0.05
    assert row["heavy_rain_days_p_value"] > 0.05


def test_load_data_without_files_gives_error(tmp_path):
    """Tell the user when there are no CSV files to load."""
    with pytest.raises(FileNotFoundError):
        load_data(tmp_path)
