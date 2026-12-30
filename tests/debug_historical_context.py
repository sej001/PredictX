from pprint import pprint

from src.assistant.context_engine import (
    get_historical_analytics_context
)


def main():

    context = get_historical_analytics_context(
        machine_id="MACHINE-001",
        daily_limit=3,
        correlation_limit=3
    )

    print("=" * 60)
    print("HISTORICAL ANALYTICS CONTEXT DEBUG")
    print("=" * 60)

    pprint(context, sort_dicts=False)

    if not context.get("available", False):
        return

    print("\nMAIN CONTEXT KEYS:")
    pprint(list(context.keys()))

    print("\nNESTED CONTEXT STRUCTURE:")

    for key, value in context.items():

        if isinstance(value, dict):

            print(f"\n{key}:")
            pprint(list(value.keys()))

        elif isinstance(value, list):

            print(f"\n{key}:")

            print("Total items:", len(value))

            if value and isinstance(value[0], dict):

                print("Item keys:")
                pprint(list(value[0].keys()))


if __name__ == "__main__":
    main()