from __future__ import annotations

from backend.pipeline.schemas import JobState, RUNS


def _full_result_payload() -> dict:
    return {
        "stage": "Fall",
        "instability": 0.8,
        "timeline": [{"key": "F", "label": "Fall", "start": 1.0, "end": 2.0}],
        "instability_series": [{"t": 1.0, "value": 0.8}],
        "features": {
            "theta_deg": [1.0],
            "whr": [2.0],
            "vc": [3.0],
            "mean_G": [4.0],
            "sigma2G": [5.0],
            "trunk_deflection": [1.0],
            "gradient_magnitude": [4.0],
            "gradient_variance": [5.0],
        },
        "time_index": [1.0],
        "units": {
            "theta_deg": "deg",
            "whr": "ratio",
            "vc": "normalized",
            "mean_G": "normalized",
            "sigma2G": "normalized",
            "trunk_deflection": "deg",
            "gradient_magnitude": "normalized",
            "gradient_variance": "normalized",
            "instability": "0-1",
        },
        "meta": {
            "degraded": False,
            "degraded_reasons": [],
            "model_ready": True,
            "feature_schema_version": "features.v1",
        },
        "debug": {
            "pose_landmarks": [{"t": 1.0, "landmarks": [{"x": 0.1, "y": 0.2, "vis": 0.9}]}],
            "stage_probs": {"Fall": [0.9]},
            "instability_components": {"posture_change": [0.4]},
            "diagnostics": {"pose_extraction_ms": 10.0},
            "api_timing": {"upload_copy_ms": 1.0},
            "used_peak_fallback": False,
        },
    }


def test_default_inference_response_is_compact_and_phase1_compatible(client):
    RUNS["compact-run"] = JobState(
        run_id="compact-run",
        status="success",
        result=_full_result_payload(),
    )

    response = client.get("/api/v1/inference/compact-run")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "success"
    assert payload["error"] is None

    result = payload["data"]["result"]
    assert set(result.keys()) == {
        "stage",
        "instability",
        "timeline",
        "instability_series",
        "features",
        "time_index",
        "units",
        "meta",
        "debug",
    }
    assert set(result["features"].keys()) == {"theta_deg", "whr", "vc", "mean_G", "sigma2G"}
    assert "trunk_deflection" not in result["features"]
    assert "gradient_magnitude" not in result["features"]
    assert "gradient_variance" not in result["features"]
    assert result["debug"] == {
        "pose_landmarks": [{"t": 1.0, "landmarks": [{"x": 0.1, "y": 0.2, "vis": 0.9}]}],
    }
    assert set(result["meta"].keys()) == {"degraded", "degraded_reasons", "model_ready", "feature_schema_version"}


def test_include_debug_returns_opt_in_debug_fields(client):
    RUNS["compact-debug-run"] = JobState(
        run_id="compact-debug-run",
        status="success",
        result=_full_result_payload(),
    )

    response = client.get("/api/v1/inference/compact-debug-run?include_debug=1")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "success"
    assert payload["error"] is None

    debug = payload["data"]["result"]["debug"]
    assert set(debug.keys()) == {
        "pose_landmarks",
        "stage_probs",
        "instability_components",
        "diagnostics",
        "api_timing",
        "used_peak_fallback",
    }
    assert debug["stage_probs"] == {"Fall": [0.9]}
    assert debug["instability_components"] == {"posture_change": [0.4]}
    assert debug["diagnostics"] == {"pose_extraction_ms": 10.0}
    assert debug["api_timing"] == {"upload_copy_ms": 1.0}
    assert debug["used_peak_fallback"] is False
