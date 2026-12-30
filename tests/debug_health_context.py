from pprint import pprint

from src.assistant.context_engine import (
    get_machine_health_context
)


def main():

    context = get_machine_health_context(
        machine_id="MACHINE-001"
    )

    print("=" * 60)
    print("MACHINE HEALTH CONTEXT DEBUG")
    print("=" * 60)

    pprint(context)

    print("\nREADING SUMMARY KEYS:")

    pprint(
        list(context["reading_summary"].keys())
    )

    print("\nFAILURE SCORE SUMMARY KEYS:")

    pprint(
        list(context["failure_score_summary"].keys())
    )


if __name__ == "__main__":
    main()