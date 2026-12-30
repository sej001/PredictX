from pprint import pprint

from src.assistant.context_engine import (
    get_recent_alert_context
)


def main():

    context = get_recent_alert_context(
        machine_id="MACHINE-001",
        limit=3
    )

    print("=" * 60)
    print("RECENT ALERT CONTEXT DEBUG")
    print("=" * 60)

    pprint(context)

    if not context.get("available", False):
        return

    print("\nMAIN CONTEXT KEYS:")
    pprint(list(context.keys()))

    print("\nALERT SUMMARY KEYS:")
    pprint(list(context["alert_summary"].keys()))

    if context.get("recent_alerts"):

        print("\nINDIVIDUAL ALERT KEYS:")
        pprint(
            list(context["recent_alerts"][0].keys())
        )


if __name__ == "__main__":
    main()