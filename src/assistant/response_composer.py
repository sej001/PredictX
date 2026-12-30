    # ==========================================
# PREDICTX RESPONSE COMPOSER
# ==========================================

def compose_assistant_response(
    formatted_context,
    approved_statements,
    selection_result
):

    if not isinstance(formatted_context, dict):
        raise ValueError(
            "Formatted context must be a dictionary."
        )

    if not isinstance(approved_statements, (list, tuple)):
        raise ValueError(
            "Approved statements must be a list or tuple."
        )

    if not isinstance(selection_result, dict):
        raise ValueError(
            "Selection result must be a dictionary."
        )

    context_text = formatted_context.get(
        "formatted_text", ""
    )

    if (
        not formatted_context.get("available", False)
        or not isinstance(context_text, str)
        or not context_text.strip()
    ):

        return {
            "success": False,
            "response": "Machine information is unavailable.",
            "highlights": [],
            "selection_used": False
        }

    highlights = []

    # Only accept statements from the approved list.

    if selection_result.get("success", False):

        selected = selection_result.get(
            "selected_statements", []
        )

        if isinstance(selected, list):

            for statement in selected:

                if (
                    isinstance(statement, str)
                    and statement in approved_statements
                    and statement not in highlights
                ):

                    highlights.append(statement)

    # Preserve all formatted machine facts.

    response = context_text

    if highlights:

        highlight_text = "\n".join(
            f"- {statement}"
            for statement in highlights
        )

        response = (
            "QUICK HIGHLIGHTS\n\n"
            f"{highlight_text}\n\n"
            "DETAILED MACHINE INFORMATION\n\n"
            f"{context_text}"
        )

    return {
        "success": True,
        "response": response,
        "highlights": highlights,
        "selection_used": bool(highlights),
        "response_source": (
            "hybrid"
            if highlights
            else "deterministic"
        )
    }