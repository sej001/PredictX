import csv
import io
import math

import pandas as pd


# ==========================================
# DATASET CONFIGURATION
# ==========================================

REQUIRED_FEATURES = [
    "Type",
    "Air temperature [K]",
    "Process temperature [K]",
    "Rotational speed [rpm]",
    "Torque [Nm]",
    "Tool wear [min]",
]

LABEL_COLUMN = "Machine failure"

MAX_CSV_BYTES = 10 * 1024 * 1024

MAX_DATASET_ROWS = 100_000

TEMPERATURE_COLUMNS = {
    "Air temperature [K]",
    "Process temperature [K]",
}


# ==========================================
# CUSTOM VALIDATION ERROR
# ==========================================

class DatasetValidationError(ValueError):

    """The uploaded CSV is not compatible with PredictX."""


# ==========================================
# VALIDATE NUMERIC VALUES
# ==========================================

def validate_numeric(value, feature, line):

    try:

        number = float(value)

    except (ValueError, OverflowError):

        raise DatasetValidationError(
            f"Line {line}: {feature} must be numeric."
        ) from None

    if not math.isfinite(number):

        raise DatasetValidationError(
            f"Line {line}: {feature} must be finite."
        )

    if number < 0:

        raise DatasetValidationError(
            f"Line {line}: {feature} cannot be negative."
        )

    if (
        feature in TEMPERATURE_COLUMNS
        and number == 0
    ):

        raise DatasetValidationError(
            f"Line {line}: {feature} must be above 0 K."
        )

    return number


# ==========================================
# VALIDATE CSV DATASET
# ==========================================

def validate_dataset_csv(content):

    """
    Validate CSV bytes.

    Returns:
        A validated pandas DataFrame
        and a JSON-compatible dataset summary.
    """

    # Validate file content

    if not isinstance(content, bytes) or not content:

        raise DatasetValidationError(
            "Select a non-empty CSV file."
        )

    if len(content) > MAX_CSV_BYTES:

        raise DatasetValidationError(
            "CSV exceeds the 10 MiB limit."
        )

    # Decode the CSV

    try:

        decoded = content.decode("utf-8-sig")

    except UnicodeDecodeError:

        raise DatasetValidationError(
            "CSV must use UTF-8 encoding."
        ) from None

    reader = csv.reader(
        io.StringIO(decoded, newline=""),
        strict=True
    )

    try:

        # Validate header

        header = next(reader, None)

        if not header or any(
            not column for column in header
        ):

            raise DatasetValidationError(
                "CSV has an invalid header."
            )

        if len(set(header)) != len(header):

            raise DatasetValidationError(
                "CSV contains duplicate column names."
            )

        missing = [

            feature

            for feature in REQUIRED_FEATURES

            if feature not in header

        ]

        if missing:

            raise DatasetValidationError(
                "Missing required columns: "
                + ", ".join(missing)
            )

        indices = {

            name: header.index(name)

            for name in REQUIRED_FEATURES

        }

        has_labels = LABEL_COLUMN in header

        label_index = (

            header.index(LABEL_COLUMN)

            if has_labels

            else None

        )

        records = []

        normal_labels = 0

        failure_labels = 0

        # Validate individual rows

        for row in reader:

            line = reader.line_num

            if not row:
                continue

            if len(row) != len(header):

                raise DatasetValidationError(
                    f"Line {line}: column count "
                    "does not match the header."
                )

            if len(records) >= MAX_DATASET_ROWS:

                raise DatasetValidationError(
                    f"CSV exceeds "
                    f"{MAX_DATASET_ROWS:,} data rows."
                )

            # Validate product type

            product_type = (
                row[indices["Type"]]
                .strip()
                .upper()
            )

            if product_type not in {"L", "M", "H"}:

                raise DatasetValidationError(
                    f"Line {line}: Type must be L, M or H."
                )

            record = {
                "Type": product_type
            }

            # Validate sensor measurements

            for feature in REQUIRED_FEATURES[1:]:

                record[feature] = validate_numeric(

                    row[indices[feature]].strip(),

                    feature,

                    line

                )

            # Validate optional failure label

            if has_labels:

                label = row[label_index].strip()

                if label not in {"0", "1"}:

                    raise DatasetValidationError(
                        f"Line {line}: Machine failure "
                        "must be 0 or 1."
                    )

                record[LABEL_COLUMN] = int(label)

                normal_labels += label == "0"

                failure_labels += label == "1"

            records.append(record)

    except csv.Error as error:

        raise DatasetValidationError(
            f"Malformed CSV near line "
            f"{reader.line_num}: {error}"
        ) from None

    if not records:

        raise DatasetValidationError(
            "CSV contains no machine readings."
        )


    # ==========================================
    # DETERMINE SUPPORTED SIMULATION MODES
    # ==========================================

    modes = [

        "random",

        "high_temperature",

        "high_torque",

        "high_tool_wear"

    ]

    if normal_labels:

        modes.append("normal")

    if failure_labels:

        modes.append("failure")


    # ==========================================
    # CREATE VALIDATED DATAFRAME
    # ==========================================

    columns = REQUIRED_FEATURES + (

        [LABEL_COLUMN] if has_labels else []

    )

    dataframe = pd.DataFrame(
        records,
        columns=columns
    )


    # ==========================================
    # DATASET SUMMARY
    # ==========================================

    summary = {

        "row_count": len(records),

        "features": REQUIRED_FEATURES.copy(),

        "has_failure_labels": has_labels,

        "normal_label_count": (
            normal_labels if has_labels else None
        ),

        "failure_label_count": (
            failure_labels if has_labels else None
        ),

        "supported_modes": modes,

        "ignored_columns": [

            column

            for column in header

            if column not in columns

        ]

    }

    return dataframe, summary