from pprint import pprint

from src.assistant.context_engine import (
    prepare_ai_context
)

from src.assistant.statement_engine import (
    generate_approved_statements
)

from src.assistant.selection_engine import (
    select_approved_statements
)


def main():

    questions = [

        "What is the current machine status?",

        "Why was reading #46 flagged?",

        "What is the overall machine health?",

        "What are the recent machine alerts?",

        "Which sensor has the strongest correlation "
        "with the failure score?",

        "What is the most important global SHAP feature?",

        (
            "Give me the latest machine status "
            "and explain reading #46."
        ),

        (
            "Give me the current machine status, "
            "machine health summary, recent alerts, "
            "historical trends, local SHAP explanation "
            "and global SHAP feature importance."
        )
    ]

    print("=" * 60)
    print("PREDICTX LLM STATEMENT SELECTION TEST")
    print("=" * 60)

    successful = 0
    unsuccessful = 0

    for index, question in enumerate(
        questions,
        start=1
    ):

        print("\n" + "=" * 60)
        print(f"TEST {index}")
        print("=" * 60)

        print("Question:", question)

        # Prepare machine context

        context = prepare_ai_context(
            question=question,
            machine_id="MACHINE-001"
        )

        # Generate approved statements

        statements = generate_approved_statements(
            context
        )

        print("Contexts:", context["context_types"])

        print(
            "Available statements:",
            len(statements)
        )

        # Ask LLM to select relevant statements

        result = select_approved_statements(
            question=question,
            approved_statements=statements
        )

        print("\nSELECTION RESULT:")

        pprint(result, sort_dicts=False)

        if result["success"]:

            successful += 1

            print("\nSELECTED STATEMENTS:\n")

            for statement_id, statement in zip(
                result["selected_ids"],
                result["selected_statements"]
            ):

                print(f"[{statement_id}] {statement}")

        else:

            unsuccessful += 1

            print("\nSelection unsuccessful.")

            print("Reason:", result.get("error"))

    print("\n" + "=" * 60)
    print("SELECTION TEST SUMMARY")
    print("=" * 60)

    print("Total requests:", len(questions))
    print("Successful selections:", successful)
    print("Unsuccessful selections:", unsuccessful)


if __name__ == "__main__":
    main()