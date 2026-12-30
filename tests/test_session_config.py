from web import create_app
from web.extensions import login_manager


app = create_app()


print("=" * 55)
print("PredictX - Session Security Configuration")
print("=" * 55)

keys = [
    "SESSION_COOKIE_NAME",
    "SESSION_COOKIE_HTTPONLY",
    "SESSION_COOKIE_SAMESITE",
    "SESSION_COOKIE_SECURE",
    "PERMANENT_SESSION_LIFETIME",
    "SESSION_REFRESH_EACH_REQUEST",
    "WTF_CSRF_TIME_LIMIT",
    "SESSION_IDLE_TIMEOUT",
    "SESSION_ABSOLUTE_TIMEOUT"
]

for key in keys:
    print(f"{key}: {app.config[key]}")

print(
    "SESSION_PROTECTION:",
    login_manager.session_protection
)

print("=" * 55) 