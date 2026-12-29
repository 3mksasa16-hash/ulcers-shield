# Data evidence: keep sources separate

- `ml/simulation_dataset.csv`: preserved historical 1,200 simulation rows / 40 simulated sessions, old feature/label semantics; not current hardware training evidence.
- `public/physionet_pmd_1_0_0_sample/`: public pressure-mat source with download manifest/license, not Pico W or Velostat readings.
- `derived/phase4_pmd_four_regions/`: 82 four-region frames of the same public record; all excluded from ML while range/units/orientation are unresolved. Posture remains Supine, never a pressure-risk label.
- `exports/`: no real hardware session export evidence in the Phase 6 inventory.
- `models/`: historical incompatible model/evaluation; not a current accuracy result.
- `sqlite/`: preserved historical/validation files; do not use the working DB or incident backups for a demo or documentation check.

[Provenance/quality procedure](../docs/dataset_preparation_phase4.md) | [Readiness snapshot](../docs/phase6_readiness.json) | [ML policy](../docs/ml_policy_phase5.md) | [Database incident](../docs/phase7_database_incident.md). New documentation changes no data/model bytes and creates no measured samples. Some evidence files are Git-ignored local artifacts; the [exhibition checklist](../docs/exhibition/README.md) records packaging still needed.
