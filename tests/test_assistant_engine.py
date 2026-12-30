from pprint import pprint

from src.assistant.assistant_engine import (
    ask_assistant
)


def main():

    test_cases = [

        {
            "question": "Why was reading #46 flagged?",
            "machine_id": "MACHINE-001"
        },

        {
            "question": "What is the current machine status?",
            "machine_id": "MACHINE-001"
        },

        {
            "question": (
                "Give me the current machine status, "
                "machine health summary, recent alerts, "
                "historical trends, local SHAP explanation "
                "and global SHAP feature importance."
            ),
            "machine_id": "MACHINE-001"
        },

        {
            "question": "What is the current machine status?",
            "machine_id": "MACHINE-999"
        },

        {
            "question": "",
            "machine_id": "MACHINE-001"
        }
    ]

    print("=" * 60)
    print("PREDICTX ASSISTANT ENGINE TEST")
    print("=" * 60)

    for index, test in enumerate(
        test_cases,
        start=1
    ):

        print("\n" + "=" * 60)
        print(f"TEST {index}")
        print("=" * 60)

        print("Question:", test["question"])
        print("Machine:", test["machine_id"])

        result = ask_assistant(
            question=test["question"],
            machine_id=test["machine_id"]
        )

        pprint(result, sort_dicts=False)


if __name__ == "__main__":
    main()