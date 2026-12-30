from web.services.navigation_service import (
    get_navigation_for_role
)


def main():

    print("=" * 55)
    print("PredictX - Role-Based Navigation")
    print("=" * 55)

    for role in ["admin", "worker", "unknown"]:

        navigation = get_navigation_for_role(role)

        print(f"\nROLE: {role.upper()}")
        print("-" * 55)

        total_items = 0

        for group in navigation:

            print(f"\n{group['label'].upper()}")

            for item in group["items"]:

                print(f"  - {item['label']}")

                total_items += 1

        print(f"\nTotal navigation items: {total_items}")

    print("\n" + "=" * 55)
    print("Navigation verification completed!")
    print("=" * 55)


if __name__ == "__main__":

    main()