"""Read-only documentation/evidence checks. No backend imports or SQLite connections."""

import argparse
import hashlib
import json
import math
import os
import re
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[2]
LINK = re.compile(r"\[[^\]]*\]\(\s*(?:<([^>]+)>|([^\s)]+))(?:\s+\"[^\"]*\")?\s*\)")
SKIP = {".git", ".venv311", "node_modules", ".pio", ".phase7-build", "dist", "__pycache__", ".pytest_cache", ".ruff_cache"}


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def check(baseline_path=None):
    errors, missing_links = [], []
    markdown_files = []
    for parent, directories, names in os.walk(ROOT):
        directories[:] = [name for name in directories if name not in SKIP]
        markdown_files.extend(Path(parent) / name for name in names if name.endswith(".md"))
    local_links = external_links = 0
    for file in markdown_files:
        body = file.read_text(encoding="utf-8-sig")
        for match in LINK.finditer(body):
            target = unquote(match.group(1) or match.group(2))
            if re.match(r"^(https?://|mailto:|app:)", target):
                external_links += 1
                continue
            location = target.split("#", 1)[0]
            if not location:
                continue
            destination = Path(location)
            if not destination.is_absolute():
                destination = file.parent / destination
            local_links += 1
            if not destination.exists():
                missing_links.append({"file": str(file.relative_to(ROOT)), "target": target})
    if missing_links:
        errors.append("Missing local Markdown link targets")

    manifest = read_json(ROOT / "docs/exhibition/evidence_manifest.json")
    records = manifest["artifacts"] + manifest["external_originals"]
    hash_errors = []
    for record in records:
        path = Path(record["path"])
        if not path.is_absolute():
            path = ROOT / path
        if not path.exists() or sha256(path) != record["sha256"]:
            hash_errors.append(record["path"])
    if hash_errors:
        errors.append("Evidence/original file hash mismatch or absence")

    # Original calibration-document bytes are preserved as an unchanged prefix.
    original = manifest["calibration_document_original_prefix"]
    calibration_prefix_ok = hashlib.sha256(
        (ROOT / "docs/calibration.md").read_bytes()[:original["size"]]
    ).hexdigest() == original["sha256"]
    if not calibration_prefix_ok:
        errors.append("Historical calibration document bytes changed")

    readiness = read_json(ROOT / "docs/phase6_readiness.json")
    readiness_ok = (
        readiness["phase6_final_training_status"] == "pending"
        and readiness["eligible_hardware_sample_count"] == 0
        and not readiness["training_run"]
        and not readiness["final_test_evaluated"]
        and readiness["model_status"]["status"] == "incompatible"
        and all(readiness["class_support"][name]["independently_labelled_sessions"] == 0
                for name in ("LOW", "MEDIUM", "HIGH", "EMERGENCY"))
    )
    if not readiness_ok:
        errors.append("Readiness changed; review current documentation claims")

    results = read_json(ROOT / "docs/phase7_system_results/summary/results.json")
    by_id = {row["requirement_id"]: row for row in results}
    timings = read_json(ROOT / "docs/phase7_system_results/software_timing_details.json")
    dom = read_json(ROOT / "docs/phase7_system_results/software_display_details.json")
    intervals = timings["durations_ms"]
    p95 = sorted(intervals)[min(len(intervals) - 1, math.floor(.95 * len(intervals)))]
    values_ok = (
        len(results) == len(by_id) == 14
        and len(intervals) == timings["samples"] == 40
        and p95 == by_id["S2_ASGI_RESPONSE"]["measured_result"]
        and max(intervals) == intervals[0] == by_id["S2_ASGI_MAXIMUM"]["measured_result"]
        and max(intervals) > 2000 and by_id["S2_ASGI_MAXIMUM"]["status"] == "fail"
        and by_id["S2_ASGI_RESPONSE"]["status"] == "pass"
        and dom["packets"] == dom["correct"] == 40
        and not dom["physical_latency_measured"] and not dom["physical_display_verified"]
        and all(row["status"] == "not-tested" and row["measured_result"] is None
                for row in results if row["requirement_id"].startswith("R"))
        and all(row["date"] == "2026-10-07" for row in results)
    )
    table = (ROOT / "docs/results.md").read_text(encoding="utf-8")
    values_ok = values_ok and all(f"`{identifier}`" in table for identifier in by_id)
    values_ok = values_ok and all(token in table for token in ("58.16", "2,429.48", "295", "27", "**fail**"))
    if not values_ok:
        errors.append("Recorded result/date/table inconsistency")

    incident = read_json(ROOT / "docs/phase7_database_incident.json")
    incident_ok = not incident["cleanup_applied"] and incident["devices"]["count"] == 11
    incident_ok = incident_ok and sha256(ROOT / "data/sqlite/ulcers_shield.db") == incident["preserved_files"][0]["sha256"]
    if not incident_ok:
        errors.append("Database incident state differs from the documented preserved state")

    terminology = {
        "README.md": ("RiskEngine", "AI Advisory Pressure-Risk Classification", "four direct physical P1-P4", "not physically verified", "2,429.48", "unresolved"),
        "docs/architecture.md": ("**1 second**", "four physical pressure readings", "DHT11 temperature/humidity", "AI advisory"),
        "docs/model_status.md": ("features.v3.causal-session-time", "labels.v2.pressure-protocol-faults-excluded", "LOW 0; MEDIUM 0; HIGH 0; EMERGENCY 0"),
        "docs/school_capstone_compliance.md": ("2023/24 historical", "chronic-disease", "Pending", "not tested"),
        "docs/exhibition/demo_script.md": ("SIMULATION", "ULCS_DATABASE_URL", "not executed", "Ctrl+C"),
    }
    terminology_errors = []
    for name, required in terminology.items():
        body = (ROOT / name).read_text(encoding="utf-8")
        for token in required:
            if token.casefold() not in body.casefold():
                terminology_errors.append({"file": name, "missing": token})
    if terminology_errors:
        errors.append("Required status/terminology missing")

    baseline_summary = None
    if baseline_path:
        baseline = read_json(baseline_path)
        changed, missing = [], []
        for name, before in baseline.items():
            path = Path(name)
            if not path.exists():
                missing.append(name)
            elif sha256(path) != before["sha256"]:
                changed.append(name)
        allowed = {str(ROOT / name) for name in manifest["allowed_existing_documentation_edits"]}
        unexpected = [name for name in changed if name not in allowed]
        baseline_summary = {"original_files_checked": len(baseline), "unchanged": len(baseline) - len(changed) - len(missing), "authorized_documentation_edits": changed, "missing": missing, "unexpected_changes": unexpected}
        if missing or unexpected:
            errors.append("Original file removed or changed outside authorized documentation")

    return {
        "review_date": "2026-10-18", "evidence_measurement_date": "2026-10-07",
        "scope": "documentation only; no application tests, backend imports, SQLite connections, migrations or servers",
        "status": "pass" if not errors else "fail", "errors": errors,
        "markdown_files_checked": len(markdown_files), "local_links_checked": local_links,
        "external_links_not_network_checked": external_links, "missing_links": missing_links,
        "evidence_hashes_checked": len(records), "hash_errors": hash_errors,
        "calibration_original_document_prefix_preserved": calibration_prefix_ok,
        "readiness_consistent": readiness_ok, "result_values_consistent": values_ok,
        "database_incident_preserved_state_consistent": incident_ok,
        "terminology_errors": terminology_errors, "baseline": baseline_summary,
        "physical_checks_performed": False, "application_tests_rerun": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, help="Optional pre-edit byte-hash inventory")
    parser.add_argument("--output", type=Path, help="New output JSON path; existing files refused")
    args = parser.parse_args()
    report = check(args.baseline)
    serialized = json.dumps(report, indent=2) + "\n"
    if args.output:
        with args.output.open("x", encoding="utf-8") as stream:
            stream.write(serialized)
    print(serialized)
    raise SystemExit(0 if report["status"] == "pass" else 1)
