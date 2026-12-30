from pprint import pprint

from src.assistant.context_engine import (
    get_global_shap_context
)


def main():

    context = get_global_shap_context(
        sample_size=1000
    )

    print("=" * 60)
    print("GLOBAL SHAP CONTEXT DEBUG")
    print("=" * 60)

    pprint(context, sort_dicts=False)

    if not context.get("available", False):
        return

    print("\nMAIN CONTEXT KEYS:")
    pprint(list(context.keys()))

    if context.get("feature_importance"):

        print("\nFEATURE IMPORTANCE ITEM KEYS:")

        pprint(
            list(
                context["feature_importance"][0].keys()
            )
        )

    print("\nMOST IMPORTANT FEATURE:")

    pprint(
        context.get("most_important_feature")
    )


if __name__ == "__main__":
    main()