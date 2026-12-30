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

        "What is the global SHAP feature importance?",

        (
            "Give me the current machine status, "
            "machine health summary, recent alerts, "
            "historical trends, local SHAP explanation "
            "and global SHAP feature importance."
        )
    ]

    print("=" * 60)
    print("PREDICTX CONTEXT SIZE ANALYSIS")
    print("=" * 60)

    for index, question in enumerate(questions, start=1):

        context = prepare_ai_context(
            question=question,
            machine_id="MACHINE-001"
        )

        result = format_ai_context(context)

        if not result["available"]:
            print("Context unavailable.")
            continue

        formatted_text = result["formatted_text"]

        characters = len(formatted_text)

        byte_count = len(
            formatted_text.encode("utf-8")
        )

        word_count = len(
            formatted_text.split()
        )

        estimated_tokens = (characters + 3) // 4

        print("\n" + "-" * 60)

        print(f"Test {index}")
        print("Question:", question)
        print("Contexts:", context["context_types"])

        print("Characters:", characters)
        print("UTF-8 bytes:", byte_count)
        print("Words:", word_count)

        print(
            "Rough estimated tokens:",
            estimated_tokens
        )

        print(
            "Estimated context budget usage:",
            f"{estimated_tokens / 2560 * 100:.2f}%"
        )


if __name__ == "__main__":
    main()