import streamlit as st
import logging

from src.assistant.assistant_engine import (
    ask_assistant
)


logger = logging.getLogger(__name__)


# ==========================================
# PREDICTX AI CHATBOT
# ==========================================

def render_chatbot():

    # --------------------------------------
    # Header
    # --------------------------------------

    st.title("🤖 PredictX AI")

    st.caption(
        "Industrial Intelligence Assistant"
    )

    st.info(
        "Educational predictive maintenance prototype. "
        "All machine observations are simulated."
    )

    # --------------------------------------
    # Assistant information
    # --------------------------------------

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric("AI Model", "Qwen2.5")

    with col2:
        st.metric("Machine", "MACHINE-001")

    with col3:
        st.metric("Engine", "Hybrid")

    st.divider()

    # --------------------------------------
    # Initialize chat history
    # --------------------------------------

    if "predictx_chat_history" not in st.session_state:

        st.session_state.predictx_chat_history = []

    # --------------------------------------
    # Clear conversation
    # --------------------------------------

    if st.button(
        "Clear conversation",
        key="predictx_clear_chat"
    ):

        st.session_state.predictx_chat_history = []

        st.rerun()

    # --------------------------------------
    # Welcome message
    # --------------------------------------

    if not st.session_state.predictx_chat_history:

        with st.chat_message("assistant"):

            st.markdown(
                """
                ### Welcome to PredictX AI

                I can help you understand:

                - Machine status
                - Machine health statistics
                - Failure and anomaly alerts
                - Historical trends
                - SHAP model explanations

                Ask me a question about your machine.
                """
            )

    # --------------------------------------
    # Display previous messages
    # --------------------------------------

    for message in st.session_state.predictx_chat_history:

        with st.chat_message(message["role"]):

            st.text(message["content"])

    # --------------------------------------
    # Customer question
    # --------------------------------------

    prompt = st.chat_input(
        "Ask about your machine...",
        max_chars=500,
        key="predictx_chat_input"
    )

    if prompt and prompt.strip():

        prompt = prompt.strip()

        st.session_state.predictx_chat_history.append({
            "role": "user",
            "content": prompt
        })

        with st.chat_message("user"):

            st.text(prompt)

        # ----------------------------------
        # Generate assistant response
        # ----------------------------------

        with st.chat_message("assistant"):

            verified_context = None

            with st.spinner(
                "Analyzing machine information..."
            ):

                try:

                    result = ask_assistant(
                        question=prompt,
                        machine_id="MACHINE-001",
                        conversation_history=(
                            st.session_state.predictx_chat_history[:-1]
                        )
                    )

                    response = result["response"]

                    if result.get("response_source") == "generative":

                        response += (
                            "\n\nAI-generated explanation. "
                            "Machine observations are simulated."
                        )

                        verified_context = result.get(
                            "verified_context"
                        )

                except Exception:

                    logger.exception(
                        "PredictX assistant request failed"
                    )

                    response = (
                        "Machine information could not "
                        "be retrieved. Please try again."
                    )

            st.text(response)

            if verified_context:

                with st.expander("View verified machine data"):

                    st.text(verified_context)

                    
        # ----------------------------------
        # Save assistant response
        # ----------------------------------

        st.session_state.predictx_chat_history.append({
            "role": "assistant",
            "content": response
        })