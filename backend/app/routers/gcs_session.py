# backend/app/routers/gcs_session.py (새 파일)

from fastapi import APIRouter, HTTPException, Depends, status
from app.services.gcs_manager import GCSManager
from app.schemas import UserResponse
from app.dependencies import get_current_user
from pydantic import BaseModel
from typing import Optional
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/gcs", tags=["GCS Session"])


class SessionStartResponse(BaseModel):
    status: str
    gcs_url: Optional[str] = None
    session_id: Optional[str] = None
    timeout: Optional[int] = None
    queue_info: Optional[dict] = None
    message: Optional[str] = None


class SessionEndRequest(BaseModel):
    session_id: str


@router.post("/session/start", response_model=SessionStartResponse)
async def start_gcs_session(
        current_user: UserResponse = Depends(get_current_user)
):
    """GCS 세션 시작"""
    try:
        result = GCSManager.get_available_gcs(current_user.id)

        if result:
            return SessionStartResponse(
                status="ready",
                gcs_url=result["ws_url"],
                session_id=result["session_id"],
                timeout=result["timeout"]
            )
        else:
            queue_info = GCSManager.get_queue_info()
            return SessionStartResponse(
                status="waiting",
                queue_info=queue_info,
                message=f"모든 GCS 서버가 사용 중입니다. ({queue_info['in_use']}/{queue_info['total']})"
            )
    except Exception as e:
        logger.error(f"❌ GCS 세션 시작 실패: {e}")
        raise HTTPException(status_code=500, detail="GCS 세션 시작 실패")


@router.post("/session/end")
async def end_gcs_session(
        request: SessionEndRequest,
        current_user: UserResponse = Depends(get_current_user)
):
    """GCS 세션 종료"""

    # 세션 정보 조회
    session_info = GCSManager.get_session_info(request.session_id)

    if not session_info:
        raise HTTPException(status_code=404, detail="세션을 찾을 수 없습니다")

    #  본인 세션인지 확인
    if session_info.get("user_id") != str(current_user.id):
        raise HTTPException(status_code=403, detail="본인의 세션만 종료할 수 있습니다")

    try:
        GCSManager.release_gcs(request.session_id)
        return {"status": "success"}
    except Exception as e:
        logger.error(f"❌ GCS 세션 종료 실패: {e}")
        raise HTTPException(status_code=500, detail="GCS 세션 종료 실패")


@router.get("/status")
async def get_gcs_status():
    """GCS 서버 상태 조회"""
    return GCSManager.get_queue_info()