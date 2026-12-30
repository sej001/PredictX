# ==========================================
# PREDICTX ROLE-BASED ACCESS CONTROL
# ==========================================

ROLE_ADMIN = "admin"
ROLE_WORKER = "worker"

VALID_ROLES = frozenset({
    ROLE_ADMIN,
    ROLE_WORKER
})


# ==========================================
# SHARED OPERATIONAL PERMISSIONS
# ==========================================

WORKER_PERMISSIONS = frozenset({

    "dashboard.view",

    "monitoring.view",
    "monitoring.start",
    "monitoring.stop",

    "alerts.view",

    "analytics.view",

    "explainability.view",

    "assistant.use",

    "reports.export",

    "profile.view",
    "profile.update",

    "password.change_own",

    "preferences.update"

})


# ==========================================
# ADMINISTRATOR-ONLY PERMISSIONS
# ==========================================

ADMIN_ONLY_PERMISSIONS = frozenset({

    "monitoring.configure",

    "users.view",
    "users.create",
    "users.update",
    "users.disable",
    "users.enable",
    "users.reset_password",
    "users.revoke_sessions",

    "audit.view",

    "settings.view",
    "settings.update",

    "datasets.view",
    "datasets.upload",
    "datasets.activate",
    "datasets.delete",

})

# ==========================================
# ROLE PERMISSION MAPPING
# ==========================================

ROLE_PERMISSIONS = {

    ROLE_WORKER: WORKER_PERMISSIONS,

    ROLE_ADMIN: (
        WORKER_PERMISSIONS |
        ADMIN_ONLY_PERMISSIONS
    )

}


# ==========================================
# PERMISSION HELPERS
# ==========================================

def get_role_permissions(role):

    if not isinstance(role, str):
        return frozenset()

    return ROLE_PERMISSIONS.get(
        role,
        frozenset()
    )


def has_permission(role, permission):

    if not isinstance(permission, str):
        return False

    return permission in get_role_permissions(role)


def is_valid_role(role):

    return (
        isinstance(role, str)
        and role in VALID_ROLES
    )