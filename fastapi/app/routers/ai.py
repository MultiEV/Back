import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from fastapi import APIRouter, BackgroundTasks, HTTPException

from app.core.settings import CALLBACK_ENDPOINT
from app.schemas.ai import AiRequest
from app.services.backend_client import post_to_backend
from app.services.sac_scheduler import run_sac_day_ahead_schedule

RUNTIME_REQUEST_DIR = Path("/home/dgx_spark/Desktop/teamplay/scheduling/runtime_requests")

router = APIRouter(prefix="/ai", tags=["ai"])
logger = logging.getLogger(__name__)

latest_ai_request: Optional[Dict[str, Any]] = None
schedule_job_status: Dict[str, Any] = {}


def _run_and_callback(data: AiRequest) -> None:
    request_id = data.request_id
    schedule_job_status[request_id] = {"status": "running"}
    try:
        result = run_sac_day_ahead_schedule(data)
        schedule_job_status[request_id] = {"status": "done", "result": result}
        logger.info("SAC 파이프라인 완료: %s", request_id)
        post_to_backend(result, CALLBACK_ENDPOINT)
    except Exception as exc:
        schedule_job_status[request_id] = {"status": "error", "error": str(exc)}
        logger.error("SAC 파이프라인 실패: %s — %s", request_id, exc)
        try:
            error_payload = {
                "request_id": request_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "status": {"is_success": False, "error_code": 1, "message": str(exc)},
                "station_day_ahead_schedule": [],
            }
            post_to_backend(error_payload, CALLBACK_ENDPOINT)
        except Exception as cb_exc:
            logger.error("콜백 전송 실패: %s — %s", request_id, cb_exc)


_MIN_COUNTS = {
    "station_current_states": 5,
    "demand_past_demand_hourly": 950,
    "demand_past_weather_hourly": 168,
    "demand_forecast_short_term_hourly": 48,
    "pv_past_generation_hourly": 190,
    "pv_past_weather_hourly": 168,
    "pv_forecast_short_term_hourly": 48,
}


@router.post("/control")
def run_ai_control(data: AiRequest, background_tasks: BackgroundTasks) -> dict:
    errors = [
        f"{field}: expected at least {minimum}, got {len(getattr(data, field))}"
        for field, minimum in _MIN_COUNTS.items()
        if len(getattr(data, field)) < minimum
    ]
    if errors:
        logger.warning("데이터 부족으로 요청 거부 (%s): %s", data.request_id, errors)
        raise HTTPException(status_code=400, detail={"message": "insufficient data", "errors": errors})

    global latest_ai_request
    latest_ai_request = data.model_dump()
    runtime_json = RUNTIME_REQUEST_DIR / f"{data.request_id}.json"
    with runtime_json.open("w", encoding="utf-8") as f:
        json.dump(latest_ai_request, f, ensure_ascii=False, indent=2)
    schedule_job_status[data.request_id] = {"status": "accepted"}
    background_tasks.add_task(_run_and_callback, data)
    logger.info("스케줄 요청 수신, SAC 파이프라인 백그라운드 실행: %s", data.request_id)
    return {"status": "accepted", "request_id": data.request_id}


@router.get("/control/latest")
def get_latest_ai_request() -> dict:
    return {"latest_ai_request": latest_ai_request}


@router.get("/control/status")
def get_control_status(request_id: Optional[str] = None) -> dict:
    if request_id:
        return schedule_job_status.get(request_id, {"status": "not_found"})
    return schedule_job_status
