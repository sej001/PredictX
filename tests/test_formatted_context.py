import json

from src.assistant.context_engine import (
    prepare_ai_context
)

from src.assistant.llm_client import (
    generate_ai_response
)


# Prepare actual machine context

question = "Why was reading #46 flagged?"

context = prepare_ai_context(
    question=question,
    machine_id="MACHINE-001"
)

data = json.loads(context["context_text"])

shap_context = data["contexts"]["local_shap"]

if not shap_context["available"]:
    raise RuntimeError("SHAP context unavailable.")


# Extract prediction information

prediction = shap_context["recomputed_prediction"]

factors = [
    item
    for item in shap_context["feature_contributions"]
    if item["impact"] == "increases_risk"
]

factors.sort(
    key=lambda item: item["shap_value"],
    reverse=True
)


# Convert JSON into readable facts

formatted_context = f"""
Machine ID: {shap_context["machine_id"]}
Reading ID: {shap_context["reading_id"]}
Failure risk score: {prediction["failure_score_percent"]}%
Failure threshold: {prediction["failure_threshold_percent"]}%
Failure flagged: {prediction["failure_detected"]}
Anomaly detected: {prediction["anomaly_detected"]}
Data source: {shap_context["data_source"]}

Strongest risk-increasing model factors:
"""

for factor in factors[:2]:

    feature = factor["feature"].split("__")[-1]

    formatted_context += (
        f"\n- {feature}: "
        f"{factor['feature_value']}"
        f" | SHAP contribution: "
        f"{factor['shap_value']}"
    )

# Explicit prediction interpretation

formatted_context += (
    "\n\nPrediction interpretation:\n"
    f"The model's failure risk score is "
    f"{prediction['failure_score_percent']}%.\n"
    f"The model's classification threshold is "
    f"{prediction['failure_threshold_percent']}%.\n"
    "The threshold applies only to the model score, "
    "not to individual sensor readings.\n"
    "SHAP factors explain model behavior, "
    "not confirmed physical causes.\n"
    "The failure score is not a calibrated "
    "probability of failure."
)

# Display formatted context

print("=" * 60)
print("FORMATTED MACHINE CONTEXT")
print("=" * 60)

print(formatted_context)

print(
    "\nOriginal characters:",
    context["context_characters"]
)

print(
    "Formatted characters:",
    len(formatted_context)
)


# System instructions

system_prompt = """
Explain the supplied machine facts accurately.

Use this answer structure:

1. State the reading ID, failure risk score
   and classification threshold.

2. Explain both risk-increasing factors
   with their sensor values and units.

3. State the failure and anomaly status.

4. Mention that the data is simulated.

The classification threshold applies to
the model score, not sensor values.

SHAP explains model behavior, not physical causes.

Never invent information.
Return only the final answer.
"""


# Generate response

result = generate_ai_response(
    user_message=(
        f"Question: {question}\n\n"
        f"Machine facts:\n{formatted_context}"
    ),
    system_prompt=system_prompt
)


print("\n" + "=" * 60)
print("AI RESPONSE")
print("=" * 60)

print(result.get("response"))

print("\n" + "=" * 60)
print("PERFORMANCE METRICS")
print("=" * 60)

for key, value in result.items():

    if key != "response":
        print(f"{key}: {value}")