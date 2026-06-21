import json
from urllib import error, request

from fastapi import HTTPException

from app.core.settings import BACKEND_URL


def post_to_backend(payload: dict, endpoint: str) -> dict:
    """AI 서버에서 백엔드로 JSON payload를 전송한다."""
    target_url = f"{BACKEND_URL.rstrip('/')}/{endpoint.lstrip('/')}"
    body = json.dumps(payload).encode("utf-8")
    req = request.Request(
        target_url,
        data=body,
        method="POST",
        headers={"Content-Type": "application/json"},
    )

    try:
        with request.urlopen(req, timeout=10) as response:
            response_body = response.read().decode("utf-8")
            return {
                "status": "sent",
                "target_url": target_url,
                "backend_status_code": response.status,
                "backend_response": response_body,
            }
    except error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="ignore")
        raise HTTPException(
            status_code=exc.code,
            detail=f"Backend HTTP error: {detail or str(exc)}",
        ) from exc
    except error.URLError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Failed to reach backend: {exc.reason}",
        ) from exc
