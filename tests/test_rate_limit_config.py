from web import create_app
from web.extensions import limiter


app = create_app()


print("=" * 55)
print("PredictX - Rate Limiting Configuration")
print("=" * 55)

print(
    "Rate limiter initialized:",
    "limiter" in app.extensions
)

print("Rate limiter enabled:", limiter.enabled)

print(
    "Storage backend:",
    type(limiter.storage).__name__
)

print("=" * 55)