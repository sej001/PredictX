import streamlit as st

from config.settings_manager import (
    load_settings,
    save_settings,
    reset_settings,
    VALID_LANGUAGES,
    VALID_INTERVALS,
    VALID_MODES
)


# ==========================================
# PREDICTX SETTINGS PAGE
# ==========================================

def render_settings():

    settings = load_settings()

    st.title("⚙️ System Settings")

    st.caption(
        "Manage your PredictX environment and preferences."
    )

    # Reset widget state before creating widgets on the next run.
    keys = {
        "language": "px_settings_language",
        "monitoring_interval": "px_settings_interval",
        "simulation_mode": "px_settings_mode",
        "auto_refresh": "px_settings_refresh",
    }
    if st.session_state.pop("px_settings_reset_pending", False):
        for field, key in keys.items():
            st.session_state[key] = settings[field]

    notice = st.session_state.pop("px_settings_notice", None)
    if notice:
        st.success(notice)

    language_names = {"en": "English", "hi": "Hindi", "ja": "Japanese"}

    with st.form("predictx_preferences", clear_on_submit=False):
        st.subheader("General Preferences")
        language = st.selectbox(
            "Display Language", VALID_LANGUAGES,
            index=VALID_LANGUAGES.index(settings["language"]),
            format_func=lambda code: language_names[code],
            key=keys["language"]
        )
        st.caption("Display Theme: Industrial Dark")
        st.divider()
        st.subheader("Monitoring Configuration")
        col1, col2 = st.columns(2)
        with col1:
            monitoring_interval = st.selectbox(
                "Default Monitoring Interval", VALID_INTERVALS,
                index=VALID_INTERVALS.index(settings["monitoring_interval"]),
                format_func=lambda value: f"{value} seconds",
                key=keys["monitoring_interval"]
            )
        with col2:
            simulation_mode = st.selectbox(
                "Default Simulation Mode", VALID_MODES,
                index=VALID_MODES.index(settings["simulation_mode"]),
                format_func=lambda mode: mode.replace("_", " ").title(),
                key=keys["simulation_mode"]
            )
        auto_refresh = st.toggle(
            "Enable Automatic Dashboard Refresh",
            value=settings["auto_refresh"], key=keys["auto_refresh"]
        )
        submitted = st.form_submit_button(
            "Save Settings", type="primary", width="stretch"
        )

    if submitted:
        try:
            saved = save_settings({
                "language": language,
                "machine_id": settings["machine_id"],
                "monitoring_interval": monitoring_interval,
                "simulation_mode": simulation_mode,
                "auto_refresh": auto_refresh,
            })
            if load_settings() == saved:
                st.session_state["px_apply_preferences"] = True
                st.session_state["px_settings_notice"] = "Settings saved successfully!"
                st.rerun()
            else:
                st.error("Saved settings could not be verified.")
        except (OSError, ValueError) as exc:
            st.error(f"Unable to save settings: {exc}")

    if st.button("Reset Defaults", key="px_settings_reset", width="stretch"):
        try:
            reset_settings()
        except (OSError, ValueError) as exc:
            st.error(f"Unable to reset settings: {exc}")
        else:
            st.session_state["px_apply_preferences"] = True
            st.session_state["px_settings_reset_pending"] = True
            st.session_state["px_settings_notice"] = "Default settings restored."
            st.rerun()

    st.divider()

    # ======================================
    # MACHINE INFORMATION
    # ======================================

    st.subheader("Machine Information")

    col1, col2, col3 = st.columns(3)

    col1.metric("Machine ID", "MACHINE-001")
    col2.metric("Data Source", "Simulated")
    col3.metric("Sensors", "5")

    st.divider()

    # ======================================
    # MACHINE LEARNING CONFIGURATION
    # ======================================

    st.subheader("Machine Learning Configuration")

    col1, col2 = st.columns(2)

    with col1:

        st.markdown("**Failure Prediction Model**")
        st.write("XGBoost Classifier")

        st.markdown("**Anomaly Detection Model**")
        st.write("Isolation Forest")

    with col2:

        st.markdown("**Explainability Method**")
        st.write("TreeSHAP")

        st.markdown("**Classification Threshold**")
        st.write("70%")

    st.caption(
        "Model configuration is read-only."
    )

    st.divider()

    # ======================================
    # ABOUT PREDICTX
    # ======================================

    with st.expander("About PredictX"):

        st.markdown(
            """
            ### PredictX — Industrial Intelligence

            **Version:** 1.0.0

            **Dataset:** AI4I 2020 Predictive Maintenance

            **Technologies:**

            - Python
            - Streamlit
            - XGBoost
            - Isolation Forest
            - SHAP
            - SQLite
            - Plotly

            PredictX is an educational predictive
            maintenance prototype using simulated
            machine observations and machine learning.

            Model predictions do not confirm actual
            mechanical conditions.
            """
        )