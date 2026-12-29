from backend.app.schemas import PressureSensorPacket
from backend.app.services.risk_engine import RuleBasedRiskEngine


def test_risk_scores_four_physical_pressure_sensors_and_temperature():
    sensors = [
        PressureSensorPacket(sensorId="P1", zone="upper_left", raw=3800, filtered=0.93),
        PressureSensorPacket(sensorId="P2", zone="upper_right", raw=3300, filtered=0.81),
        PressureSensorPacket(sensorId="P3", zone="lower_left", raw=3100, filtered=0.76),
        PressureSensorPacket(sensorId="P4", zone="lower_right", raw=2600, filtered=0.63),
    ]
    score = RuleBasedRiskEngine().score(sensors, 35.0, [])
    assert score["riskLevel"] in {"HIGH", "EMERGENCY"}
    assert score["temperatureScore"] == 1.0
    assert score["overallRiskScore"] > 0.4


def test_sensor_fault_does_not_create_a_physical_pressure_value():
    score = RuleBasedRiskEngine().score([], None, ["sensor_fault"])
    assert score["riskLevel"] == "EMERGENCY"
