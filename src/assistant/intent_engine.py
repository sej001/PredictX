import json

from src.assistant.llm_client import (
    generate_ai_response
)


VALID_INTENTS = {
    "greeting",
    "general_conversation",
    "latest",
    "health",
    "alerts",
    "historical",
    "local_shap",
    "global_shap",
    "follow_up",
    "unsupported"
}


INTENT_SYSTEM_PROMPT = """
You classify customer questions for PredictX AI,
an industrial predictive maintenance assistant.

Identify the customer's actual intent.

Available intents:

greeting: greetings and introductions.
general_conversation: thanks, casual conversation,
or questions about the assistant's capabilities.
latest: current machine status and readings.
health: overall machine health statistics.
alerts: warnings, anomalies and failure alerts.
historical: trends, comparisons and correlations.
local_shap: explanation of a specific prediction.
global_shap: overall model feature importance.
follow_up: questions referring to previous answers.
unsupported: unrelated requests.

Select multiple intents when necessary.

Extract a reading ID only if explicitly mentioned.
Otherwise use null.

Return only valid JSON in this format:

{
    "intents": ["latest"],
    "reading_id": null
}

Do not answer the customer's question.
Do not invent reading IDs.
""".strip()


def detect_intent(question):

    if not isinstance(question, str) or not question.strip():

        return {
            "success": False,
            "intents": [],
            "reading_id": None,
            "error": "Invalid question."
        }

    result = generate_ai_response(
        user_message=question.strip(),
        system_prompt=INTENT_SYSTEM_PROMPT
    )

    if not result.get("success", False):

        return {
            "success": False,
            "intents": [],
            "reading_id": None,
            "error": result.get("error")
        }

    try:

        data = json.loads(result["response"])

        if not isinstance(data, dict):
            raise ValueError("Invalid response format.")

        intents = data.get("intents")
        reading_id = data.get("reading_id")

        if not isinstance(intents, list) or not intents:
            raise ValueError("Missing intents.")

        if not all(
            isinstance(intent, str)
            and intent in VALID_INTENTS
            for intent in intents
        ):
            raise ValueError("Unknown intent.")

        if reading_id is not None:

            if type(reading_id) is not int or reading_id <= 0:
                raise ValueError("Invalid reading ID.")

        return {
            "success": True,
            "intents": list(dict.fromkeys(intents)),
            "reading_id": reading_id,
            "error": None
        }

    except (ValueError, TypeError, KeyError):

        return {
            "success": False,
            "intents": [],
            "reading_id": None,
            "error": "Invalid AI intent response."
        }