import json
import subprocess
import sys
import traceback
from datetime import datetime
from pathlib import Path
from typing import Any, Dict

from fastapi import HTTPException

from app.schemas.ai import AiRequest


SCHEDULING_DIR = Path("/home/dgx_spark/Desktop/teamplay/scheduling")
PIPELINE_SCRIPT = SCHEDULING_DIR / "src" / "05_run_scheduling_pipeline_v2_llm.py"
RUNTIME_REQUEST_DIR = SCHEDULING_DIR / "runtime_requests"
OUTPUT_ROOT = SCHEDULING_DIR / "output"

RUNTIME_REQUEST_DIR.mkdir(parents=True, exist_ok=True)


def run_sac_day_ahead_schedule(data: AiRequest) -> Dict[str, Any]:
    """
    Backend request JSON을 저장한 뒤 scheduling pipeline을 실행하고,
    최종 day-ahead schedule JSON을 반환한다.
    """
    if not PIPELINE_SCRIPT.exists():
        raise HTTPException(
            status_code=500,
            detail={"message": f"Pipeline script not found: {PIPELINE_SCRIPT}"},
        )

    request_id = data.request_id or "backend-request-" + datetime.now().strftime("%Y%m%d-%H%M%S")
    payload = data.model_dump()

    # 전처리 스크립트가 "stations" 키를 사용하므로 별칭 추가
    payload["stations"] = payload.get("station_current_states", [])

    runtime_json = RUNTIME_REQUEST_DIR / f"{request_id}.json"
    with runtime_json.open("w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    cmd = [
        sys.executable,
        str(PIPELINE_SCRIPT),
        "--input-json", str(runtime_json),
        "--output-root", str(OUTPUT_ROOT),
    ]

    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=300,
        )
    except subprocess.TimeoutExpired as exc:
        raise HTTPException(
            status_code=500,
            detail={"message": "Scheduling pipeline timed out (300 s)"},
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail={
                "message": "Failed to launch scheduling pipeline",
                "error": str(exc),
                "traceback": traceback.format_exc(),
            },
        ) from exc

    if proc.returncode != 0:
        raise HTTPException(
            status_code=500,
            detail={
                "message": "Scheduling pipeline failed",
                "returncode": proc.returncode,
                "stdout": proc.stdout[-3000:] if proc.stdout else "",
                "stderr": proc.stderr[-3000:] if proc.stderr else "",
            },
        )

    # stdout 마지막 줄에서 run_dir 파싱
    run_dir: Path | None = None
    for line in proc.stdout.splitlines():
        if line.startswith("RUN DIR"):
            run_dir = Path(line.split(":", 1)[1].strip())
            break

    # fallback: output_root 안에서 가장 최신 디렉터리
    if run_dir is None or not run_dir.exists():
        candidates = sorted(OUTPUT_ROOT.glob(f"*_{request_id}"), reverse=True)
        if not candidates:
            candidates = sorted(OUTPUT_ROOT.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True)
        run_dir = candidates[0] if candidates else None

    if run_dir is None:
        raise HTTPException(
            status_code=500,
            detail={"message": "Pipeline succeeded but output directory not found"},
        )

    # v2 파이프라인은 05_llm_summary/ai_schedule_response_with_llm.json이 최종 결과물
    response_json = run_dir / "05_llm_summary" / "ai_schedule_response_with_llm.json"
    if not response_json.exists():
        # LLM 단계 실패 시 04_final_response 결과로 fallback
        fallback_json = run_dir / "04_final_response" / "ai_schedule_response.json"
        if fallback_json.exists():
            response_json = fallback_json
        else:
            raise HTTPException(
                status_code=500,
                detail={
                    "message": "Pipeline succeeded but response JSON not found",
                    "expected": str(response_json),
                    "fallback": str(fallback_json),
                },
            )

    with response_json.open("r", encoding="utf-8") as f:
        return json.load(f)
