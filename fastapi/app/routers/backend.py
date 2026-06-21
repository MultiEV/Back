import logging
from typing import Any, Dict, Optional

from fastapi import APIRouter, BackgroundTasks

from app.core.settings import CALLBACK_ENDPOINT
from app.schemas.ai import AiRequest
from app.schemas.backend import BackendIncomingData, BackendOutgoingData
from app.services.backend_client import post_to_backend
from app.services.sac_scheduler import run_sac_day_ahead_schedule

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/backend", tags=["backend"])

latest_backend_data: Dict[str, Any] = {}
schedule_job_status: Dict[str, Any] = {}


@router.post("/receive")
def receive_from_backend(data: BackendIncomingData) -> dict:
    """백엔드에서 보내는 데이터를 수신한다."""
    global latest_backend_data
    latest_backend_data = data.model_dump()
    return {"status": "received", "stored": latest_backend_data}


@router.get("/receive/latest")
def get_latest_received_data() -> dict:
    """최근 백엔드 수신 데이터를 조회한다."""
    return {"latest_backend_data": latest_backend_data}


@router.post("/send")
def send_to_backend(data: BackendOutgoingData) -> dict:
    """AI 서버에서 백엔드로 데이터를 전송한다."""
    return post_to_backend(payload=data.payload, endpoint=data.endpoint)


def _run_schedule_in_background(data: AiRequest) -> None:
    request_id = data.request_id
    schedule_job_status[request_id] = {"status": "running"}
    logger.info("SAC 스케줄 파이프라인 시작: %s", request_id)
    try:
        result = run_sac_day_ahead_schedule(data)
        schedule_job_status[request_id] = {"status": "done", "result": result}
        logger.info("SAC 스케줄 파이프라인 완료: %s", request_id)
        _send_callback(request_id, CALLBACK_ENDPOINT, success=True, payload=result)
    except Exception as exc:
        schedule_job_status[request_id] = {"status": "error", "error": str(exc)}
        logger.error("SAC 스케줄 파이프라인 실패: %s — %s", request_id, exc)
        _send_callback(request_id, CALLBACK_ENDPOINT, success=False, payload={"error": str(exc)})


def _send_callback(request_id: str, endpoint: str, success: bool, payload: dict) -> None:
    body = {"request_id": request_id, "success": success, "data": payload}
    try:
        result = post_to_backend(payload=body, endpoint=endpoint)
        logger.info("콜백 전송 완료: %s → %s (status %s)", request_id, endpoint, result.get("backend_status_code"))
    except Exception as exc:
        logger.error("콜백 전송 실패: %s → %s — %s", request_id, endpoint, exc)


@router.post("/schedule")
def trigger_scheduled_run(data: AiRequest, background_tasks: BackgroundTasks) -> dict:
    """백엔드 스케줄 트리거 수신 시 SAC 모델을 백그라운드로 실행한다."""
    schedule_job_status[data.request_id] = {"status": "accepted"}
    background_tasks.add_task(_run_schedule_in_background, data)
    logger.info("스케줄 트리거 수신, 백그라운드 실행 예약: %s", data.request_id)
    return {"status": "accepted", "request_id": data.request_id}


@router.get("/schedule/status")
def get_schedule_status(request_id: Optional[str] = None) -> dict:
    """스케줄 실행 상태를 조회한다. request_id 미지정 시 전체 반환."""
    if request_id:
        return schedule_job_status.get(request_id, {"status": "not_found"})
    return schedule_job_status
