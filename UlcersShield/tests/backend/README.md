# backend

The suite checks v1 detection and v2 session collection, native ADC validation, explicit provenance, CSV export, duplicate/concurrent sequence handling and populated temporary Alembic migration. Install `requirements/dev.txt` for JSON Schema/timestamp validators. Run `python -m pytest tests/backend tests/firmware/test_pico_w.py -q`; no real measurements are collected and no saved model is retrained.

The default device identity in API tests and fixtures is `pico2w-01`. Legacy `/esp32/*` route tests cover the bridge compatibility endpoints only. Simulation fixtures remain explicitly synthetic and do not verify hardware.

