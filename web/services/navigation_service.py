from config.navigation import NAVIGATION_GROUPS
from config.permissions import get_role_permissions

from web.services.authorization_service import (
    get_current_user_permissions
)


# ==========================================
# FILTER NAVIGATION BY PERMISSIONS
# ==========================================

def filter_navigation(permissions):

    navigation = []

    for group in NAVIGATION_GROUPS:

        allowed_items = []

        for item in group["items"]:

            if item["permission"] in permissions:

                allowed_items.append(item.copy())

        if allowed_items:

            navigation.append({
                "id": group["id"],
                "label": group["label"],
                "items": allowed_items
            })

    return navigation


# ==========================================
# ROLE-BASED NAVIGATION
# ==========================================

def get_navigation_for_role(role):

    permissions = get_role_permissions(role)

    return filter_navigation(permissions)


# ==========================================
# CURRENT USER NAVIGATION
# ==========================================

def get_current_user_navigation():

    permissions = get_current_user_permissions()

    return filter_navigation(permissions)