import sqlite3

from flask import (
    Blueprint,
    current_app,
    jsonify,
    request
)
from src.datasets.model_deployment import ModelDeployment
from flask_wtf.csrf import CSRFError

from werkzeug.exceptions import (
    RequestEntityTooLarge
)

from src.datasets.dataset_registry import (
    DatasetRegistry,
    DatasetRegistryError,
    DatasetNotFoundError,
    DEFAULT_DB_PATH,
    DEFAULT_DATASET_PATH
)

from src.datasets.dataset_validator import (
    DatasetValidationError,
    MAX_CSV_BYTES
)

from src.datasets.training_service import TrainingService

from web.services.authorization_service import (
    permission_required
)


# ==========================================
# DATASET BLUEPRINT
# ==========================================

datasets_bp = Blueprint(

    "datasets",

    __name__,

    url_prefix="/api/admin/datasets"

)


# ==========================================
# GET DATASET REGISTRY
# ==========================================

def get_registry():

    return DatasetRegistry(

        db_path=current_app.config.get(
            "DATASET_DB_PATH",
            DEFAULT_DB_PATH
        ),

        builtin_path=current_app.config.get(
            "DATASET_BUILTIN_PATH",
            DEFAULT_DATASET_PATH
        )

    )


# ==========================================
# STANDARD API RESPONSES
# ==========================================

def success(
    data=None,
    message=None,
    status=200
):

    return jsonify({

        "success": True,

        "data": data,

        "message": message

    }), status


def failure(
    message,
    code,
    status=400
):

    return jsonify({

        "success": False,

        "error": code,

        "message": message

    }), status


# ==========================================
# PREVENT RESPONSE CACHING
# ==========================================

@datasets_bp.after_request
def prevent_caching(response):

    response.headers["Cache-Control"] = (
        "no-store, private"
    )

    return response


# ==========================================
# ERROR HANDLERS
# ==========================================

@datasets_bp.errorhandler(DatasetValidationError)
def invalid_dataset(error):

    return failure(
        str(error),
        "INVALID_DATASET",
        400
    )


@datasets_bp.errorhandler(DatasetNotFoundError)
def dataset_not_found(error):

    return failure(
        str(error),
        "DATASET_NOT_FOUND",
        404
    )


@datasets_bp.errorhandler(DatasetRegistryError)
def registry_error(error):

    return failure(
        str(error),
        "DATASET_REGISTRY_ERROR",
        400
    )


@datasets_bp.errorhandler(RequestEntityTooLarge)
def request_too_large(error):

    return failure(

        "CSV must not exceed 10 MiB.",

        "FILE_TOO_LARGE",

        413

    )


@datasets_bp.errorhandler(CSRFError)
def invalid_csrf(error):

    return failure(

        "Request verification failed. "
        "Refresh the page and try again.",

        "INVALID_CSRF",

        400

    )


@datasets_bp.errorhandler(sqlite3.Error)
@datasets_bp.errorhandler(OSError)
def storage_error(error):

    current_app.logger.exception(
        "Dataset registry storage operation failed."
    )

    return failure(

        "Dataset storage is temporarily unavailable.",

        "DATASET_STORAGE_ERROR",

        500

    )


# ==========================================
# LIST ALL DATASETS
# ==========================================

@datasets_bp.get("")
@permission_required("datasets.view")
def list_datasets():

    registry = get_registry()

    datasets = registry.list_datasets()

    service = TrainingService(registry)

    for dataset in datasets:

        dataset["training"] = service.status(
            dataset["id"]
        )

    active_id = next(
        (
            item["id"]
            for item in datasets
            if item["is_active"]
        ),
        None
    )

    return success({

        "datasets": datasets,

        "active_dataset_id": active_id,

        "deployment": ModelDeployment(
            registry
        ).summary()

    })

# ==========================================
# GET ACTIVE DATASET
# ==========================================

@datasets_bp.get("/active")
@permission_required("datasets.view")
def active_dataset():

    return success(

        get_registry().get_active_dataset()

    )


# ==========================================
# GET DATASET DETAILS
# ==========================================

@datasets_bp.get("/<dataset_id>")
@permission_required("datasets.view")
def dataset_details(dataset_id):

    return success(

        get_registry().get_dataset(dataset_id)

    )


# ==========================================
# UPLOAD DATASET
# ==========================================

@datasets_bp.post("")
@permission_required("datasets.upload")
def upload_dataset():

    if request.mimetype != "multipart/form-data":

        return failure(

            "Upload a CSV using multipart form data.",

            "INVALID_CONTENT_TYPE",

            415

        )

    files = request.files.getlist("file")

    if (

        len(files) != 1

        or len(request.files) != 1

        or not files[0].filename

    ):

        return failure(

            "Select exactly one CSV file.",

            "INVALID_FILE",

            400

        )

    file = files[0]

    content = file.read(
        MAX_CSV_BYTES + 1
    )

    if len(content) > MAX_CSV_BYTES:

        return request_too_large(None)

    registry = get_registry()
    dataset = registry.register_dataset(file.filename, content)

    # Register data even if candidate scheduling fails; never activate models.
    try:
        dataset["training"] = TrainingService(registry).request(dataset["id"])
    except Exception:
        current_app.logger.exception("Candidate scheduling failed.")
        dataset["training"] = {
            "dataset_id": dataset["id"],
            "status": "unavailable",
            "message": "Dataset saved. Training could not be scheduled; retry later.",
            "candidate_ready": False,
            "report": None
        }

    return success(

        dataset,

        "Dataset registered successfully. "
        "Activate it when ready.",

        201

    )


# ==========================================
# ACTIVATE DATASET
# ==========================================

@datasets_bp.post("/<dataset_id>/activate")
@permission_required("datasets.activate")
def activate_dataset(dataset_id):

    dataset = get_registry().activate_dataset(
        dataset_id
    )

    return success(

        dataset,

        "Dataset activated successfully."

    )


# ==========================================
# REMOVE INACTIVE DATASET
# ==========================================

@datasets_bp.delete("/<dataset_id>")
@permission_required("datasets.delete")
def remove_dataset(dataset_id):

    get_registry().remove_dataset(dataset_id)

    return success(

        {"id": dataset_id},

        "Inactive dataset removed successfully."

    )

# ==========================================
# CANDIDATE MODEL TRAINING
# ==========================================

@datasets_bp.get("/<dataset_id>/training")
@permission_required("datasets.view")
def training_status(dataset_id):
    return success(TrainingService(get_registry()).status(dataset_id))


@datasets_bp.post("/<dataset_id>/training")
@permission_required("datasets.upload")
def request_training(dataset_id):
    result = TrainingService(get_registry()).request(dataset_id)
    return success(result, status=202 if result["status"] in {"queued", "running"} else 200)

# ==========================================
# ACTIVATE CANDIDATE MODEL
# ==========================================

@datasets_bp.post("/<dataset_id>/model/activate")
@permission_required("datasets.activate")
def activate_model(dataset_id):

    result = ModelDeployment(
        get_registry()
    ).activate(dataset_id)

    return success(
        result,
        "Candidate model activated successfully."
    )


# ==========================================
# ROLLBACK MODEL
# ==========================================

@datasets_bp.post("/models/rollback")
@permission_required("datasets.activate")
def rollback_model():

    result = ModelDeployment(
        get_registry()
    ).rollback()

    return success(
        result,
        "Previous model restored successfully."
    )


# ==========================================
# RESTORE ORIGINAL MODEL
# ==========================================

@datasets_bp.post("/models/original")
@permission_required("datasets.activate")
def restore_original_model():

    result = ModelDeployment(
        get_registry()
    ).restore_original()

    return success(
        result,
        "Original model restored successfully."
    )