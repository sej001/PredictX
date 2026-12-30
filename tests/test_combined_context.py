from src.assistant.context_engine import (
    prepare_ai_context
)

from src.assistant.context_formatter import (
    format_ai_context
)


def main():

    test_cases = [
        {
            "question": (
                "What is the current machine status "
                "and recent alerts?"
            ),
            "expected": ["latest", "alerts"]
        },
        {
            "question": (
                "What is the machine health summary "
                "and historical trends?"
            ),
            "expected": ["health", "historical"]
        },
        {
            "question": (
                "Why was reading #46 flagged "
                "and what is the global SHAP feature importance?"
            ),
            "expected": ["local_shap", "global_shap"]
        },
        {
            "question": (
                "Give me the current machine status, "
                "machine health summary, recent alerts, "
                "historical trends, local SHAP explanation "
                "and global SHAP feature importance."
            ),
            "expected": [
                "latest",
                "health",
                "alerts",
                "historical",
                "local_shap",
                "global_shap"
            ]
        }
    ]

    passed = 0

    for index, case in enumerate(test_cases, start=1):

        print("\n" + "=" * 60)
        print(f"COMBINED CONTEXT TEST {index}")
        print("=" * 60)

        print("Question:", case["question"])

        context = prepare_ai_context(
            question=case["question"],
            machine_id="MACHINE-001"
        )

        result = format_ai_context(context)

        selected = context["context_types"]

        print("\nExpected contexts:", case["expected"])
        print("Selected contexts:", selected)

        routing_passed = (
            set(selected) == set(case["expected"])
        )

        print("Routing passed:", routing_passed)

        print("\nContext available:", result["available"])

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

        test_passed = (
            routing_passed
            and result["available"]
            and bool(result["formatted_text"].strip())
        )

        if test_passed:
            passed += 1

        print(
            "\nTest result:",
            "PASSED" if test_passed else "FAILED"
        )

    print("\n" + "=" * 60)
    print("COMBINED CONTEXT TEST SUMMARY")
    print("=" * 60)

    print("Total tests:", len(test_cases))
    print("Passed:", passed)
    print("Failed:", len(test_cases) - passed)


if __name__ == "__main__":
    main()
    