# ==========================================
# PREDICTX AI FALLBACK ENGINE
# ==========================================

FALLBACK_REASONS = {
    "budget_exceeded": (
        "The requested information exceeds "
        "the AI prompt budget."
    ),

    "llm_unavailable": (
        "The AI language model is currently unavailable."
    ),

    "generation_failed": (
        "The AI explanation could not be generated."
    ),

    "context_unavailable": (
        "The requested machine information is unavailable."
    ),

    "validation_failed": (
        "The generated explanation could not be validated."
    )
}


# ==========================================
# GENERATE DETERMINISTIC FALLBACK
# ==========================================

def generate_fallback_response(
    formatted_context,
    reason="generation_failed"
):

    if not isinstance(formatted_context, dict):

        raise ValueError(
            "Formatted context must be a dictionary."
        )

    if reason not in FALLBACK_REASONS:

        raise ValueError(
            f"Unknown fallback reason: {reason}"
        )

    context_text = formatted_context.get(
        "formatted_text", ""
    )

    context_available = (
        formatted_context.get("available", False)
        and isinstance(context_text, str)
        and bool(context_text.strip())
    )

    if not context_available:

        return {
            "success": False,
            "response": (
                FALLBACK_REASONS["context_unavailable"]
            ),
            "response_source": "deterministic",
            "fallback_used": True,
            "fallback_reason": "context_unavailable",
            "llm_used": False
        }

    explanation = FALLBACK_REASONS[reason]

    response = (
        f"{explanation}\n\n"
        "Here is the available machine information:\n\n"
        f"{context_text}"
    )

    return {
        "success": True,
        "response": response,
        "response_source": "deterministic",
        "fallback_used": True,
        "fallback_reason": reason,
        "llm_used": False
    }