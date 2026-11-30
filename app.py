"""Streamlit app: Is Milan getting hotter?"""

import matplotlib.pyplot as plt
import streamlit as st

from weather_report.analysis import (
    BASELINE_END,
    BASELINE_START,
    add_anomaly,
    city_summary,
    seasonal_trends,
)
from weather_report.fetch import fetch_all
from weather_report.plots import (
    plot_anomaly,
    plot_monthly_heatmap,
    plot_temperature,
    plot_yearly_count,
)
from weather_report.process import (
    HEAVY_RAIN_THRESHOLD,
    HOT_DAY_PERCENTILE,
    HOT_DAY_THRESHOLD,
    load_data,
    monthly_summary,
    yearly_summary,
)


@st.cache_data
def get_data():
    """Load the weather tables, downloading the files if they are missing.

    The yearly table gets a temperature anomaly column. The monthly table
    is used for the seasonal summary and the month-by-month chart.
    """
    try:
        daily = load_data()
    except FileNotFoundError:
        fetch_all()
        daily = load_data()
    return add_anomaly(yearly_summary(daily)), monthly_summary(daily)


def show(fig):
    """Show a chart in Streamlit, then close it to free memory."""
    st.pyplot(fig)
    plt.close(fig)


# Set up the page before adding its title, text, and charts.
st.set_page_config(page_title="Weather Report", layout="wide")
st.title("Is Milan getting hotter?")
st.write(
    "Climate trends from 1950 to 2025, using daily data from the "
    "Open-Meteo Historical Weather API."
)

# Streamlit keeps this result in its cache so the files are not reprocessed
# every time someone changes a setting.
with st.spinner("Loading weather data..."):
    yearly, monthly = get_data()

all_cities = sorted(yearly["city"].unique())
first_year = int(yearly["year"].min())
last_year = int(yearly["year"].max())

# These controls change what the charts and summaries show.
st.sidebar.header("Settings")
cities = st.sidebar.multiselect(
    "Cities to compare", all_cities, default=all_cities
)
focus_city = st.sidebar.selectbox(
    "City for detailed view", all_cities, index=all_cities.index("Milan")
)
start, end = st.sidebar.slider(
    "Years", first_year, last_year, (first_year, last_year)
)
window = st.sidebar.slider("Moving average (years)", 2, 20, 10)

# Stop early if a selection cannot produce useful comparison results.
if not cities:
    st.warning("Select at least one city in the sidebar.")
    st.stop()

if end - start < 20:
    st.warning("Please choose a period of at least 20 years.")
    st.stop()

# Use the selected years in both tables so every chart covers the same period.
yearly = yearly[yearly["year"].between(start, end)]
monthly = monthly[monthly["year"].between(start, end)]
# Compare up to 30 years at either end of the selected period.
period = min(30, (end - start + 1) // 2)

# The headline numbers are for the detailed-view city.
summary = city_summary(yearly, period=period)
row = summary[summary["city"] == focus_city].iloc[0]

st.header(f"{focus_city} at a glance")
col1, col2, col3 = st.columns(3)
col1.metric("Warming trend", f"{row['warming_per_decade']} °C / decade")
col2.metric(
    f"Last {period} years average",
    f"{row['recent_avg_temp']} °C",
    f"{row['difference']:+} °C vs first {period} years",
    delta_color="inverse",
)
col3.metric(
    "Hot days trend", f"{row['hot_days_change_per_decade']:+} days / decade"
)

# These charts and the downloadable table follow the city selection.
st.header("Comparing cities")
show(plot_temperature(yearly, cities))
show(plot_yearly_count(yearly, cities, "hot_days"))
st.caption(
    f"Fixed limit: a hot day has a maximum temperature of "
    f"{HOT_DAY_THRESHOLD} °C or more, the same in every city."
)
# The same idea, but each city is measured against its own normal summer.
show(plot_yearly_count(yearly, cities, "hot_days_relative"))
st.caption(
    f"Relative limit: a hot day is hotter than the city's own "
    f"{HOT_DAY_PERCENTILE}th percentile of {BASELINE_START} to "
    f"{BASELINE_END}, so cities with different climates are compared "
    "fairly."
)
st.metric(
    f"{focus_city}: relative hot days trend",
    f"{row['hot_days_relative_change_per_decade']:+} days / decade",
)
show(plot_yearly_count(yearly, cities, "heavy_rain_days"))

st.subheader("Summary table")
table = summary[summary["city"].isin(cities)]
st.dataframe(table, hide_index=True)
st.download_button(
    "Download table as CSV",
    table.to_csv(index=False),
    file_name="climate_summary.csv",
    mime="text/csv",
)
st.subheader("Warming by season (°C per decade)")
st.dataframe(seasonal_trends(monthly[monthly["city"].isin(cities)]))
# The final charts focus on one city. The moving average smooths short
# year-to-year changes in its temperature anomaly.
st.header(f"{focus_city} in detail")
show(plot_anomaly(yearly, focus_city, window))
show(plot_monthly_heatmap(monthly, focus_city))

st.caption(
    f"Hot day = maximum temperature of {HOT_DAY_THRESHOLD} °C "
    f"or more. Relative hot day = hotter than the city's own "
    f"{HOT_DAY_PERCENTILE}th percentile of {BASELINE_START} to "
    f"{BASELINE_END}. Heavy rain day = {HEAVY_RAIN_THRESHOLD} mm of rain "
    f"or more. Anomaly baseline: {BASELINE_START} to {BASELINE_END}."
)
