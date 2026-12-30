from src.assistant.context_engine import (
    prepare_ai_context
)

from src.assistant.context_formatter import (
    format_ai_context
)


def main():

    questions = [
    "Why was reading #46 flagged?",
    "What is the current machine status?",
    "What is the overall machine health?",
    "What are the recent machine alerts?",
    "What are the historical machine trends?",
    "What is the global SHAP feature importance?"
]
    for question in questions:

        print("\n" + "=" * 60)
        print("QUESTION:", question)
        print("=" * 60)

        context = prepare_ai_context(
            question=question,
            machine_id="MACHINE-001"
        )

        result = format_ai_context(context)

        print("Selected contexts:", context["context_types"])

        print("\nFORMATTED CONTEXT:\n")
        print(result["formatted_text"])

        if result["available"]:

            original = result["original_characters"]
            formatted = result["formatted_characters"]

            print("\nOriginal characters:", original)
            print("Formatted characters:", formatted)

            if original > 0:

                reduction = (
                    (original - formatted) / original
                ) * 100

                print(f"Context reduction: {reduction:.2f}%")

        else:
            print("Context unavailable.")


if __name__ == "__main__":
    main()