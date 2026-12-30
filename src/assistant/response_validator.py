# ==========================================
# PREDICTX AI RESPONSE VALIDATOR
# ==========================================

def normalize_text(text):

    return " ".join(
        text.strip().casefold().split()
    )


# ==========================================
# VALIDATE AI EXPLANATION
# ==========================================

def validate_ai_explanation(
    explanation,
    approved_statements
):

    if not isinstance(explanation, str):
        return {
            "valid": False,
            "reason": "invalid_explanation"
        }

    if not explanation.strip():
        return {
            "valid": False,
            "reason": "empty_explanation"
        }

    if not isinstance(
        approved_statements, (list, tuple)
    ):
        raise ValueError(
            "Approved statements must be a list or tuple."
        )

    if not all(
        isinstance(item, str)
        for item in approved_statements
    ):
        raise ValueError(
            "Approved statements must contain strings."
        )

    normalized_explanation = normalize_text(
        explanation
    )

    approved = {
        normalize_text(statement)
        for statement in approved_statements
        if statement.strip()
    }

    if normalized_explanation in approved:

        return {
            "valid": True,
            "reason": None
        }

    return {
        "valid": False,
        "reason": "unverified_explanation"
    }