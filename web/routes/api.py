from flask import Blueprint, jsonify, request, current_app
from web.services.database_service import (
    get_latest_reading,
    get_recent_readings,
    get_machine_summary
)
from flask import request, jsonify, current_app

from web.extensions import limiter

from web.services.authorization_service import (
    permission_required
)
from web.extensions import limiter
from web.services.ml_service import get_machine_prediction
from web.services.authorization_service import (
    permission_required
)

from flask import Response

from web.services.analytics_service import (
    get_analytics,
    export_analytics_csv
)

api_bp = Blueprint(
    "api",
    __name__,
    url_prefix="/api"
)


@api_bp.post("/predict")
@permission_required("monitoring.view")
def predict():

    if not request.is_json:
        return jsonify({
            "success": False,
            "error": "Request must contain JSON data."
        }), 415

    machine_data = request.get_json(silent=True)

    if machine_data is None:
        return jsonify({
            "success": False,
            "error": "Invalid JSON data."
        }), 400

    try:

        result = get_machine_prediction(machine_data)

        return jsonify(result), 200

    except ValueError as error:

        return jsonify({
            "success": False,
            "error": str(error)
        }), 400

    except Exception:

        current_app.logger.exception(
            "Machine prediction failed."
        )

        return jsonify({
            "success": False,
            "error": "Prediction could not be completed."
        }), 500
    # ==========================================
# MACHINE DATABASE ENDPOINTS
# ==========================================

@api_bp.get("/machines/<machine_id>/latest")
@permission_required("monitoring.view")
def machine_latest(machine_id):

    try:

        reading = get_latest_reading(machine_id)

        if reading is None:
            return jsonify({
                "success": False,
                "error": "No machine readings found."
            }), 404

        return jsonify({
            "success": True,
            "data": reading
        }), 200

    except Exception:

        current_app.logger.exception(
            "Latest reading retrieval failed."
        )

        return jsonify({
            "success": False,
            "error": "Could not retrieve machine reading."
        }), 500


@api_bp.get("/machines/<machine_id>/history")
@permission_required("analytics.view")
def machine_history(machine_id):

    try:

        raw_limit = request.args.get("limit", "20")

        try:
            limit = int(raw_limit)

        except ValueError:
            return jsonify({
                "success": False,
                "error": "Limit must be an integer."
            }), 400

        if not 1 <= limit <= 1000:
            return jsonify({
                "success": False,
                "error": "Limit must be between 1 and 1000."
            }), 400

        readings = get_recent_readings(
            machine_id=machine_id,
            limit=limit
        )

        return jsonify({
            "success": True,
            "machine_id": machine_id,
            "count": len(readings),
            "data": readings
        }), 200

    except Exception:

        current_app.logger.exception(
            "Machine history retrieval failed."
        )

        return jsonify({
            "success": False,
            "error": "Could not retrieve machine history."
        }), 500


@api_bp.get("/machines/<machine_id>/summary")
@permission_required("analytics.view")
def machine_summary(machine_id):

    try:

        summary = get_machine_summary(machine_id)

        return jsonify({
            "success": True,
            "data": summary
        }), 200

    except Exception:

        current_app.logger.exception(
            "Machine summary retrieval failed."
        )

        return jsonify({
            "success": False,
            "error": "Could not retrieve machine summary."
        }), 500

    # ==========================================
# HISTORICAL ANALYTICS API
# ==========================================

@api_bp.get("/machines/<machine_id>/analytics")
@permission_required("analytics.view")
def machine_analytics(machine_id):

    try:

        result = get_analytics(
            machine_id=machine_id,
            start=request.args.get("start", ""),
            end=request.args.get("end", ""),
            dataset=request.args.get("dataset", "all"),
            metric=request.args.get(
                "metric", "air_temperature"
            )
        )

        response = jsonify({
            "success": True,
            "data": result
        })

        response.headers["Cache-Control"] = "no-store"

        return response, 200

    except ValueError:

        return jsonify({
            "success": False,
            "error": "Invalid analytics filters or data."
        }), 400

    except Exception:

        current_app.logger.exception(
            "Historical analytics failed."
        )

        return jsonify({
            "success": False,
            "error": "Unable to load analytics."
        }), 500


# ==========================================
# CSV REPORT EXPORT API
# ==========================================

@api_bp.get("/machines/<machine_id>/analytics/export")
@permission_required("reports.export")
def machine_analytics_export(machine_id):

    try:

        content = export_analytics_csv(
            machine_id=machine_id,
            start=request.args.get("start", ""),
            end=request.args.get("end", ""),
            dataset=request.args.get("dataset", "all")
        )

        return Response(
            content,
            content_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": (
                    'attachment; filename="predictx_history.csv"'
                ),
                "Cache-Control": "no-store"
            }
        )

    except ValueError:

        return jsonify({
            "success": False,
            "error": "Invalid report filters or data."
        }), 400

    except Exception:

        current_app.logger.exception(
            "Report export failed."
        )

        return jsonify({
            "success": False,
            "error": "Report could not be generated."
        }), 500

# ==========================================
# PREDICTX GEMINI AI ASSISTANT
# ==========================================

@api_bp.post("/assistant/ask", endpoint="assistant_ask")
@permission_required("assistant.use")
@limiter.limit("6 per minute")
def assistant_ask():

    payload = request.get_json(silent=True)

    if not isinstance(payload, dict):
        return jsonify({
            "success": False,
            "message": "Invalid request."
        }), 400

    question = payload.get("question")

    if (
        not isinstance(question, str)
        or not question.strip()
        or len(question) > 1000
    ):
        return jsonify({
            "success": False,
            "message": "Enter a valid question."
        }), 400

    history = payload.get("history", [])

    if not isinstance(history, list):
        return jsonify({
            "success": False,
            "message": "Invalid conversation history."
        }), 400

    history = [
        {
            "role": item["role"],
            "content": item["content"][:300]
        }
        for item in history[-6:]
        if isinstance(item, dict)
        and item.get("role") in ("user", "assistant")
        and isinstance(item.get("content"), str)
    ]

    try:

        from src.assistant.assistant_engine import ask_assistant

        result = ask_assistant(
            question=question.strip(),
            machine_id="MACHINE-001",
            conversation_history=history
        )

        return jsonify({
            "success": result.get("success", False),
            "response": result.get("response"),
            "fallback_used": result.get("fallback_used", False)
        })

    except Exception:

        current_app.logger.exception(
            "PredictX assistant request failed."
        )

        return jsonify({
            "success": False,
            "message": "AI assistant is temporarily unavailable."
        }), 503