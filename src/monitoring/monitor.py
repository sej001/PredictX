from src.monitoring.simulator import generate_machine_reading
from src.predictions.predict import predict_machine


def monitor_machine(mode="random"):

    # Generate scenario-based readings
    machine = generate_machine_reading(mode=mode)

    # Run ML predictions
    prediction = predict_machine(machine["readings"])

    # Combine monitoring results
    result = {
        **machine,
        **prediction,
        "simulation_mode": mode
    }

    return result


if __name__ == "__main__":

    from pprint import pprint

    pprint(monitor_machine(mode="failure"))