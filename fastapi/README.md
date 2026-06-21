# AI Server — EV 충전소 에너지 관리 스케줄링 서버

FastAPI 기반의 AI 추론 서버로, 다수의 EV 충전 스테이션에 대해 **익일(Day-Ahead) ESS 충·방전 스케줄**을 산출합니다.  
Spring Boot 백엔드로부터 요청을 수신하고, SAC(Soft Actor-Critic) 강화학습 파이프라인을 실행한 뒤 결과를 콜백으로 반환합니다.

---

## 시스템 아키텍처

```
Spring Boot Backend
        │  POST /ai/control (스케줄 요청)
        ▼
  ┌─────────────┐
  │  FastAPI    │  ← 요청 검증 (Pydantic)
  │  AI Server  │  → BackgroundTask 큐잉
  └──────┬──────┘
         │ subprocess
         ▼
  SAC Scheduling Pipeline (Python)
  ├── 수요 예측 (과거 전력 소비 + 기상 데이터)
  ├── PV 발전량 예측
  ├── TOU 요금 최적화
  └── ESS 충·방전 계획 생성
         │
         ▼ 결과 JSON
  ┌─────────────┐
  │  FastAPI    │  → POST /ai/result (콜백)
  └─────────────┘
        │
Spring Boot Backend
```

---

## 주요 기능

| 기능 | 설명 |
|------|------|
| **Day-Ahead 스케줄링** | 24시간 단위 ESS 충·방전 계획 산출 |
| **다중 스테이션 지원** | 여러 EV 충전 스테이션의 SOC 상태를 동시에 관리 |
| **비동기 처리** | BackgroundTasks로 장시간 파이프라인을 논블로킹 실행 |
| **콜백 응답** | 파이프라인 완료 후 Spring 백엔드에 결과 자동 전송 |
| **입력 검증** | 수요·기상·PV 데이터 최소 수량 검증 후 거부 |
| **상태 조회** | 요청별 실행 상태(accepted / running / done / error) 조회 |

---

## 기술 스택

- **Python 3.11+**
- **FastAPI** — REST API 프레임워크
- **Pydantic v2** — 요청/응답 스키마 검증
- **Uvicorn** — ASGI 서버
- **subprocess** — SAC 파이프라인 실행

---

## 디렉토리 구조

```
fastapi/
├── main.py                  # 레거시 엔트리포인트 (app.main:app 위임)
├── requirements.txt
└── app/
    ├── main.py              # FastAPI 앱 생성 및 라우터 등록
    ├── core/
    │   └── settings.py      # 환경변수 (BACKEND_URL, CALLBACK_ENDPOINT)
    ├── routers/
    │   ├── ai.py            # /ai/control 엔드포인트
    │   ├── backend.py       # /backend/receive, /backend/schedule 엔드포인트
    │   └── health.py        # /health 헬스체크
    ├── schemas/
    │   ├── ai.py            # AiRequest / AiResponse Pydantic 모델
    │   └── backend.py       # 백엔드 송수신 모델
    └── services/
        ├── sac_scheduler.py     # SAC 파이프라인 subprocess 실행
        ├── ai_scheduler.py      # 규칙 기반 폴백 스케줄러
        └── backend_client.py    # 백엔드 HTTP 콜백 클라이언트
```

---

## API 엔드포인트

### AI 스케줄링

| Method | Path | 설명 |
|--------|------|------|
| `POST` | `/ai/control` | 스케줄 요청 수신 및 파이프라인 실행 |
| `GET` | `/ai/control/latest` | 가장 최근 수신 요청 조회 |
| `GET` | `/ai/control/status` | 전체 또는 특정 요청의 실행 상태 조회 |

### 백엔드 연동

| Method | Path | 설명 |
|--------|------|------|
| `POST` | `/backend/receive` | 백엔드 수신 데이터 저장 |
| `POST` | `/backend/schedule` | 백엔드 트리거로 SAC 파이프라인 실행 |
| `GET` | `/backend/schedule/status` | 스케줄 실행 상태 조회 |
| `POST` | `/backend/send` | AI 서버 → 백엔드 수동 데이터 전송 |

### 헬스체크

| Method | Path | 설명 |
|--------|------|------|
| `GET` | `/health` | 서버 상태 확인 |

---

## 요청 데이터 구조 (`POST /ai/control`)

```json
{
  "request_id": "req-20240601-001",
  "schedule_target_date": "2024-06-02",
  "schedule_horizon_hours": 24,
  "station_current_states": [
    { "station_name": "station_1", "soc": 0.65 }
  ],
  "demand_past_demand_hourly": [...],   // 최소 950건
  "demand_past_weather_hourly": [...],  // 최소 168건
  "demand_forecast_short_term_hourly": [...], // 최소 48건
  "pv_past_generation_hourly": [...],   // 최소 190건
  "pv_past_weather_hourly": [...],      // 최소 168건
  "pv_forecast_short_term_hourly": [...], // 최소 48건
  "ess_constraints": {
    "ess_max_discharge_kw": 50.0,
    "ess_max_charge_kw": 50.0,
    "ess_capacity_kwh_per_station": 100.0,
    "ess_min_soc": 0.1,
    "ess_max_soc": 0.9
  },
  "tou_price_hourly": [...]
}
```

### 응답

```json
{
  "request_id": "req-20240601-001",
  "timestamp": "2024-06-01T12:00:00Z",
  "status": { "is_success": true, "error_code": 0, "message": "AI scheduling completed" },
  "station_day_ahead_schedule": [
    {
      "station_id": "station_1",
      "hourly_plan": [
        {
          "hour": 0,
          "essMode": "charge",
          "essPower": 5.0,
          "gridUsage": 5.0,
          "pvPriority": 0.4,
          "transfer": []
        }
      ]
    }
  ]
}
```

---

## 실행 방법

### 환경 변수

```bash
export BACKEND_URL=http://<spring-backend-host>:8080
export CALLBACK_ENDPOINT=/ai/result
```

### 로컬 실행

```bash
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### API 문서

서버 실행 후 `http://localhost:8000/docs` 에서 Swagger UI 확인 가능

---

## 데이터 흐름

```
1. Spring Backend → POST /ai/control
        │
2. Pydantic 검증 (데이터 최소 수량 체크)
        │
3. 요청 JSON 파일 저장 (runtime_requests/{request_id}.json)
        │
4. BackgroundTask 등록 → 즉시 202 응답 반환
        │
5. SAC 파이프라인 subprocess 실행 (최대 300초)
        │
6. 결과 JSON 파싱 (05_llm_summary/ai_schedule_response_with_llm.json)
        │
7. POST {BACKEND_URL}/ai/result (콜백)
```

---

## 관련 서버

- **Spring Boot Backend**: [`/spring`](../spring) — 사용자 요청 처리 및 스케줄 트리거
