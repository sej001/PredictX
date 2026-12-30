from datetime import datetime, timezone
from functools import lru_cache

from src.datasets.dataset_registry import (
    DatasetRegistry
)

from src.datasets.dataset_validator import (
    REQUIRED_FEATURES,
    LABEL_COLUMN
)


# ==========================================
# SIMULATOR CONFIGURATION
# ==========================================

FEATURES = REQUIRED_FEATURES.copy()

VALID_MODES = {
    "random",
    "normal",
    "high_temperature",
    "high_torque",
    "high_tool_wear",
    "failure"
}

HIGH_VALUE_FEATURES = {

    "high_temperature": "Process temperature [K]",

    "high_torque": "Torque [Nm]",

    "high_tool_wear": "Tool wear [min]"

}


# ==========================================
# CUSTOM SIMULATOR ERROR
# ==========================================

class SimulationModeUnavailable(ValueError):

    """Active dataset does not support this mode."""


# ==========================================
# DATASET REGISTRY
# ==========================================

@lru_cache(maxsize=1)
def get_dataset_registry():

    return DatasetRegistry()


# ==========================================
# GENERATE MACHINE READING
# ==========================================

def generate_machine_reading(
    mode="random",
    registry=None
):

    if (
        not isinstance(mode, str)
        or mode not in VALID_MODES
    ):

        raise ValueError(
            f"Invalid simulation mode: {mode}"
        )

    if registry is None:

        registry = get_dataset_registry()


    # Load the currently active dataset.

    dataframe, metadata = (
        registry.load_active_dataframe()
    )


    # Verify that the dataset supports the mode.

    if mode not in metadata["supported_modes"]:

        raise SimulationModeUnavailable(

            f"Simulation mode '{mode}' is unavailable "
            f"for {metadata['filename']}. "

            "Supported modes: "

            + ", ".join(
                metadata["supported_modes"]
            )

        )


    # ==========================================
    # SCENARIO SELECTION
    # ==========================================

    if mode == "normal":

        selected_data = dataframe[
            dataframe[LABEL_COLUMN] == 0
        ]

    elif mode == "failure":

        selected_data = dataframe[
            dataframe[LABEL_COLUMN] == 1
        ]

    elif mode in HIGH_VALUE_FEATURES:

        feature = HIGH_VALUE_FEATURES[mode]

        threshold = dataframe[
            feature
        ].quantile(0.95)

        selected_data = dataframe[
            dataframe[feature] >= threshold
        ]

    else:

        selected_data = dataframe


    # ==========================================
    # VERIFY AVAILABLE READINGS
    # ==========================================

    if selected_data.empty:

        raise SimulationModeUnavailable(

            f"No readings are available for "
            f"simulation mode '{mode}'."

        )


    # ==========================================
    # SAMPLE MACHINE DATA
    # ==========================================

    sample = selected_data[
        FEATURES
    ].sample(n=1).iloc[0]

    machine_data = {

        "Type": str(sample["Type"])

    }

    machine_data.update({

        feature: float(sample[feature])

        for feature in FEATURES[1:]

    })


    # ==========================================
    # RETURN MACHINE READING
    # ==========================================

    return {

        "machine_id": "MACHINE-001",

        "timestamp": datetime.now(
            timezone.utc
        ).isoformat(),

        "source": "simulated",

        "dataset_id": metadata["id"],

        "dataset_filename": metadata["filename"],

        "readings": machine_data

    }


if __name__ == "__main__":

    from pprint import pprint

    pprint(
        generate_machine_reading(
            mode="random"
        )
    )