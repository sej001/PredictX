from src.assistant.context_engine import (
    prepare_ai_context
)

from src.assistant.statement_engine import (
    generate_approved_statements
)


def main():

    questions = [

        "What is the current machine status?",

        "Why was reading #46 flagged?",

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
    print("PREDICTX APPROVED STATEMENT ENGINE")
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

        statements = generate_approved_statements(
            context
        )

        print("Contexts:", context["context_types"])

        print("Total approved statements:",
              len(statements))

        print("\nAPPROVED STATEMENTS:\n")

        for number, statement in enumerate(
            statements,
            start=1
        ):

            print(f"{number}. {statement}")


if __name__ == "__main__":
    main()  