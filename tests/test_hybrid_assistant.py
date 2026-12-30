from pprint import pprint

from src.assistant.assistant_engine import (
    ask_assistant
)


def main():

    test_cases = [

        (
            "What is the current machine status?",
            "MACHINE-001"
        ),

        (
            "Why was reading #46 flagged?",
            "MACHINE-001"
        ),

        (
            "Give me the latest machine status "
            "and explain reading #46.",
            "MACHINE-001"
        ),

        (
            "Which sensor has the strongest "
            "correlation with the failure score?",
            "MACHINE-001"
        ),

        (
            "What is the most important "
            "global SHAP feature?",
            "MACHINE-001"
        ),

        (
            "Give me the current machine status, "
            "machine health summary, recent alerts, "
            "historical trends, local SHAP explanation "
            "and global SHAP feature importance.",
            "MACHINE-001"
        ),

        (
            "What is the current machine status?",
            "MACHINE-999"
        ),

        (
            "",
            "MACHINE-001"
        )
    ]

    print("=" * 60)
    print("PREDICTX HYBRID ASSISTANT TEST")
    print("=" * 60)

    for index, (question, machine_id) in enumerate(
        test_cases,
        start=1
    ):

        print("\n" + "=" * 60)
        print(f"TEST {index}")
        print("=" * 60)

        print("Question:", question)
        print("Machine:", machine_id)

        result = ask_assistant(
            question=question,
            machine_id=machine_id
        )

        print("\nASSISTANT RESPONSE:\n")

        print(result["response"])

        print("\nRESPONSE METADATA:\n")

        metadata = {
            key: value
            for key, value in result.items()
            if key != "response"
        }

        pprint(metadata, sort_dicts=False)


if __name__ == "__main__":
    main()