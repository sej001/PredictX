import json
from src.assistant.prompts import (
    SELECTION_SYSTEM_PROMPT
)
from src.assistant.llm_client import (
    generate_ai_response
)


# ==========================================
# STATEMENT SELECTION PROMPT
# ==========================================

SELECTION_SYSTEM_PROMPT = (
    "You are a statement selection assistant. "
    "Select the approved statements most relevant "
    "to the customer question. "
    "Return only a JSON array of integer statement IDs. "
    "For example: [1, 2, 3]. "
    "Do not generate explanations or additional facts. "
    "Do not select IDs outside the supplied list. "
    "Select at most 8 statements."
)


# ==========================================
# VALIDATE SELECTED STATEMENT IDS
# ==========================================

def validate_selected_ids(
    response,
    statement_count,
    max_selections=8
):

    if not isinstance(response, str):
        return None

    try:
        selected_ids = json.loads(response)

    except (json.JSONDecodeError, TypeError):
        return None

    if not isinstance(selected_ids, list):
        return None

    if not selected_ids:
        return None

    if len(selected_ids) > max_selections:
        return None

    for statement_id in selected_ids:

        if type(statement_id) is not int:
            return None

        if not 1 <= statement_id <= statement_count:
            return None

    if len(selected_ids) != len(set(selected_ids)):
        return None

    return selected_ids


# ==========================================
# LLM STATEMENT SELECTION
# ==========================================

def select_approved_statements(
    question,
    approved_statements
):

    if not isinstance(question, str) or not question.strip():
        raise ValueError("Question cannot be empty.")

    if not isinstance(approved_statements, (list, tuple)):
        raise ValueError(
            "Approved statements must be a list or tuple."
        )

    if not all(
        isinstance(item, str) and item.strip()
        for item in approved_statements
    ):
        raise ValueError("Invalid approved statement.")

    if not approved_statements:

        return {
            "success": False,
            "selected_ids": [],
            "selected_statements": [],
            "error": "No approved statements available."
        }

    numbered_statements = "\n".join(
        f"{index}. {statement}"
        for index, statement in enumerate(
            approved_statements,
            start=1
        )
    )

    user_message = (
        "APPROVED STATEMENTS:\n"
        f"{numbered_statements}\n\n"
        "CUSTOMER QUESTION:\n"
        f"{question}\n\n"
        "Return only the JSON array of selected IDs."
    )

    llm_result = generate_ai_response(
        user_message=user_message,
        system_prompt=SELECTION_SYSTEM_PROMPT
    )

    if not llm_result.get("success", False):

        return {
            "success": False,
            "selected_ids": [],
            "selected_statements": [],
            "error": llm_result.get("error"),
            "error_code": llm_result.get("error_code")
        }

    selected_ids = validate_selected_ids(
        response=llm_result.get("response"),
        statement_count=len(approved_statements)
    )

    if selected_ids is None:

        return {
            "success": False,
            "selected_ids": [],
            "selected_statements": [],
            "error": "Invalid statement selection."
        }

    selected_statements = [
        approved_statements[statement_id - 1]
        for statement_id in selected_ids
    ]

    return {
        "success": True,
        "selected_ids": selected_ids,
        "selected_statements": selected_statements,
        "error": None,
        "llm_metrics": {
            "response_time": llm_result.get(
                "response_time"
            ),
            "prompt_tokens": llm_result.get(
                "prompt_tokens"
            ),
            "generated_tokens": llm_result.get(
                "generated_tokens"
            )
        }
    }