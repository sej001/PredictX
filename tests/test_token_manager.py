from pprint import pprint

from src.assistant.context_engine import (
    prepare_ai_context
)

from src.assistant.context_formatter import (
    format_ai_context
)

from src.assistant.token_manager import (
    analyze_context_budget
)


def main():

    questions = [
        "Why was reading #46 flagged?",

        "What is the current machine status?",

        "What are the historical machine trends?",

        (
            "Give me the current machine status, "
            "machine health summary, recent alerts, "
            "historical trends, local SHAP explanation "
            "and global SHAP feature importance."
        )
    ]

    print("=" * 60)
    print("PREDICTX TOKEN BUDGET TEST")
    print("=" * 60)

    for index, question in enumerate(
        questions,
        start=1
    ):

        print("\n" + "=" * 60)
        print(f"TEST {index}")
        print("=" * 60)

        print("Question:", question)

        context = prepare_ai_context(
            question=question,
            machine_id="MACHINE-001"
        )

        formatted = format_ai_context(context)

        if not formatted["available"]:

            print("Context unavailable.")
            continue

        budget = analyze_context_budget(
            formatted["formatted_text"]
        )

        pprint(budget, sort_dicts=False)


if __name__ == "__main__":
    main()