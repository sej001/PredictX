import json

from src.assistant.llm_client import generate_ai_response

from src.assistant.context_engine import prepare_ai_context

from src.assistant.context_formatter import format_ai_context

from src.assistant.fallback_engine import generate_fallback_response

from src.assistant.prompts import CONVERSATION_SYSTEM_PROMPT

# ==========================================
# PREDICTX CONVERSATIONAL AI ENGINE
# ==========================================

def ask_assistant(
    question,
    machine_id="MACHINE-001",
    conversation_history=None
):

    # Validate question
    if not isinstance(question, str) or not question.strip():

        return {
            "success": False,
            "response": "Please enter a valid question.",
            "response_source": "deterministic",
            "fallback_used": False,
            "llm_used": False
        }

    question = question.strip()

    # ======================================
    # CONVERSATION HISTORY
    # ======================================

    history = []

    for message in (conversation_history or [])[-6:]:

        if (
            isinstance(message, dict)
            and message.get("role") in ["user", "assistant"]
            and isinstance(message.get("content"), str)
        ):

            history.append({
                "role": message["role"],
                "content": message["content"][:300]
            })

    # ======================================
    # RETRIEVE MACHINE CONTEXT
    # ======================================

    prepared_context = prepare_ai_context(
        question=question,
        machine_id=machine_id
    )

    formatted_context = format_ai_context(
        prepared_context
    )

    machine_context = formatted_context.get(
        "formatted_text",
        ""
    )

    if not formatted_context.get("available", False):

        machine_context = "Machine information is unavailable."

    # ======================================
    # BUILD CONVERSATIONAL PROMPT
    # ======================================

    user_message = json.dumps(
        {
            "machine_id": machine_id,
            "conversation_history": history,
            "machine_context": machine_context,
            "customer_question": question
        },
        ensure_ascii=False
    )

    # ======================================
    # GENERATE NATURAL AI RESPONSE
    # ======================================

    result = generate_ai_response(
        user_message=user_message,
        system_prompt=CONVERSATION_SYSTEM_PROMPT
    )

    # Retry without history if prompt is too large
    if result.get("error_code") == "PROMPT_BUDGET_EXCEEDED":

        user_message = json.dumps(
            {
                "machine_id": machine_id,
                "machine_context": machine_context,
                "customer_question": question
            },
            ensure_ascii=False
        )

        result = generate_ai_response(
            user_message=user_message,
            system_prompt=CONVERSATION_SYSTEM_PROMPT
        )

    # ======================================
    # DETERMINISTIC FALLBACK
    # ======================================

    if not result.get("success", False):

        reason = (
            "budget_exceeded"
            if result.get("error_code") == "PROMPT_BUDGET_EXCEEDED"
            else "generation_failed"
        )

        return generate_fallback_response(
            formatted_context,
            reason=reason
        )

    # ======================================
    # FINAL RESPONSE
    # ======================================

    return {
        "success": True,
        "response": result["response"],
        "response_source": "generative",
        "fallback_used": False,
        "llm_used": True,
        "machine_id": machine_id,
        "context_types": prepared_context["context_types"],
        "verified_context": machine_context,
        "response_verified": False,
        "llm_metrics": {
            "response_time": result.get("response_time"),
            "prompt_tokens": result.get("prompt_tokens"),
            "generated_tokens": result.get("generated_tokens")
        }
    }