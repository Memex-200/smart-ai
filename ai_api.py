import os
from pathlib import Path

from flask import Flask, request, jsonify
from flask_cors import CORS
import pandas as pd
import joblib
from math import radians, cos, sin, sqrt, atan2

app = Flask(__name__)
CORS(app)

# ===========================
# Configuration
# ===========================
BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = Path(os.getenv("AI_MODEL_PATH", BASE_DIR / "final_model_rf.pkl"))
DATASET_PATH = Path(os.getenv("AI_DATASET_PATH", BASE_DIR / "job_matching_dataset_realistic13.csv"))
TOP_MATCHES_COUNT = int(os.getenv("TOP_MATCHES_COUNT", "5"))

model = None
df = None
startup_error = None

JOB_LIST = {
    0: "سباك", 1: "كهربائي", 2: "نجار", 3: "نقاش (دهان)",
    4: "عامل محارة", 5: "فني تكييف", 6: "فني صيانة أجهزة منزلية",
    7: "حداد", 8: "عامل نظافة", 9: "سائق خاص", 10: "عامل تحميل وتنزيل",
    11: "فني كاميرات مراقبة", 12: "فني دش", 13: "مبيض محارة",
    14: "فني سيراميك", 15: "وظيفة إضافية"
}

GOV_COORDS = {
    0: (30.06, 31.25), 1: (31.20, 29.92), 2: (31.17, 31.49), 3: (31.36, 31.67),
    4: (29.31, 30.84), 5: (30.88, 31.03), 6: (28.77, 29.23), 7: (30.58, 32.27),
    8: (31.31, 30.80), 9: (25.39, 32.49), 10: (29.57, 26.42), 11: (28.28, 30.53),
    12: (30.60, 30.99), 13: (24.55, 27.17), 14: (30.28, 33.62), 15: (31.08, 32.27),
    16: (30.33, 31.22), 17: (26.23, 32.99), 18: (24.68, 34.15), 19: (30.67, 31.16),
    20: (26.69, 32.17), 21: (29.31, 34.15), 22: (29.37, 32.17), 23: (30.98, 30.20),
    24: (27.18, 31.18), 25: (29.31, 30.84), 26: (28.82, 30.90)
}

REQUIRED_DATASET_COLUMNS = {
    "job_job_type",
    "job_location",
    "skill_overlap",
    "skill_match_ratio",
    "experience_fit",
    "location_score",
}


def resolve_path(path):
    path = Path(path)
    return path if path.is_absolute() else BASE_DIR / path


def load_artifacts():
    global model, df, startup_error

    try:
        model_path = resolve_path(MODEL_PATH)
        dataset_path = resolve_path(DATASET_PATH)

        if not model_path.exists():
            raise FileNotFoundError(f"Model file not found: {model_path}")

        if not dataset_path.exists():
            raise FileNotFoundError(f"Dataset file not found: {dataset_path}")

        loaded_model = joblib.load(model_path)
        loaded_df = pd.read_csv(dataset_path)
        missing_columns = REQUIRED_DATASET_COLUMNS.difference(loaded_df.columns)

        if missing_columns:
            missing = ", ".join(sorted(missing_columns))
            raise ValueError(f"Dataset is missing required columns: {missing}")

        model = loaded_model
        df = loaded_df
        startup_error = None
    except Exception as exc:
        model = None
        df = None
        startup_error = str(exc)


def haversine(coord1, coord2):
    R = 6371
    lat1, lon1 = coord1
    lat2, lon2 = coord2
    phi1, phi2 = radians(lat1), radians(lat2)
    dphi = radians(lat2 - lat1)
    dlambda = radians(lon2 - lon1)
    a = sin(dphi/2)**2 + cos(phi1)*cos(phi2)*sin(dlambda/2)**2
    return R * 2 * atan2(sqrt(a), sqrt(1 - a))


def get_json_payload():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return None, (jsonify({"error": "invalid json body"}), 400)

    return data, None


def get_int_field(data, field_name):
    value = data.get(field_name)

    if value is None:
        raise ValueError(f"{field_name} is required")

    try:
        return int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{field_name} must be an integer")


# ===========================
# Health Endpoint
# ===========================
@app.route("/health", methods=["GET"])
def health():
    return jsonify({
        "status": "ready" if model is not None and df is not None else "not_ready",
        "modelLoaded": model is not None,
        "datasetLoaded": df is not None,
        "error": startup_error,
    }), 200


# ===========================
# Recommendation Endpoint
# ===========================
@app.route("/recommend", methods=["POST"])
def recommend():
    if model is None or df is None:
        return jsonify({
            "error": "ai service is not ready",
            "details": startup_error,
        }), 503

    data, error_response = get_json_payload()
    if error_response is not None:
        return error_response

    try:
        worker_job = get_int_field(data, "worker_job_type")
        worker_gov = get_int_field(data, "worker_location")
        worker_exp = get_int_field(data, "worker_experience")
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    # التحقق من البيانات
    if worker_job not in JOB_LIST or worker_gov not in GOV_COORDS:
        return jsonify({"error": "invalid job type or location"}), 400

    if worker_exp < 0:
        return jsonify({"error": "worker_experience must be zero or greater"}), 400

    worker_coord = GOV_COORDS[worker_gov]
    jobs = df.copy()
    scores = []
    distances = []

    for _, row in jobs.iterrows():
        job_type  = int(row["job_job_type"])
        job_gov   = int(row["job_location"])
        job_coord = GOV_COORDS.get(job_gov, worker_coord)

        distance_km   = haversine(worker_coord, job_coord)
        job_type_match = 1 if worker_job == job_type else 0

        features = pd.DataFrame([{
            "worker_job_type":  worker_job,
            "job_job_type":     job_type,
            "worker_location":  worker_gov,
            "job_location":     job_gov,
            "distance_km":      distance_km,
            "skill_overlap":    row["skill_overlap"],
            "skill_match_ratio":row["skill_match_ratio"],
            "experience_fit":   row["experience_fit"],
            "location_score":   row["location_score"],
            "job_type_match":   job_type_match
        }])

        prob = model.predict_proba(features)[0][1]
        scores.append(prob)
        distances.append(distance_km)

    jobs["match_score"] = scores
    jobs["distance_km"] = distances
    best_jobs = jobs.sort_values(by="match_score", ascending=False).head(TOP_MATCHES_COUNT)

    # تجهيز الـ Response
    result = []
    for _, row in best_jobs.iterrows():
        result.append({
            "jobName":    JOB_LIST.get(int(row["job_job_type"]), "Unknown"),
            "jobLocation": int(row["job_location"]),
            "distanceKm": round(float(row.get("distance_km", 0)), 1),
            "matchScore": round(float(row["match_score"]), 3)
        })

    return jsonify({"topMatches": result}), 200


load_artifacts()

if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=False)
