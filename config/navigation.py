NAVIGATION_GROUPS = [
    {
        "id": "workspace",
        "label": "Workspace",
        "items": [
            {
                "id": "overview",
                "label": "Overview",
                "icon": "bi-grid-1x2",
                "endpoint": "auth.dashboard",
                "permission": "dashboard.view"
            },
            {
                "id": "live_monitoring",
                "label": "Live Monitoring",
                "icon": "bi-activity",
                "endpoint": "dashboard.live_monitoring",
                "permission": "monitoring.view"
            },
            {
                "id": "control_center",
                "label": "Control Center",
                "icon": "bi-sliders",
                "endpoint": "dashboard.control_center",
                "permission": "monitoring.start"
            },
            {
                "id": "alert_center",
                "label": "Alert Center",
                "icon": "bi-bell",
                "endpoint": "dashboard.alert_center",
                "permission": "alerts.view"
            },
            {
                "id": "historical_analytics",
                "label": "Historical Analytics",
                "icon": "bi-bar-chart",
                "endpoint": "dashboard.historical_analytics",
                "permission": "analytics.view"
            },
            {
                "id": "ai_explainability",
                "label": "AI Explainability",
                "icon": "bi-cpu",
                "endpoint": "dashboard.ai_explainability",
                "permission": "explainability.view"
            }
        ]
    },
    {
        "id": "administration",
        "label": "Administration",
        "items": [
            {
            "id": "user_management",
            "label": "User Management",
            "icon": "bi-people",
            "endpoint": "dashboard.user_management",
            "permission": "users.view"
        },
        {
            "id": "dataset_management",
            "label": "Dataset Management",
            "icon": "bi-database",
            "endpoint": "dashboard.dataset_management",
            "permission": "datasets.view"
        },
        {
            "id": "activity_logs",
            "label": "Activity Logs",
            "icon": "bi-clipboard-data",
            "endpoint": "dashboard.activity_logs",
            "permission": "audit.view"
        },
        {
            "id": "system_settings",
            "label": "System Settings",
            "icon": "bi-gear-wide-connected",
            "endpoint": "dashboard.system_settings",
            "permission": "settings.view"
        }
    ]
},
    {
        "id": "account",
        "label": "Account",
        "items": [
            {
                "id": "personal_settings",
                "label": "Personal Settings",
                "icon": "bi-person-gear",
                "endpoint": "dashboard.personal_settings",
                "permission": "profile.view"
            }
        ]
    }
]