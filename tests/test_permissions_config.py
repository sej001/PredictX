from config.permissions import (
    ROLE_ADMIN,
    ROLE_WORKER,
    get_role_permissions,
    has_permission
)


def main():

    print("=" * 55)
    print("PredictX - RBAC Permission Configuration")
    print("=" * 55)

    for role in [ROLE_ADMIN, ROLE_WORKER]:

        permissions = get_role_permissions(role)

        print(f"\nRole: {role.upper()}")
        print(f"Total permissions: {len(permissions)}")

        for permission in sorted(permissions):
            print(f"  - {permission}")

    print("\n" + "=" * 55)
    print("PERMISSION VERIFICATION")
    print("=" * 55)

    checks = [

        (
            "Admin can start monitoring",
            has_permission("admin", "monitoring.start")
        ),

        (
            "Worker can start monitoring",
            has_permission("worker", "monitoring.start")
        ),

        (
            "Worker can stop monitoring",
            has_permission("worker", "monitoring.stop")
        ),

        (
            "Worker cannot configure monitoring",
            not has_permission(
                "worker", "monitoring.configure"
            )
        ),

        (
            "Worker cannot create users",
            not has_permission("worker", "users.create")
        ),

        (
            "Admin can create users",
            has_permission("admin", "users.create")
        ),

        (
            "Unknown role denied",
            not has_permission("unknown", "dashboard.view")
        ),

        (
            "Unknown permission denied",
            not has_permission("admin", "unknown.permission")
        )

    ]

    for description, result in checks:

        status = "PASS" if result else "FAIL"

        print(f"{status}: {description}")

    passed = sum(result for _, result in checks)

    print("=" * 55)
    print(f"Results: {passed}/{len(checks)} passed")
    print("=" * 55)

    if passed != len(checks):
        raise SystemExit(1)


if __name__ == "__main__":
    main()