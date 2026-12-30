import sys
import time
import io
import zipfile
import pandas as pd
from pathlib import Path

import streamlit as st
import plotly.express as px
import plotly.graph_objects as go


# ==========================================
# PROJECT ROOT CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parents[1]

if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

# AI Chatbot
from app.chatbot import render_chatbot
from app.settings import render_settings
from config.settings_manager import load_settings


# Existing imports
from app.translator import (
    load_translations,
    SUPPORTED_LANGUAGES
)

from database.db_manager import (
    upgrade_database,
    get_machine_history,
    save_machine_reading
)


from src.monitoring.monitor import monitor_machine
from src.monitoring.live_monitor import VALID_MODES
from src.monitoring.alert_manager import get_alert_history, get_alert_summary
# Historical Analytics
from src.analytics.historical_analysis import (
    load_historical_data,
    get_historical_summary,
    get_sensor_statistics,
    get_daily_alerts,
    get_sensor_correlation
)

from src.explainability.shap_explainer import (
    explain_prediction,
    get_global_feature_importance
)

# ==========================================
# PAGE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="PredictX | Industrial Intelligence",
    page_icon="⚙️",
    layout="wide",
    initial_sidebar_state="expanded"
)


# ==========================================
# LANGUAGE CONFIGURATION
# ==========================================

saved_preferences = load_settings()

# Apply saved preferences on startup or after an explicit save/reset.
# Ordinary Control Center and sidebar changes remain session overrides.
apply_preferences = st.session_state.pop("px_apply_preferences", False)
if apply_preferences or st.session_state.get("px_loaded_preferences") != saved_preferences:
    st.session_state.language = saved_preferences["language"]
    st.session_state.monitoring_mode = saved_preferences["simulation_mode"]
    st.session_state.monitoring_interval = saved_preferences["monitoring_interval"]
    for widget_key in ("language_selector", "control_mode_widget", "control_interval_widget"):
        st.session_state.pop(widget_key, None)
    st.session_state.px_loaded_preferences = saved_preferences.copy()

DASHBOARD_REFRESH = "60s" if saved_preferences["auto_refresh"] else None


with st.sidebar:

    st.title("⚙️ PredictX")

    language_names = list(SUPPORTED_LANGUAGES.keys())
    language_codes = list(SUPPORTED_LANGUAGES.values())

    selected_language = st.selectbox(
        "🌐 Language / भाषा / 言語",
        language_names,
        index=language_codes.index(
            st.session_state.language
        ),
        key="language_selector"
    )

    st.session_state.language = SUPPORTED_LANGUAGES[
        selected_language
    ]


language = st.session_state.language

translations = load_translations(language)
english = load_translations("en")


def t(key):
    return translations.get(
        key, english.get(key, key)
    )


# ==========================================
# NAVIGATION
# ==========================================

PAGES = [
    "overview",
    "live_monitoring",
    "control_center",
    "alert_center",
    "historical_analytics",
    "ai_explainability",
    "ai_assistant",
    "settings"
]


with st.sidebar:

    st.caption(t("app_subtitle"))

    st.divider()

    page = st.radio(
        t("navigation"),
        PAGES,
        format_func=t,
        key="navigation_page"
    )

    st.divider()

    st.caption("PredictX v1.0")


# ==========================================
# DATABASE INITIALIZATION
# ==========================================

@st.cache_resource
def setup_database():

    upgrade_database()

    return True


setup_database()


# ==========================================
# MONITORING SESSION STATE
# ==========================================

monitoring_defaults = {
    "monitoring_active": False,
    "monitoring_mode": saved_preferences["simulation_mode"],
    "monitoring_interval": saved_preferences["monitoring_interval"],
    "last_monitoring_time": None,
    "generated_readings": 0,
    "latest_monitoring_result": None,
    "monitoring_error": None,
}

for key, value in monitoring_defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value

# ==========================================
# DASHBOARD MONITORING ENGINE
# ==========================================


def generate_and_save_reading():

    result = monitor_machine(mode=st.session_state.monitoring_mode)

    save_machine_reading(result)

    st.session_state.latest_monitoring_result = result

    st.session_state.generated_readings += 1

    st.session_state.last_monitoring_time = time.monotonic()

    return result


@st.fragment(run_every="1s")
def monitoring_engine():

    if not st.session_state.monitoring_active:
        return

    current_time = time.monotonic()

    last_time = st.session_state.last_monitoring_time

    interval = st.session_state.monitoring_interval

    if last_time is None or current_time - last_time >= interval:
        try:
            generate_and_save_reading()

            st.session_state.monitoring_error = None

        except Exception as error:
            st.session_state.monitoring_active = False

            st.session_state.monitoring_error = str(error)


monitoring_engine()

# ==========================================
# MAIN DASHBOARD HEADER
# ==========================================

if page != "settings":
    st.title(t(page))
    st.caption(t("description"))
    st.divider()


# ==========================================
# OVERVIEW PAGE
# ==========================================

@st.fragment(run_every=DASHBOARD_REFRESH)
def render_overview():

    history = get_machine_history()

    st.subheader(t("welcome"))

    # Check if database contains readings
    if history.empty:

        st.info(t("no_readings"))

        return

    # Get latest machine reading
    history = history.sort_values("id")
    latest = history.iloc[-1]

    # Initialize prediction variables FIRST
    failure = int(latest["failure_prediction"])
    anomaly = int(latest["anomaly_detected"])

    risk = float(latest["failure_probability"]) * 100

    # Machine status
    if failure == 1:

        status = "🔴 " + t("failure_detected")

    elif anomaly == 1:

        status = "🟠 " + t("anomaly_detected")

    else:

        status = "🟢 " + t("no_alerts")


    # Machine information
    st.caption(
        f"{latest['machine_id']} | "
        f"{latest['timestamp']}"
    )


    # ======================================
    # PRIMARY METRIC CARDS
    # ======================================

    col1, col2, col3 = st.columns(3)

    with col1:

        with st.container(border=True):

            st.metric(
                t("machine_status"),
                status
            )

    with col2:

        with st.container(border=True):

            st.metric(
                t("failure_score"),
                f"{risk:.2f}%"
            )

    with col3:

        with st.container(border=True):

            st.metric(
                t("anomaly_status"),
                t("anomaly_detected")
                if anomaly == 1
                else t("no_alerts")
            )


    # ======================================
    # TEMPERATURE AND SPEED METRICS
    # ======================================

    col4, col5, col6 = st.columns(3)

    with col4:

        with st.container(border=True):

            st.metric(
                t("air_temperature"),
                f"{latest['air_temperature']:.1f} K"
            )

    with col5:

        with st.container(border=True):

            st.metric(
                t("process_temperature"),
                f"{latest['process_temperature']:.1f} K"
            )

    with col6:

        with st.container(border=True):

            st.metric(
                t("rotational_speed"),
                f"{latest['rotational_speed']:,.0f} RPM"
            )


    # ======================================
    # MECHANICAL METRICS
    # ======================================

    col7, col8 = st.columns(2)

    with col7:

        with st.container(border=True):

            st.metric(
                t("torque"),
                f"{latest['torque']:.1f} Nm"
            )

    with col8:

        with st.container(border=True):

            st.metric(
                t("tool_wear"),
                f"{latest['tool_wear']:.0f} min"
            )


    st.divider()


    # ======================================
    # FAILURE RISK GAUGE
    # ======================================

    gauge = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=risk,

            number={
                "suffix": "%",
                "valueformat": ".2f"
            },

            title={
                "text": t("failure_score")
            },

            gauge={

                "axis": {
                    "range": [0, 100]
                },

                "bar": {
                    "color": "#EF4444"
                    if failure == 1
                    else "#38BDF8"
                },

                "bgcolor": "#141F30",

                "borderwidth": 0,

                "steps": [
                    {
                        "range": [0, 70],
                        "color": "#164E3B"
                    },
                    {
                        "range": [70, 100],
                        "color": "#7F1D1D"
                    }
                ],

                "threshold": {
                    "line": {
                        "color": "#EF4444",
                        "width": 4
                    },
                    "thickness": 0.8,
                    "value": 70
                }
            }
        )
    )

    gauge.update_layout(

        paper_bgcolor="#141F30",

        font={
            "color": "#F1F5F9"
        },

        height=350,

        margin=dict(
            l=30,
            r=30,
            t=60,
            b=20
        )
    )


    # ======================================
    # FAILURE SCORE HISTORY
    # ======================================

    chart_data = history.tail(50).copy()

    chart_data["reading"] = (
        "#" + chart_data["id"].astype(str)
    )

    chart_data["failure_score_percent"] = (
        chart_data["failure_probability"] * 100
    )

    fig = px.line(

        chart_data,

        x="reading",

        y="failure_score_percent",

        hover_data=["timestamp"],

        title=t("failure_score"),

        markers=True,

        template="plotly_dark",

        labels={
            "reading": t("reading_sequence"),
            "timestamp": "UTC",
            "failure_score_percent":
                t("failure_score") + " (%)"
        }
    )

    fig.update_traces(

        line=dict(
            color="#38BDF8",
            width=3
        ),

        marker=dict(
            size=6
        )
    )

    fig.add_hline(
        y=70,
        line_dash="dash",
        line_color="#EF4444"
    )

    fig.update_layout(

        paper_bgcolor="#141F30",

        plot_bgcolor="#141F30",

        height=350,

        margin=dict(
            l=20,
            r=20,
            t=50,
            b=20
        ),

        yaxis_range=[0, 100]
    )


    # ======================================
    # DISPLAY GAUGE AND GRAPH
    # ======================================

    gauge_col, graph_col = st.columns([1, 2])

    with gauge_col:

        st.plotly_chart(
            gauge,
            width="stretch",
            key="failure_gauge"
        )

    with graph_col:

        st.plotly_chart(
            fig,
            width="stretch",
            key="failure_history"
        )

# ==========================================
# REUSABLE TELEMETRY CHART
# ==========================================

def create_telemetry_chart(
    data,
    column,
    title,
    unit,
    color
):

    fig = px.line(
        data,
        x="reading",
        y=column,
        title=title,
        markers=True,
        hover_data=["timestamp"],
        template="plotly_dark",
        labels={
            "reading": t("reading_sequence"),
            column: f"{title} ({unit})",
            "timestamp": "UTC"
        }
    )

    fig.update_traces(
        line=dict(
            color=color,
            width=3
        ),
        marker=dict(size=5),
        fill="tozeroy",
        fillcolor=f"rgba({int(color[1:3], 16)}, {int(color[3:5], 16)}, {int(color[5:7], 16)}, 0.06)"
    )

    fig.update_layout(
        paper_bgcolor="#141F30",
        plot_bgcolor="#141F30",
        height=320,
        margin=dict(
            l=20, r=20, t=50, b=20
        ),
        hovermode="x unified"
    )

    return fig


# ==========================================
# LIVE MONITORING PAGE
# ==========================================

@st.fragment(run_every=DASHBOARD_REFRESH)
def render_live_monitoring():

    history = get_machine_history()

    if history.empty:
        st.info(t("no_readings"))
        return

    history = history.sort_values("id")

    latest = history.iloc[-1]

    st.caption(
        f"{latest['machine_id']} | "
        f"{t('simulated_data')} | "
        f"{t('refresh_interval')}: "
        f"{DASHBOARD_REFRESH or 'Manual'}"
    )

    st.caption(str(latest["timestamp"]))

    data = history.tail(50).copy()

    data["reading"] = (
        "#" + data["id"].astype(str)
    )


    # ======================================
    # LATEST MACHINE METRICS
    # ======================================

    col1, col2, col3, col4, col5 = st.columns(5)

    with col1:
        with st.container(border=True):
            st.metric(
                t("air_temperature"),
                f"{latest['air_temperature']:.1f} K"
            )

    with col2:
        with st.container(border=True):
            st.metric(
                t("process_temperature"),
                f"{latest['process_temperature']:.1f} K"
            )

    with col3:
        with st.container(border=True):
            st.metric(
                t("rotational_speed"),
                f"{latest['rotational_speed']:,.0f} RPM"
            )

    with col4:
        with st.container(border=True):
            st.metric(
                t("torque"),
                f"{latest['torque']:.1f} Nm"
            )

    with col5:
        with st.container(border=True):
            st.metric(
                t("tool_wear"),
                f"{latest['tool_wear']:.0f} min"
            )

    st.divider()


    # ======================================
    # TEMPERATURE MONITORING CHART
    # ======================================

    temperature_fig = go.Figure()

    temperature_fig.add_trace(
        go.Scatter(
            x=data["reading"],
            y=data["air_temperature"],
            name=t("air_temperature"),
            mode="lines+markers",
            customdata=data["timestamp"],
            hovertemplate=(
                "%{y:.1f} K<br>"
                "UTC: %{customdata}"
                "<extra></extra>"
            ),
            line=dict(
                color="#38BDF8",
                width=3
            )
        )
    )

    temperature_fig.add_trace(
        go.Scatter(
            x=data["reading"],
            y=data["process_temperature"],
            name=t("process_temperature"),
            mode="lines+markers",
            customdata=data["timestamp"],
            hovertemplate=(
                "%{y:.1f} K<br>"
                "UTC: %{customdata}"
                "<extra></extra>"
            ),
            line=dict(
                color="#F59E0B",
                width=3
            )
        )
    )

    temperature_fig.update_layout(
        title=t("temperature_monitoring"),
        template="plotly_dark",
        paper_bgcolor="#141F30",
        plot_bgcolor="#141F30",
        xaxis_title=t("reading_sequence"),
        yaxis_title="K",
        height=320,
        margin=dict(
            l=20, r=20, t=50, b=60
        ),
        hovermode="x unified",
        legend=dict(
            orientation="h",
            y=-0.3
        )
    )


    # ======================================
    # ROTATIONAL SPEED CHART
    # ======================================

    speed_fig = create_telemetry_chart(
        data,
        "rotational_speed",
        t("rotational_speed"),
        "RPM",
        "#38BDF8"
    )


    # ======================================
    # TORQUE CHART
    # ======================================

    torque_fig = create_telemetry_chart(
        data,
        "torque",
        t("torque_monitoring"),
        "Nm",
        "#A78BFA"
    )


    # ======================================
    # TOOL WEAR CHART
    # ======================================

    wear_fig = create_telemetry_chart(
        data,
        "tool_wear",
        t("tool_wear"),
        "min",
        "#2DD4BF"
    )


    # ======================================
    # DISPLAY TELEMETRY CHARTS
    # ======================================

    left, right = st.columns(2)

    with left:

        st.plotly_chart(
            temperature_fig,
            width="stretch",
            key="live_temperature"
        )

        st.plotly_chart(
            torque_fig,
            width="stretch",
            key="live_torque"
        )

    with right:

        st.plotly_chart(
            speed_fig,
            width="stretch",
            key="live_speed"
        )

        st.plotly_chart(
            wear_fig,
            width="stretch",
            key="live_wear"
        )

# ==========================================
# CONTROL CENTER
# ==========================================


def sync_control_mode():
    st.session_state.monitoring_mode = st.session_state.control_mode_widget


def sync_control_interval():
    st.session_state.monitoring_interval = st.session_state.control_interval_widget


def render_control_center():
    

    st.subheader(t("machine_controls"))

    st.caption("MACHINE-001")

    st.info(t("simulation_notice"))

    # ======================================
    # SIMULATION CONFIGURATION
    # ======================================

    modes = sorted(VALID_MODES)
    intervals = [10, 30, 60, 120]

    if st.session_state.get("monitoring_mode") not in modes:
        st.session_state.monitoring_mode = "random"

    if st.session_state.get("monitoring_interval") not in intervals:
        st.session_state.monitoring_interval = 60

    mode_col, interval_col = st.columns(2)

    with mode_col:
        st.selectbox(
            t("simulation_mode"),
            options=modes,
            index=modes.index(st.session_state.monitoring_mode),
            format_func=lambda mode: t(f"mode_{mode}"),
            key="control_mode_widget",
            on_change=sync_control_mode,
        )

    with interval_col:
        st.selectbox(
            t("refresh_interval"),
            options=intervals,
            index=intervals.index(st.session_state.monitoring_interval),
            format_func=lambda value: f"{value}s",
            key="control_interval_widget",
            on_change=sync_control_interval,
        )

    st.divider()

    # ======================================
    # MONITORING CONTROLS
    # ======================================

    start_col, stop_col, manual_col = st.columns(3)

    with start_col:
        if st.button(
            "▶ " + t("start_monitoring"),
            type="primary",
            width="stretch",
            disabled=st.session_state.monitoring_active,
        ):
            st.session_state.monitoring_active = True

            st.session_state.last_monitoring_time = None

            st.session_state.monitoring_error = None

            st.rerun()

    with stop_col:
        if st.button(
            "■ " + t("stop_monitoring"),
            width="stretch",
            disabled=not st.session_state.monitoring_active,
        ):
            st.session_state.monitoring_active = False

            st.rerun()

    with manual_col:
        if st.button("↻ " + t("generate_reading"), width="stretch"):
            try:
                generate_and_save_reading()

                st.session_state.monitoring_error = None

                st.success(t("reading_saved"))

            except Exception as error:
                st.session_state.monitoring_error = str(error)

    st.divider()
    render_monitoring_status()


# ==========================================
# MONITORING STATUS PANEL
# ==========================================


@st.fragment(run_every="1s")
def render_monitoring_status():

    col1, col2, col3 = st.columns(3)

    with col1:
        with st.container(border=True):
            st.metric(
                t("monitoring_status"),
                "🟢 " + t("running")
                if st.session_state.monitoring_active
                else "⚪ " + t("stopped"),
            )

    with col2:
        with st.container(border=True):
            st.metric(t("refresh_interval"), f"{st.session_state.monitoring_interval}s")

    with col3:
        with st.container(border=True):
            st.metric(t("generated_readings"), st.session_state.generated_readings)

    # ======================================
    # NEXT READING COUNTDOWN
    # ======================================

    if st.session_state.monitoring_active:
        last_time = st.session_state.last_monitoring_time

        interval = st.session_state.monitoring_interval

        if last_time is None:
            remaining = 0

        else:
            elapsed = time.monotonic() - last_time

            remaining = max(0, interval - elapsed)

        progress = max(0.0, min(1.0, 1 - remaining / interval))

        st.progress(progress)

        st.caption(f"{t('next_reading')}: {remaining:.0f}s")

    # ======================================
    # ERROR HANDLING
    # ======================================

    if st.session_state.monitoring_error:
        st.error(st.session_state.monitoring_error)

    # ======================================
    # LATEST GENERATED READING
    # ======================================

    result = st.session_state.latest_monitoring_result

    if result is not None:
        st.subheader(t("latest_reading"))

        risk = result["failure_probability"] * 100

        col4, col5, col6 = st.columns(3)

        col4.metric(t("failure_score"), f"{risk:.2f}%")

        col5.metric(
            t("machine_status"),
            t("failure_detected")
            if result["failure_prediction"] == 1
            else (
                t("anomaly_detected")
                if result["anomaly_detected"] == 1
                else t("no_alerts")
            ),
        )

        col6.metric(
            t("anomaly_status"),
            t("anomaly_detected")
            if result["anomaly_detected"] == 1
            else t("no_alerts"),
        )

        st.caption(result["timestamp"])

        with st.expander(t("raw_reading")):
            st.json(result)


# ==========================================
# INTELLIGENT ALERT CENTER
# ==========================================


@st.fragment(run_every=DASHBOARD_REFRESH)
def render_alert_center():

    alerts = get_alert_history()

    summary = get_alert_summary(alerts)

    # ======================================
    # ALERT SUMMARY CARDS
    # ======================================

    metrics = [
        ("total_alerts", summary["total_alerts"]),
        ("critical_alerts", summary["critical_alerts"]),
        ("warning_alerts", summary["warning_alerts"]),
        ("failure_alerts", summary["failure_alerts"]),
        ("anomaly_alerts", summary["anomaly_alerts"]),
        ("combined_alerts", summary["combined_alerts"]),
    ]

    for start in range(0, len(metrics), 3):
        columns = st.columns(3)

        for col, (label, value) in zip(columns, metrics[start : start + 3]):
            with col:
                with st.container(border=True):
                    st.metric(t(label), value)

    st.divider()

    if alerts.empty:
        st.success(t("no_alert_records"))

        return

    # ======================================
    # ALERT DISTRIBUTION CHART
    # ======================================

    failure_only = summary["failure_alerts"] - summary["combined_alerts"]

    anomaly_only = summary["anomaly_alerts"] - summary["combined_alerts"]

    fig = go.Figure(
        go.Pie(
            labels=[t("alert_failure"), t("alert_anomaly"), t("alert_combined")],
            values=[failure_only, anomaly_only, summary["combined_alerts"]],
            hole=0.65,
            sort=False,
            marker=dict(colors=["#EF4444", "#F59E0B", "#A78BFA"]),
            textinfo="percent",
        )
    )

    fig.update_layout(
        title=t("alert_distribution"),
        template="plotly_dark",
        paper_bgcolor="#141F30",
        plot_bgcolor="#141F30",
        height=350,
        margin=dict(l=20, r=20, t=50, b=20),
        annotations=[
            dict(
                text=str(summary["total_alerts"]),
                x=0.5,
                y=0.5,
                font_size=30,
                showarrow=False,
            )
        ],
    )

    st.plotly_chart(fig, width="stretch", key="alert_distribution_chart")

    st.divider()

    # ======================================
    # ALERT FILTERS
    # ======================================

    st.subheader(t("alert_history"))

    col1, col2, col3 = st.columns(3)

    with col1:
        machine = st.selectbox(
            t("machine_filter"),
            options=["all", *alerts["machine_id"].unique()],
            format_func=lambda value: t("all") if value == "all" else value,
            key="alert_machine_filter",
        )

    with col2:
        alert_type = st.selectbox(
            t("alert_type"),
            options=["all", "failure", "anomaly", "combined"],
            format_func=lambda value: (
                t("all") if value == "all" else t(f"alert_{value}")
            ),
            key="alert_type_filter",
        )

    with col3:
        severity = st.selectbox(
            t("severity"),
            options=["all", "critical", "warning"],
            format_func=lambda value: t("all") if value == "all" else t(value),
            key="alert_severity_filter",
        )

    filtered = alerts.copy()

    if machine != "all":
        filtered = filtered[filtered["machine_id"] == machine]

    if alert_type != "all":
        filtered = filtered[filtered["alert_type"] == alert_type]

    if severity != "all":
        filtered = filtered[filtered["severity"] == severity]

    # ======================================
    # ALERT HISTORY TABLE
    # ======================================

    display = filtered[
        ["id", "machine_id", "timestamp", "alert_type", "severity", "failure_score"]
    ].copy()

    display["alert_type"] = display["alert_type"].map(lambda value: t(f"alert_{value}"))

    display["severity"] = display["severity"].map(t)

    st.dataframe(
        display,
        width="stretch",
        hide_index=True,
        column_config={
            "id": t("reading_sequence"),
            "machine_id": t("machine_filter"),
            "timestamp": "UTC",
            "alert_type": t("alert_type"),
            "severity": t("severity"),
            "failure_score": st.column_config.NumberColumn(
                t("failure_score"), format="%.2f%%"
            ),
        },
    )

    # ======================================
    # CSV REPORT EXPORT
    # ======================================

    csv_data = filtered.to_csv(index=False).encode("utf-8-sig")

    st.download_button(
        label="⬇ " + t("export_alerts"),
        data=csv_data,
        file_name="predictx_alert_report.csv",
        mime="text/csv",
        width="stretch",
        disabled=filtered.empty,
    )

# ==========================================
# HISTORICAL ANALYTICS PAGE
# ==========================================

def render_historical_analytics():

    history = load_historical_data()

    if history.empty:
        st.info(t("no_readings"))
        return

    st.caption(t("simulated_data"))

    # ======================================
    # HISTORICAL FILTERS
    # ======================================

    st.subheader(t("historical_filters"))

    machine_ids = sorted(
        history["machine_id"].unique().tolist()
    )

    filter_col1, filter_col2, filter_col3 = st.columns(3)

    with filter_col1:

        selected_machine = st.selectbox(
            t("machine_filter"),
            ["all"] + machine_ids,
            format_func=lambda value: (
                t("all") if value == "all" else value
            ),
            key="historical_machine"
        )

    with filter_col2:

        start_date = st.date_input(
            t("start_date"),
            value=history["timestamp"].min().date(),
            key="historical_start_date"
        )

    with filter_col3:

        end_date = st.date_input(
            t("end_date"),
            value=history["timestamp"].max().date(),
            key="historical_end_date"
        )

    if start_date > end_date:
        st.error(t("invalid_date_range"))
        return

    start_time = pd.Timestamp(
        start_date,
        tz="UTC"
    )

    end_time = (
        pd.Timestamp(end_date, tz="UTC")
        + pd.Timedelta(days=1)
    )

    # ======================================
    # FILTER HISTORICAL RECORDS
    # ======================================

    filtered_history = history[
        (history["timestamp"] >= start_time)
        & (history["timestamp"] < end_time)
    ].copy()

    if selected_machine != "all":

        filtered_history = filtered_history[
            filtered_history["machine_id"]
            == selected_machine
        ]

    if filtered_history.empty:
        st.warning(t("no_historical_records"))
        return

    st.divider()

    # ======================================
    # HISTORICAL SUMMARY CARDS
    # ======================================

    summary = get_historical_summary(
        filtered_history
    )

    st.subheader(t("historical_summary"))

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        with st.container(border=True):
            st.metric(
                t("total_readings"),
                summary["total_readings"]
            )

    with col2:
        with st.container(border=True):
            st.metric(
                t("normal_readings"),
                summary["normal_readings"]
            )

    with col3:
        with st.container(border=True):
            st.metric(
                t("flagged_readings"),
                summary["flagged_readings"]
            )

    with col4:
        with st.container(border=True):
            st.metric(
                t("average_failure_score"),
                f"{summary['average_failure_score']:.2f}%"
            )

    col5, col6, col7 = st.columns(3)

    with col5:
        with st.container(border=True):
            st.metric(
                t("failure_readings"),
                summary["failure_readings"]
            )

    with col6:
        with st.container(border=True):
            st.metric(
                t("anomaly_readings"),
                summary["anomaly_readings"]
            )

    with col7:
        with st.container(border=True):
            st.metric(
                t("maximum_failure_score"),
                f"{summary['maximum_failure_score']:.2f}%"
            )

    st.divider()




    # ======================================
    # HISTORICAL FAILURE SCORE TIMELINE
    # ======================================

    chart_data = filtered_history.sort_values(
        "timestamp"
    ).copy()

    chart_data["failure_score_percent"] = (
        chart_data["failure_probability"] * 100
    )

    historical_fig = px.line(
        chart_data,
        x="timestamp",
        y="failure_score_percent",
        color="machine_id",
        markers=True,
        title=t("historical_failure_trend"),
        template="plotly_dark",
        labels={
            "timestamp": "UTC",
            "machine_id": t("machine_filter"),
            "failure_score_percent":
                t("failure_score") + " (%)"
        }
    )

    historical_fig.update_traces(
    mode="markers",
    marker=dict(
        size=7,
        color="#38BDF8"
    )
)

    historical_fig.add_hline(
        y=70,
        line_dash="dash",
        line_color="#EF4444",
        annotation_text="70%",
        annotation_position="top right"
    )

    historical_fig.update_layout(
        paper_bgcolor="#141F30",
        plot_bgcolor="#141F30",
        height=400,
        yaxis_range=[0, 100],
        hovermode="x unified",
        margin=dict(
            l=20,
            r=20,
            t=60,
            b=20
        ),
        xaxis=dict(
            rangeslider=dict(visible=True)
        )
    )

    st.plotly_chart(
        historical_fig,
        width="stretch",
        key="historical_failure_chart"
    )

    st.divider()


    # ======================================
    # DAILY ALERT ANALYSIS
    # ======================================

    daily_data = get_daily_alerts(
        filtered_history
    )

    daily_fig = go.Figure()

    daily_fig.add_trace(
        go.Bar(
            x=daily_data["date"],
            y=daily_data["total_readings"],
            name=t("total_readings"),
            marker_color="#38BDF8"
        )
    )

    daily_fig.add_trace(
        go.Bar(
            x=daily_data["date"],
            y=daily_data["failure_alerts"],
            name=t("failure_alerts"),
            marker_color="#EF4444"
        )
    )

    daily_fig.add_trace(
        go.Bar(
            x=daily_data["date"],
            y=daily_data["anomaly_alerts"],
            name=t("anomaly_alerts"),
            marker_color="#F59E0B"
        )
    )

    daily_fig.add_trace(
        go.Bar(
            x=daily_data["date"],
            y=daily_data["total_alerts"],
            name=t("flagged_readings"),
            marker_color="#A78BFA"
        )
    )

    daily_fig.update_layout(
        title=t("daily_alert_analysis"),
        template="plotly_dark",
        paper_bgcolor="#141F30",
        plot_bgcolor="#141F30",
        barmode="group",
        height=400,
        xaxis_title=t("date_utc"),
        yaxis_title=t("reading_count"),
        hovermode="x unified",
        margin=dict(
            l=20,
            r=20,
            t=60,
            b=60
        ),
        legend=dict(
            orientation="h",
            y=-0.25
        )
    )

    daily_fig.update_xaxes(
        type="category"
    )

    daily_fig.update_yaxes(
    rangemode="tozero",
    tickmode="auto",
    nticks=7,
    tickformat="d"
)

    st.plotly_chart(
        daily_fig,
        width="stretch",
        key="historical_daily_alerts"
    )

    st.divider()



    # ======================================
    # HISTORICAL READING DISTRIBUTION
    # ======================================

    failure_mask = (
        filtered_history["failure_prediction"] == 1
    )

    anomaly_mask = (
        filtered_history["anomaly_detected"] == 1
    )

    normal_count = int(
        (~failure_mask & ~anomaly_mask).sum()
    )

    failure_only = int(
        (failure_mask & ~anomaly_mask).sum()
    )

    anomaly_only = int(
        (~failure_mask & anomaly_mask).sum()
    )

    combined_count = int(
        (failure_mask & anomaly_mask).sum()
    )

    distribution_fig = go.Figure(
        go.Pie(
            labels=[
                t("normal_readings"),
                t("alert_failure"),
                t("alert_anomaly"),
                t("alert_combined")
            ],
            values=[
                normal_count,
                failure_only,
                anomaly_only,
                combined_count
            ],
            hole=0.65,
            sort=False,
            marker=dict(
                colors=[
                    "#22C55E",
                    "#EF4444",
                    "#F59E0B",
                    "#A78BFA"
                ]
            ),
            textinfo="percent",
            hovertemplate=(
                "%{label}<br>"
                "%{value} (%{percent})"
                "<extra></extra>"
            )
        )
    )

    distribution_fig.update_layout(
        title=t("historical_reading_distribution"),
        template="plotly_dark",
        paper_bgcolor="#141F30",
        plot_bgcolor="#141F30",
        height=400,
        margin=dict(
            l=20,
            r=20,
            t=60,
            b=20
        ),
        annotations=[
            dict(
                text=str(summary["total_readings"]),
                x=0.5,
                y=0.5,
                font_size=32,
                showarrow=False
            )
        ]
    )

    st.plotly_chart(
        distribution_fig,
        width="stretch",
        key="historical_reading_distribution"
    )

    st.divider()


    # ======================================
    # SENSOR STATISTICS
    # ======================================

    st.subheader(t("sensor_statistics"))

    sensor_labels = {
        "air_temperature": t("air_temperature") + " (K)",
        "process_temperature": t("process_temperature") + " (K)",
        "rotational_speed": t("rotational_speed") + " (RPM)",
        "torque": t("torque") + " (Nm)",
        "tool_wear": t("tool_wear") + " (min)",
        "failure_probability": t("failure_score")
    }

    sensor_stats = get_sensor_statistics(
        filtered_history
    )

    sensor_stats = sensor_stats.rename(
        index=sensor_labels,
        columns={
            "minimum": t("minimum"),
            "average": t("average"),
            "maximum": t("maximum"),
            "standard_deviation": t("standard_deviation")
        }
    )

    sensor_stats.index.name = t("parameter")

    st.dataframe(
        sensor_stats.style.format(
            "{:.2f}",
            na_rep="—"
        ),
        width="stretch"
    )

    st.divider()


    # ======================================
    # SENSOR CORRELATION HEATMAP
    # ======================================

    correlation = get_sensor_correlation(
        filtered_history
    )

    correlation = correlation.rename(
        index=sensor_labels,
        columns=sensor_labels
    )

    correlation_fig = px.imshow(
        correlation,
        text_auto=".2f",
        aspect="auto",
        color_continuous_scale=[
            [0.0, "#EF4444"],
            [0.5, "#F1F5F9"],
            [1.0, "#2563EB"]
        ],
        zmin=-1,
        zmax=1,
        title=t("sensor_correlation"),
        template="plotly_dark"
    )

    correlation_fig.update_layout(
        paper_bgcolor="#141F30",
        plot_bgcolor="#141F30",
        height=500,
        margin=dict(
            l=20,
            r=20,
            t=60,
            b=40
        ),
        coloraxis_colorbar=dict(
            title=t("correlation"),
            tickvals=[-1, -0.5, 0, 0.5, 1]
        )
    )

    correlation_fig.update_xaxes(
        tickangle=-30
    )

    st.plotly_chart(
        correlation_fig,
        width="stretch",
        key="historical_correlation_heatmap"
    )

    st.caption(t("correlation_notice"))

    st.divider()

    
    # ======================================
    # HISTORICAL DATA EXPORT
    # ======================================

    st.subheader(t("historical_data_export"))

    st.caption(t("historical_export_notice"))

    # Prepare export data

    history_csv = filtered_history.to_csv(
        index=False
    ).encode("utf-8-sig")

    statistics_csv = get_sensor_statistics(
        filtered_history
    ).to_csv(
        index=True,
        index_label="parameter"
    ).encode("utf-8-sig")

    daily_alerts_csv = get_daily_alerts(
        filtered_history
    ).to_csv(
        index=False
    ).encode("utf-8-sig")

    # Generate filename suffix

    date_suffix = (
        f"{start_date}_{end_date}"
    )

    # Export interface

    export_col1, export_col2, export_col3 = (
        st.columns(3)
    )

    with export_col1:

        with st.container(border=True):

            st.markdown(
                "### 📄 " + t("machine_history")
            )

            st.metric(
                t("total_readings"),
                len(filtered_history)
            )

            st.download_button(
                label=t("download_history"),
                data=history_csv,
                file_name=(
                    f"PredictX_History_{date_suffix}.csv"
                ),
                mime="text/csv",
                width="stretch",
                key="download_historical_data"
            )

    with export_col2:

        with st.container(border=True):

            st.markdown(
                "### 📊 " + t("sensor_statistics")
            )

            st.metric(
                t("parameter_count"),
                len(sensor_stats)
            )

            st.download_button(
                label=t("download_statistics"),
                data=statistics_csv,
                file_name=(
                    f"PredictX_Statistics_{date_suffix}.csv"
                ),
                mime="text/csv",
                width="stretch",
                key="download_sensor_statistics"
            )

    with export_col3:

        with st.container(border=True):

            st.markdown(
                "### 🔔 " + t("daily_alert_report")
            )

            st.metric(
                t("recorded_days"),
                len(daily_data)
            )

            st.download_button(
                label=t("download_daily_alerts"),
                data=daily_alerts_csv,
                file_name=(
                    f"PredictX_Daily_Alerts_{date_suffix}.csv"
                ),
                mime="text/csv",
                width="stretch",
                key="download_historical_alerts"
            )
# ==========================================
# CACHED GLOBAL SHAP ANALYSIS
# ==========================================

@st.cache_data(show_spinner=False)
def load_global_shap_importance(sample_size=1000):

    data_path = (
        BASE_DIR
        / "data"
        / "raw"
        / "ai4i2020.csv"
    )

    dataset = pd.read_csv(data_path)

    importance = get_global_feature_importance(
        dataset,
        sample_size=sample_size
    )

    actual_sample_size = min(
        len(dataset),
        sample_size
    )

    return importance, actual_sample_size
# ==========================================
# AI EXPLAINABILITY PAGE
# ==========================================

def render_ai_explainability():

    st.subheader(t("ai_explainability"))

    st.caption(t("explainability_description"))

    history = get_machine_history()

    if history.empty:
        st.info(t("no_readings"))
        return

    history = history.sort_values(
        "timestamp",
        ascending=False
    )

    # ======================================
    # MACHINE AND READING SELECTION
    # ======================================

    col1, col2 = st.columns(2)

    with col1:

        selected_machine = st.selectbox(
            t("machine_filter"),
            options=sorted(
                history["machine_id"].unique()
            ),
            key="shap_machine_selector"
        )

    machine_history = history[
        history["machine_id"] == selected_machine
    ].copy()

    machine_history = machine_history.set_index("id")

    with col2:

        selected_reading = st.selectbox(
            t("select_machine_reading"),
            options=machine_history.index.tolist(),
            format_func=lambda reading_id: (
                f"#{reading_id} | "
                f"{machine_history.loc[reading_id, 'timestamp']}"
            ),
            key="shap_reading_selector"
        )

    reading = machine_history.loc[selected_reading]

    # ======================================
    # RECONSTRUCT MODEL INPUT
    # ======================================

    machine_data = {
        "Type": str(reading["product_type"]),
        "Air temperature [K]":
            float(reading["air_temperature"]),
        "Process temperature [K]":
            float(reading["process_temperature"]),
        "Rotational speed [rpm]":
            int(reading["rotational_speed"]),
        "Torque [Nm]":
            float(reading["torque"]),
        "Tool wear [min]":
            int(reading["tool_wear"])
    }

    st.divider()

    # ======================================
    # GENERATE SHAP EXPLANATION
    # ======================================

    try:

        with st.spinner(t("generating_explanation")):

            result = explain_prediction(machine_data)

    except Exception as error:

        st.error(t("explanation_error"))
        st.exception(error)
        return

    st.success(t("explanation_generated"))

    # Temporary backend verification

    
    # ======================================
    # PREDICTION SUMMARY
    # ======================================

    st.subheader(t("prediction_summary"))

    failure_score = (
        result["failure_probability"] * 100
    )

    failure_threshold = (
        result["threshold"] * 100
    )

    failure_detected = (
        result["failure_prediction"] == 1
    )

    anomaly_detected = (
        result["anomaly_detected"] == 1
    )

    additivity_passed = (
        result["additivity_passed"]
    )

    col1, col2, col3, col4 = st.columns(4)

    with col1:

        with st.container(border=True):

            st.metric(
                label=t("failure_score"),
                value=f"{failure_score:.2f}%"
            )

            st.caption(
                f"{t('failure_threshold')}: "
                f"{failure_threshold:.0f}%"
            )

    with col2:

        with st.container(border=True):

            st.metric(
                label=t("failure_prediction"),
                value=(
                    t("failure_flagged")
                    if failure_detected
                    else t("normal_prediction")
                )
            )

            if failure_detected:
                st.error(t("failure_flagged"))
            else:
                st.success(t("normal_prediction"))

    with col3:

        with st.container(border=True):

            st.metric(
                label=t("anomaly_status"),
                value=(
                    t("anomaly_detected")
                    if anomaly_detected
                    else t("no_anomaly")
                )
            )

            st.caption("Isolation Forest")

    with col4:

        with st.container(border=True):

            st.metric(
                label=t("explanation_verification"),
                value=(
                    t("verification_passed")
                    if additivity_passed
                    else t("verification_failed")
                )
            )

            st.caption("SHAP Additivity")

    st.divider()

    # ======================================
    # FAILURE SCORE GAUGE
    # ======================================

    gauge_color = (
        "#EF4444"
        if failure_detected
        else "#22C55E"
    )

    shap_gauge = go.Figure(

        go.Indicator(

            mode="gauge+number",

            value=failure_score,

            number={
                "suffix": "%",
                "valueformat": ".2f",
                "font": {
                    "size": 42,
                    "color": gauge_color
                }
            },

            title={
                "text": t("failure_score_analysis")
            },

            gauge={

                "axis": {
                    "range": [0, 100]
                },

                "bar": {
                    "color": gauge_color
                },

                "bgcolor": "#141F30",

                "borderwidth": 0,

                "steps": [

                    {
                        "range": [0, failure_threshold],
                        "color": "rgba(34,197,94,0.15)"
                    },

                    {
                        "range": [failure_threshold, 100],
                        "color": "rgba(239,68,68,0.15)"
                    }

                ],

                "threshold": {

                    "line": {
                        "color": "#F8FAFC",
                        "width": 4
                    },

                    "thickness": 0.8,

                    "value": failure_threshold

                }

            }

        )

    )

    shap_gauge.update_layout(

        template="plotly_dark",

        paper_bgcolor="#141F30",

        height=330,

        margin=dict(
            l=35,
            r=35,
            t=65,
            b=20
        )

    )

    st.plotly_chart(

        shap_gauge,

        width="stretch",

        key="shap_failure_gauge"

    )

    st.caption(t("shap_score_notice"))

    st.divider()

    # ======================================
    # SHAP WATERFALL CHART
    # ======================================

    st.subheader(t("shap_waterfall_chart"))

    st.caption(t("shap_waterfall_description"))

    waterfall_data = result["contributions"].copy()

    # Human-readable feature names

    feature_labels = {

        "remainder__Air temperature [K]":
            t("air_temperature") + " (K)",

        "remainder__Process temperature [K]":
            t("process_temperature") + " (K)",

        "remainder__Rotational speed [rpm]":
            t("rotational_speed") + " (RPM)",

        "remainder__Torque [Nm]":
            t("torque") + " (Nm)",

        "remainder__Tool wear [min]":
            t("tool_wear") + " (min)",

        "cat__Type_H": t("product_type") + " H",

        "cat__Type_L": t("product_type") + " L",

        "cat__Type_M": t("product_type") + " M"

    }

    waterfall_data["display_feature"] = (
        waterfall_data["feature"].map(
            feature_labels
        ).fillna(
            waterfall_data["feature"]
        )
    )

    # Extract model outputs

    base_value = float(
        result["base_value"]
    )

    final_value = float(
        result["raw_prediction"]
    )

    # Baseline and final prediction metrics

    base_col, final_col = st.columns(2)

    with base_col:

        st.metric(
            t("shap_base_value"),
            f"{base_value:.4f}"
        )

    with final_col:

        st.metric(
            t("shap_final_value"),
            f"{final_value:.4f}"
        )

    # Prepare waterfall chart data

    waterfall_labels = (

        [t("shap_base_value")]

        + waterfall_data[
            "display_feature"
        ].tolist()

        + [t("shap_final_value")]

    )

    waterfall_values = (

        [base_value]

        + waterfall_data[
            "shap_value"
        ].tolist()

        + [0.0]

    )

    waterfall_measures = (

        ["absolute"]

        + ["relative"] * len(waterfall_data)

        + ["total"]

    )

    waterfall_text = (

        [f"{base_value:.4f}"]

        + [
            f"{value:+.4f}"
            for value in waterfall_data[
                "shap_value"
            ]
        ]

        + [
            f"{result['reconstructed_margin']:.4f}"
        ]

    )

    # ======================================
    # CREATE INTERACTIVE PLOTLY CHART
    # ======================================

    waterfall_fig = go.Figure(

        go.Waterfall(

            orientation="h",

            measure=waterfall_measures,

            y=waterfall_labels,

            x=waterfall_values,

            text=waterfall_text,

            textposition="outside",

            connector={

                "line": {
                    "color": "#64748B",
                    "width": 1,
                    "dash": "dot"
                }

            },

            increasing={
                "marker": {
                    "color": "#EF4444"
                }
            },

            decreasing={
                "marker": {
                    "color": "#38BDF8"
                }
            },

            totals={
                "marker": {
                    "color": "#A78BFA"
                }
            },

            hovertemplate=(
                "%{y}<br>"
                + t("shap_value")
                + ": %{x:.6f}"
                + "<extra></extra>"
            )

        )

    )

    waterfall_fig.update_layout(

        template="plotly_dark",

        paper_bgcolor="#141F30",

        plot_bgcolor="#141F30",

        height=550,

        showlegend=False,

        waterfallgap=0.35,

        margin=dict(
            l=30,
            r=90,
            t=35,
            b=45
        ),

        xaxis_title=t("shap_raw_output"),

        yaxis=dict(
            autorange="reversed",
            automargin=True
        )

    )

    waterfall_fig.update_xaxes(

        zeroline=True,

        zerolinecolor="#94A3B8",

        gridcolor="#263449"

    )

    st.plotly_chart(

        waterfall_fig,

        width="stretch",

        key="shap_waterfall_plot"

    )

    # ======================================
    # ADDITIVITY VERIFICATION
    # ======================================

    if result["additivity_passed"]:

        st.success(
            t("shap_additivity_success")
        )

    else:

        st.warning(
            t("shap_additivity_warning")
        )

    st.caption(

        f"{t('shap_additivity_error')}: "

        f"{result['additivity_error']:.8f}"

    )

    st.caption(t("shap_waterfall_notice"))

    st.divider()


    # ======================================
    # FEATURE CONTRIBUTION ANALYSIS
    # ======================================

    st.subheader(t("feature_contribution_analysis"))

    st.caption(t("feature_contribution_description"))

    contribution_data = waterfall_data.copy()

    contribution_data = contribution_data.sort_values(
        "absolute_impact",
        ascending=False
    ).reset_index(drop=True)

    # ======================================
    # STRONGEST FEATURE CONTRIBUTIONS
    # ======================================

    positive_features = contribution_data[
        contribution_data["shap_value"] > 0
    ]

    negative_features = contribution_data[
        contribution_data["shap_value"] < 0
    ]

    positive_col, negative_col = st.columns(2)

    with positive_col:

        with st.container(border=True):

            st.caption(t("strongest_positive_contribution"))

            if not positive_features.empty:

                strongest_positive = positive_features.iloc[0]

                st.markdown(
                    f"**{strongest_positive['display_feature']}**"
                )

                st.metric(
                    label=t("shap_value"),
                    value=(
                        f"{strongest_positive['shap_value']:+.4f}"
                    )
                )

            else:

                st.info(t("no_positive_contribution"))

    with negative_col:

        with st.container(border=True):

            st.caption(t("strongest_negative_contribution"))

            if not negative_features.empty:

                strongest_negative = negative_features.iloc[0]

                st.markdown(
                    f"**{strongest_negative['display_feature']}**"
                )

                st.metric(
                    label=t("shap_value"),
                    value=(
                        f"{strongest_negative['shap_value']:+.4f}"
                    )
                )

            else:

                st.info(t("no_negative_contribution"))

    # ======================================
    # CONTRIBUTION CHART
    # ======================================

    contribution_colors = [

        "#EF4444" if value > 0

        else "#38BDF8" if value < 0

        else "#94A3B8"

        for value in contribution_data["shap_value"]

    ]

    contribution_fig = go.Figure(

        go.Bar(

            x=contribution_data["shap_value"],

            y=contribution_data["display_feature"],

            orientation="h",

            marker_color=contribution_colors,

            text=[
                f"{value:+.4f}"
                for value in contribution_data["shap_value"]
            ],

            textposition="outside",

            cliponaxis=False,

            customdata=contribution_data["feature_value"],

            hovertemplate=(

                "%{y}<br>"

                + t("feature_value")

                + ": %{customdata:.2f}<br>"

                + t("shap_value")

                + ": %{x:+.6f}"

                + "<extra></extra>"

            )

        )

    )

    # Add space for contribution labels

    max_impact = max(
        contribution_data["absolute_impact"].max(),
        0.01
    )

    contribution_fig.update_layout(

        template="plotly_dark",

        paper_bgcolor="#141F30",

        plot_bgcolor="#141F30",

        height=480,

        showlegend=False,

        bargap=0.35,

        margin=dict(
            l=30,
            r=40,
            t=30,
            b=50
        ),

        xaxis=dict(

            title=t("shap_raw_output"),

            range=[
                -max_impact * 1.3,
                max_impact * 1.3
            ],

            zeroline=True,

            zerolinewidth=2,

            zerolinecolor="#94A3B8",

            gridcolor="#263449"

        ),

        yaxis=dict(

            autorange="reversed",

            automargin=True

        )

    )

    st.plotly_chart(

        contribution_fig,

        width="stretch",

        key="shap_feature_contribution_chart"

    )

    st.caption(t("shap_waterfall_notice"))

    st.divider()

    # ======================================
    # DETAILED FEATURE ANALYSIS TABLE
    # ======================================

    st.subheader(t("detailed_feature_analysis"))

    display_table = contribution_data[

        [
            "display_feature",
            "feature_value",
            "shap_value",
            "absolute_impact",
            "impact"
        ]

    ].copy()

    impact_labels = {

        "increases_risk": t("increases_risk"),

        "decreases_risk": t("decreases_risk"),

        "neutral": t("neutral_impact")

    }

    display_table["impact"] = (

        display_table["impact"].map(
            impact_labels
        ).fillna(
            display_table["impact"]
        )

    )

    display_table = display_table.rename(

        columns={

            "display_feature": t("parameter"),

            "feature_value": t("feature_value"),

            "shap_value": t("shap_value"),

            "absolute_impact": t("absolute_impact"),

            "impact": t("feature_impact")

        }

    )

    st.dataframe(

        display_table.style.format({

            t("feature_value"): "{:.2f}",

            t("shap_value"): "{:+.4f}",

            t("absolute_impact"): "{:.4f}"

        }),

        width="stretch",

        hide_index=True

    )

    st.caption(t("encoded_feature_notice"))

    st.divider()


    # ======================================
    # GLOBAL FEATURE IMPORTANCE
    # ======================================

    st.subheader(t("global_feature_importance"))

    st.caption(t("global_importance_description"))

    try:

        with st.spinner(t("calculating_global_importance")):

            global_data, actual_sample_size = (
                load_global_shap_importance(
                    sample_size=1000
                )
            )

    except Exception as error:

        st.error(t("global_importance_error"))
        st.exception(error)
        return

    global_data = global_data.copy()

    global_data["display_feature"] = (

        global_data["feature"].map(
            feature_labels
        ).fillna(
            global_data["feature"]
        )

    )

    global_data = global_data.sort_values(
        "mean_absolute_shap",
        ascending=False
    ).reset_index(drop=True)

    top_feature = global_data.iloc[0]

    # ======================================
    # GLOBAL IMPORTANCE SUMMARY
    # ======================================

    global_col1, global_col2, global_col3 = (
        st.columns(3)
    )

    with global_col1:

        with st.container(border=True):

            st.metric(
                t("sample_size"),
                f"{actual_sample_size:,}"
            )

    with global_col2:

        with st.container(border=True):

            st.metric(
                t("most_important_feature"),
                top_feature["display_feature"]
            )

            st.caption(
                f"{top_feature['importance_percent']:.2f}%"
            )

    with global_col3:

        with st.container(border=True):

            st.metric(
                t("features_analyzed"),
                len(global_data)
            )

    # ======================================
    # GLOBAL SHAP BAR CHART
    # ======================================

    global_fig = go.Figure(

        go.Bar(

            x=global_data["importance_percent"],

            y=global_data["display_feature"],

            orientation="h",

            marker=dict(

                color=global_data["importance_percent"],

                colorscale=[
                    [0, "#1D4ED8"],
                    [1, "#38BDF8"]
                ],

                showscale=False

            ),

            text=[
                f"{value:.2f}%"
                for value in global_data[
                    "importance_percent"
                ]
            ],

            textposition="outside",

            cliponaxis=False,

            customdata=global_data[
                "mean_absolute_shap"
            ],

            hovertemplate=(

                "%{y}<br>"

                + t("importance_percentage")

                + ": %{x:.2f}%<br>"

                + t("mean_absolute_shap")

                + ": %{customdata:.6f}"

                + "<extra></extra>"

            )

        )

    )

    global_fig.update_layout(

        template="plotly_dark",

        paper_bgcolor="#141F30",

        plot_bgcolor="#141F30",

        height=480,

        bargap=0.35,

        title=t("global_shap_importance"),

        margin=dict(
            l=30,
            r=60,
            t=60,
            b=50
        ),

        xaxis=dict(

            title=t("importance_percentage"),

            range=[
                0,
                max(
                    global_data[
                        "importance_percent"
                    ].max() * 1.25,
                    1
                )
            ],

            ticksuffix="%",

            gridcolor="#263449"

        ),

        yaxis=dict(

            autorange="reversed",

            automargin=True

        )

    )

    st.plotly_chart(

        global_fig,

        width="stretch",

        key="global_shap_importance_chart"

    )

    st.caption(t("global_importance_notice"))

    st.divider()


    # ======================================
    # FEATURE IMPORTANCE DISTRIBUTION
    # ======================================

    st.subheader(
        t("feature_importance_distribution")
    )

    distribution_data = global_data.copy()

    # Combine encoded product type features

    distribution_data["feature_group"] = (

        distribution_data.apply(

            lambda row: (

                t("product_type")

                if row["feature"].startswith(
                    "cat__Type_"
                )

                else row["display_feature"]

            ),

            axis=1

        )

    )

    distribution_data = (

        distribution_data.groupby(

            "feature_group",

            as_index=False

        )["importance_percent"].sum()

        .sort_values(

            "importance_percent",

            ascending=False

        )

    )

    distribution_fig = go.Figure(

        go.Pie(

            labels=distribution_data[
                "feature_group"
            ],

            values=distribution_data[
                "importance_percent"
            ],

            hole=0.65,

            sort=False,

            marker=dict(

                colors=[
                    "#38BDF8",
                    "#2563EB",
                    "#8B5CF6",
                    "#F59E0B",
                    "#22C55E",
                    "#64748B"
                ]

            ),

            textinfo="percent",

            hovertemplate=(

                "%{label}<br>"

                + t("importance_percentage")

                + ": %{value:.2f}%"

                + "<extra></extra>"

            )

        )

    )

    total_importance = distribution_data[
        "importance_percent"
    ].sum()

    distribution_fig.update_layout(

        template="plotly_dark",

        paper_bgcolor="#141F30",

        height=420,

        margin=dict(
            l=25,
            r=25,
            t=30,
            b=30
        ),

        annotations=[

            dict(

                text=(
                    f"<b>{total_importance:.0f}%</b>"
                ),

                x=0.5,

                y=0.5,

                font_size=30,

                showarrow=False

            )

        ]

    )

    st.plotly_chart(

        distribution_fig,

        width="stretch",

        key="global_shap_distribution"

    )

    st.caption(t("grouped_importance_notice"))

    st.divider()


    # ======================================
    # AUTOMATIC PREDICTION INSIGHTS
    # ======================================

    st.subheader(t("intelligent_prediction_insights"))

    st.caption(t("prediction_insights_description"))

    # ======================================
    # OVERALL PREDICTION INSIGHT
    # ======================================

    with st.container(border=True):

        st.markdown(
            f"**{t('overall_prediction_insight')}**"
        )

        if failure_detected:

            st.error(
                t("failure_insight").format(
                    score=f"{failure_score:.2f}",
                    threshold=f"{failure_threshold:.0f}"
                )
            )

        else:

            st.success(
                t("normal_insight").format(
                    score=f"{failure_score:.2f}",
                    threshold=f"{failure_threshold:.0f}"
                )
            )

        if anomaly_detected:

            st.warning(
                t("anomaly_insight")
            )

        else:

            st.info(
                t("no_anomaly_insight")
            )

    # ======================================
    # PRIMARY CONTRIBUTING FACTORS
    # ======================================

    insight_col1, insight_col2 = st.columns(2)

    with insight_col1:

        with st.container(border=True):

            st.markdown(
                f"**{t('primary_positive_factor')}**"
            )

            if not positive_features.empty:

                positive_factor = positive_features.iloc[0]

                st.markdown(
                    f"### {positive_factor['display_feature']}"
                )

                st.metric(
                    t("feature_value"),
                    f"{positive_factor['feature_value']:.2f}"
                )

                st.caption(
                    f"{t('shap_value')}: "
                    f"{positive_factor['shap_value']:+.4f}"
                )

                st.write(
                    t("positive_factor_insight").format(
                        feature=positive_factor["display_feature"]
                    )
                )

            else:

                st.info(
                    t("no_positive_contribution")
                )

    with insight_col2:

        with st.container(border=True):

            st.markdown(
                f"**{t('primary_negative_factor')}**"
            )

            if not negative_features.empty:

                negative_factor = negative_features.iloc[0]

                st.markdown(
                    f"### {negative_factor['display_feature']}"
                )

                st.metric(
                    t("feature_value"),
                    f"{negative_factor['feature_value']:.2f}"
                )

                st.caption(
                    f"{t('shap_value')}: "
                    f"{negative_factor['shap_value']:+.4f}"
                )

                st.write(
                    t("negative_factor_insight").format(
                        feature=negative_factor["display_feature"]
                    )
                )

            else:

                st.info(
                    t("no_negative_contribution")
                )

    # ======================================
    # SUGGESTED REVIEW
    # ======================================

    with st.container(border=True):

        st.markdown(
            f"**{t('suggested_review')}**"
        )

        if not additivity_passed:

            st.warning(
                t("review_verification")
            )

        elif failure_detected and anomaly_detected:

            st.error(
                t("review_combined")
            )

        elif failure_detected:

            st.warning(
                t("review_failure")
            )

        elif anomaly_detected:

            st.warning(
                t("review_anomaly")
            )

        else:

            st.success(
                t("review_normal")
            )

    # ======================================
    # EXPLANATION RELIABILITY
    # ======================================

    if additivity_passed:

        st.caption(
            t("shap_additivity_success")
        )

    else:

        st.warning(
            t("shap_additivity_warning")
        )

    st.caption(t("prediction_insights_notice"))

    st.divider()


    # ======================================
    # EXPLANATION REPORT EXPORT
    # ======================================

    st.subheader(t("explanation_report_export"))

    st.caption(t("explanation_export_description"))

    # ======================================
    # PREDICTION SUMMARY REPORT
    # ======================================

    prediction_report = pd.DataFrame([{

        "machine_id": selected_machine,

        "reading_id": selected_reading,

        "timestamp_utc": str(reading["timestamp"]),

        "data_source": "simulated",

        **machine_data,

        "failure_score_percent": failure_score,

        "failure_threshold_percent": failure_threshold,

        "failure_prediction":
            int(failure_detected),

        "anomaly_detected":
            int(anomaly_detected),

        "shap_base_value":
            result["base_value"],

        "raw_prediction":
            result["raw_prediction"],

        "reconstructed_margin":
            result["reconstructed_margin"],

        "reconstructed_score":
            result["reconstructed_score"],

        "additivity_error":
            result["additivity_error"],

        "additivity_passed":
            result["additivity_passed"],

        "explanation_model": "XGBoost",

        "anomaly_model": "Isolation Forest",

        "prediction_source":
            "Recomputed using current saved models"

    }])

    # ======================================
    # INDIVIDUAL SHAP REPORT
    # ======================================

    shap_report = result["contributions"].copy()

    shap_report.insert(
        0,
        "machine_id",
        selected_machine
    )

    shap_report.insert(
        1,
        "reading_id",
        selected_reading
    )

    shap_report.insert(
        2,
        "timestamp_utc",
        str(reading["timestamp"])
    )

    shap_report["shap_unit"] = "log-odds"

    # ======================================
    # GLOBAL IMPORTANCE REPORT
    # ======================================

    global_report = global_data[

        [
            "feature",
            "mean_absolute_shap",
            "importance_percent"
        ]

    ].copy()

    global_report["sample_size"] = (
        actual_sample_size
    )

    global_report["data_source"] = (
        "AI4I 2020 synthetic dataset"
    )

    # ======================================
    # CONVERT REPORTS TO CSV
    # ======================================

    prediction_csv = prediction_report.to_csv(
        index=False
    ).encode("utf-8-sig")

    shap_csv = shap_report.to_csv(
        index=False
    ).encode("utf-8-sig")

    global_csv = global_report.to_csv(
        index=False
    ).encode("utf-8-sig")

    # ======================================
    # REPORT FILENAMES
    # ======================================

    report_suffix = (
        f"{selected_machine}_{selected_reading}"
    )

    prediction_filename = (
        f"PredictX_Prediction_{report_suffix}.csv"
    )

    shap_filename = (
        f"PredictX_SHAP_{report_suffix}.csv"
    )

    global_filename = (
        "PredictX_Global_Importance.csv"
    )

    # ======================================
    # INDIVIDUAL DOWNLOAD CARDS
    # ======================================

    export_col1, export_col2, export_col3 = (
        st.columns(3)
    )

    with export_col1:

        with st.container(border=True):

            st.markdown(
                f"**{t('prediction_report')}**"
            )

            st.metric(
                t("machine_filter"),
                selected_machine
            )

            st.caption(
                t("prediction_report_description")
            )

            st.download_button(

                label=t("download_prediction_report"),

                data=prediction_csv,

                file_name=prediction_filename,

                mime="text/csv",

                width="stretch",

                key="download_shap_prediction_report",

                on_click="ignore"

            )

    with export_col2:

        with st.container(border=True):

            st.markdown(
                f"**{t('shap_contribution_report')}**"
            )

            st.metric(
                t("features_analyzed"),
                len(shap_report)
            )

            st.caption(
                t("shap_report_description")
            )

            st.download_button(

                label=t("download_shap_report"),

                data=shap_csv,

                file_name=shap_filename,

                mime="text/csv",

                width="stretch",

                key="download_shap_contributions",

                on_click="ignore"

            )

    with export_col3:

        with st.container(border=True):

            st.markdown(
                f"**{t('global_importance_report')}**"
            )

            st.metric(
                t("sample_size"),
                f"{actual_sample_size:,}"
            )

            st.caption(
                t("global_report_description")
            )

            st.download_button(

                label=t("download_global_report"),

                data=global_csv,

                file_name=global_filename,

                mime="text/csv",

                width="stretch",

                key="download_global_shap_report",

                on_click="ignore"

            )

    # ======================================
    # COMPLETE ZIP REPORT
    # ======================================

    zip_buffer = io.BytesIO()

    with zipfile.ZipFile(

        zip_buffer,

        mode="w",

        compression=zipfile.ZIP_DEFLATED

    ) as zip_report:

        zip_report.writestr(
            prediction_filename,
            prediction_csv
        )

        zip_report.writestr(
            shap_filename,
            shap_csv
        )

        zip_report.writestr(
            global_filename,
            global_csv
        )

    zip_buffer.seek(0)

    with st.container(border=True):

        st.markdown(
            f"**{t('complete_explanation_report')}**"
        )

        st.caption(
            t("complete_report_description")
        )

        st.download_button(

            label=t("download_complete_report"),

            data=zip_buffer.getvalue(),

            file_name=(
                f"PredictX_Explainability_"
                f"{report_suffix}.zip"
            ),

            mime="application/zip",

            width="stretch",

            key="download_complete_shap_report",

            on_click="ignore"

        )

    st.caption(t("explanation_export_notice"))

    st.divider()


# ==========================================
# PAGE ROUTING
# ==========================================

if page == "overview":

    render_overview()


elif page == "live_monitoring":

    render_live_monitoring()


elif page == "control_center":

    render_control_center()


elif page == "alert_center":

    render_alert_center()


elif page == "historical_analytics":

    render_historical_analytics()


elif page == "ai_explainability":

    render_ai_explainability()


elif page == "ai_assistant":

    render_chatbot()

    
elif page == "settings":

    render_settings()