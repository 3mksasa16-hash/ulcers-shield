"""Offline dimensional calculations only; never used for live pressure output."""

from math import isfinite, sqrt
from statistics import mean, stdev


def pressure_from_load(mass_kg: float, area_cm2: float, gravity_m_s2: float = 9.81):
    if not all(isfinite(v) for v in (mass_kg, area_cm2, gravity_m_s2)):
        raise ValueError("Mass, area and gravity must be finite")
    if mass_kg < 0 or area_cm2 <= 0 or gravity_m_s2 <= 0:
        raise ValueError("Mass must be nonnegative; area and gravity must be positive")
    area_m2 = area_cm2 * 1e-4
    force_n = mass_kg * gravity_m_s2
    pressure_pa = force_n / area_m2
    return {
        "mass_kg": mass_kg,
        "area_cm2": area_cm2,
        "area_m2": area_m2,
        "gravity_m_s2": gravity_m_s2,
        "force_n": force_n,
        "pressure_pa": pressure_pa,
        "pressure_kpa": pressure_pa / 1000,
        "evidence_status": "calculated_from_documented_assumption_not_physically_verified",
    }


def pressure_standard_uncertainty(
    mass_kg, area_cm2, u_mass_kg, u_area_cm2, gravity_m_s2=9.81, u_gravity_m_s2=0.0
):
    """First-order, independent standard uncertainties; contact-model errors separate."""
    result = pressure_from_load(mass_kg, area_cm2, gravity_m_s2)
    if any(not isfinite(v) or v < 0 for v in (u_mass_kg, u_area_cm2, u_gravity_m_s2)):
        raise ValueError("Standard uncertainties must be finite and nonnegative")
    area = result["area_m2"]
    u_area = u_area_cm2 * 1e-4
    u_pa = sqrt(
        (gravity_m_s2 / area * u_mass_kg) ** 2
        + (mass_kg / area * u_gravity_m_s2) ** 2
        + (mass_kg * gravity_m_s2 / area**2 * u_area) ** 2
    )
    return u_pa / 1000


def repeatability_statistics(baseline_adjusted_application_means):
    """Independent load applications, not adjacent frames; no automatic pass claim."""
    values = list(baseline_adjusted_application_means)
    if len(values) < 2 or any(not isfinite(v) for v in values):
        raise ValueError(
            "At least two finite independent application means are required"
        )
    average = mean(values)
    if average <= 0:
        raise ValueError(
            "Relative repeatability is undefined for a nonpositive response"
        )
    return {
        "applications": len(values),
        "mean_response_counts": average,
        "range_counts": max(values) - min(values),
        "sample_sd_counts": stdev(values),
        "range_percent_of_mean": 100 * (max(values) - min(values)) / average,
        "cv_percent": 100 * stdev(values) / average,
    }
