import json

LABELS = ["early_blight", "late_blight", "leaf_mold"]

def fixture():
    return {
        "schema_version": 2,
        "labels": LABELS.copy(),
        "evidence": [{"id": "receipt", "location": {
            "root": "repo", "relative": "receipts/result.json"}}],
        "records": [{
            "id": "study", "kind": "study", "labels": LABELS.copy(),
            "location": {"root": "repo", "relative": "results/study"},
            "recorded_sha256": None, "references": [],
            "evidence_ids": ["receipt"],
            "facts": {"fits": 18},
            "limitations": ["Synthetic metadata, not scientific evidence."],
            "observations": [
                {"axis": "execution", "value": "completed", "source": "receipt",
                 "observed_at": "2026-09-29T06:00:00Z", "scope": "recorded run"},
                {"axis": "scientific", "value": "criteria_not_met", "source": "receipt",
                 "observed_at": None, "scope": "recorded source gate; time unknown"},
                {"axis": "preservation", "value": "verified", "source": "receipt",
                 "observed_at": "2026-09-29T06:00:00Z", "scope": "past verification only"},
                {"axis": "provider", "value": "stop_requested", "source": "receipt",
                 "observed_at": "2026-09-29T06:00:00Z", "scope": "request, not confirmation"}
            ]
        }]
    }

def encoded(value):
    return json.dumps(value, allow_nan=False).encode("utf-8")
