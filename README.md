# AI Recommendation Microservice

خدمة مستقلة لجزء الـ AI الخاص بترشيح أفضل الوظائف المناسبة للعامل. الباك الأساسي يكلم الخدمة دي عن طريق HTTP، والخدمة ترجع JSON جاهز للفرونت.

## الملفات المطلوبة

لازم يكونوا موجودين بجانب `ai_api.py` أو تحدد مسارهم من متغيرات البيئة:

- `final_model_rf.pkl`
- `job_matching_dataset_realistic13.csv`

الخدمة حاليا جاهزة ككود، لكن هترجع `not_ready` في `/health` لحد ما الملفات دي تتحط في الفولدر.

## التشغيل محليا

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python ai_api.py
```

الخدمة هتشتغل افتراضيا على:

```text
http://localhost:5000
```

## Health Check

```http
GET /health
```

Response لما ملفات الموديل والداتا موجودة:

```json
{
  "status": "ready",
  "modelLoaded": true,
  "datasetLoaded": true,
  "error": null
}
```

## Recommendation Endpoint

```http
POST /recommend
Content-Type: application/json
```

Request:

```json
{
  "worker_job_type": 0,
  "worker_location": 0,
  "worker_experience": 3
}
```

Response:

```json
{
  "topMatches": [
    {
      "jobName": "سباك",
      "jobLocation": 0,
      "distanceKm": 0.0,
      "matchScore": 0.932
    }
  ]
}
```

## الربط مع الباك

السيناريو المنصوح به:

1. الفرونت يبعت للباك الأساسي: `POST /api/recommendation/jobs`.
2. الباك يحول الطلب لـ Python AI API: `POST http://localhost:5000/recommend`.
3. خدمة الـ AI ترجع `topMatches`.
4. الباك يرجع النتيجة للفرونت.

## Production

على السيرفر شغل الخدمة بـ `waitress` بدلا من Flask dev server:

```powershell
waitress-serve --host=0.0.0.0 --port=5000 ai_api:app
```
