from __future__ import annotations

import logging
import os
from typing import Any
from urllib.parse import quote

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import Response

logger = logging.getLogger("ulcers_shield.bridge")

BACKEND_BASE_URL = os.getenv("ULCS_BACKEND_BASE_URL", "http://127.0.0.1:8001/api/v1").rstrip("/")
REQUEST_TIMEOUT = float(os.getenv("BRIDGE_REQUEST_TIMEOUT_SECONDS", "10"))

app = FastAPI(title="Ulcers Shield Local Transport Bridge", description="Local telemetry forwarding. Existing /esp32 routes support legacy reference firmware; Pico W integration is planned.", version="1.0.0")


def _validate_packet(payload: dict[str, Any], packet_type: str) -> None:
    if payload.get("packetType") != packet_type:
        raise HTTPException(status_code=422, detail=f"packetType must be {packet_type}")
    if not isinstance(payload.get("deviceId"), str) or not payload["deviceId"]:
        raise HTTPException(status_code=422, detail="deviceId is required")
    if packet_type == "telemetry" and ("battery" in payload or "pump" in payload):
        raise HTTPException(status_code=422, detail="actuator and battery telemetry are not part of the active contract")


def _upstream_response(upstream: httpx.Response) -> Response:
    media_type = upstream.headers.get("content-type", "application/json").split(";", 1)[0]
    return Response(content=upstream.content, status_code=upstream.status_code, media_type=media_type)


async def _forward(method: str, path: str, *, payload: dict[str, Any] | None = None, params: dict[str, str] | None = None) -> Response:
    url = f"{BACKEND_BASE_URL}{path}"
    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
            upstream = await client.request(method, url, json=payload, params=params)
    except httpx.HTTPError as exc:
        logger.warning("Backend forwarding failed for %s %s: %s", method, path, exc)
        raise HTTPException(status_code=502, detail="Ulcers Shield backend is unavailable") from exc
    return _upstream_response(upstream)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "ulcers-shield-bridge"}


# Historical record: these routes retain the legacy ESP32 transport contract.
# A Pico W bridge adapter has not been implemented or physically verified.
@app.get("/esp32/config")
async def config() -> dict[str, str]:
    """Expose non-secret transport settings for local diagnostics."""
    return {"backendBaseUrl": BACKEND_BASE_URL}


@app.post("/esp32/telemetry")
async def telemetry(payload: dict[str, Any]) -> Response:
    _validate_packet(payload, "telemetry")
    return await _forward("POST", f"/devices/{quote(payload['deviceId'], safe='')}/telemetry", payload=payload)


@app.post("/esp32/heartbeat")
async def heartbeat(payload: dict[str, Any]) -> Response:
    _validate_packet(payload, "heartbeat")
    return await _forward("POST", f"/devices/{quote(payload['deviceId'], safe='')}/heartbeat", payload=payload)
