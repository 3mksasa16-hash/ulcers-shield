"""Independent simulation protocol annotations, never detector predictions."""

from dataclasses import dataclass

LABEL_POLICY_VERSION = "labels.v2.pressure-protocol-faults-excluded"
PRESSURE_CLASSES = ("LOW", "MEDIUM", "HIGH", "EMERGENCY")


@dataclass(frozen=True)
class SyntheticScenarioDefinition:
    name: str
    target_label: str | None
    description: str


SYNTHETIC_SCENARIOS = (
    SyntheticScenarioDefinition("normal", "LOW", "Intended baseline pressure"),
    SyntheticScenarioDefinition(
        "pressure_recovery", None, "Planned HIGH/MEDIUM/LOW release stages"
    ),
    SyntheticScenarioDefinition(
        "elevated_pressure", "MEDIUM", "Intended elevated pressure"
    ),
    SyntheticScenarioDefinition(
        "high_temperature",
        "LOW",
        "Baseline pressure with elevated temperature; temperature alone is not pressure ground truth",
    ),
    SyntheticScenarioDefinition(
        "communication_failure",
        None,
        "Fault diagnostic, excluded from pressure classification",
    ),
    SyntheticScenarioDefinition("high_pressure", "HIGH", "Intended high pressure"),
    SyntheticScenarioDefinition(
        "prolonged_high_pressure", "HIGH", "Intended sustained high pressure"
    ),
    SyntheticScenarioDefinition(
        "increasing_pressure", None, "Planned LOW/MEDIUM/HIGH ramp stages"
    ),
    SyntheticScenarioDefinition(
        "sensor_fault", None, "Fault diagnostic, excluded from pressure classification"
    ),
    SyntheticScenarioDefinition(
        "emergency",
        "EMERGENCY",
        "Intended critical bench pressure; not a medical emergency",
    ),
)


def intended_pressure_label(scenario, sample_index, sample_count, *, faults=()):
    definitions = {d.name: d for d in SYNTHETIC_SCENARIOS}
    if scenario not in definitions or not 0 <= sample_index < sample_count:
        raise ValueError("Known protocol and valid planned sample index are required")
    if faults or scenario in ("sensor_fault", "communication_failure"):
        return None
    if scenario in ("pressure_recovery", "increasing_pressure"):
        if sample_count < 3:
            return None  # Three planned stages cannot be represented fairly.
        stage = min(2, (3 * sample_index) // sample_count)
        stages = (
            ("HIGH", "MEDIUM", "LOW")
            if scenario == "pressure_recovery"
            else ("LOW", "MEDIUM", "HIGH")
        )
        return stages[stage]
    return definitions[scenario].target_label
