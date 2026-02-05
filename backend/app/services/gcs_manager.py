# backend/app/services/gcs_manager.py

"""
GCS 서버 세션 관리

기존 redis_client를 재사용하여 GCS 서버 할당/해제를 관리합니다.
"""

from app.utils.redis_client import redis_client
from typing import Optional, Dict, List
import uuid
import time
import logging

logger = logging.getLogger(__name__)


class GCSManager:
    """
    GCS 서버 세션 관리 클래스

    Redis 키 구조:
    - gcs:lock:{server}         -> session_id (락)
    - gcs:session:{session_id}  -> {user_id, server, started_at} (세션 정보)
    """

    # GCS 서버 목록 (나중에 config로 이동)
    GCS_SERVERS: List[str] = ["localhost:5089"]
    SESSION_TIMEOUT: int = 1200  # 20분

    @classmethod
    def get_available_gcs(cls, user_id: int) -> Optional[Dict]:
        """
        사용 가능한 GCS 서버 찾기

        Args:
            user_id: 사용자 ID

        Returns:
            {
                "server": "localhost:5089",
                "session_id": "uuid-xxx",
                "ws_url": "ws://localhost:5089"
            }
            또는 None (모두 사용 중)
        """
        try:
            for server in cls.GCS_SERVERS:
                lock_key = f"gcs:lock:{server}"
                session_id = str(uuid.uuid4())

                # 락 획득 시도
                acquired = redis_client.set(
                    lock_key,
                    session_id,
                    nx=True,  # 없을 때만 생성
                    ex=cls.SESSION_TIMEOUT
                )

                if acquired:
                    # 세션 정보 저장
                    session_key = f"gcs:session:{session_id}"
                    session_data = {
                        "user_id": str(user_id),
                        "server": server,
                        "started_at": str(time.time())
                    }

                    redis_client.hmset(session_key, session_data)
                    redis_client.expire(session_key, cls.SESSION_TIMEOUT)

                    logger.info(f"✅ GCS 할당 성공: user={user_id}, server={server}, session={session_id}")

                    return {
                        "server": server,
                        "session_id": session_id,
                        "ws_url": f"ws://{server}",
                        "timeout": cls.SESSION_TIMEOUT
                    }

            # 모두 사용 중
            logger.warning(f"⏳ 모든 GCS 사용 중: user={user_id}")
            return None

        except Exception as e:
            logger.error(f"❌ GCS 할당 실패: user={user_id}, error={e}")
            return None

    @classmethod
    def release_gcs(cls, session_id: str) -> bool:
        """
        GCS 락 해제

        Args:
            session_id: 세션 ID

        Returns:
            True: 해제 성공
            False: 세션이 없거나 실패
        """
        try:
            session_key = f"gcs:session:{session_id}"
            session_data = redis_client.hgetall(session_key)

            if not session_data:
                logger.warning(f"⚠️ 세션 없음: {session_id}")
                return False

            server = session_data.get("server")
            user_id = session_data.get("user_id")

            if not server:
                logger.warning(f"⚠️ 서버 정보 없음: {session_id}")
                return False

            # 락 해제
            lock_key = f"gcs:lock:{server}"
            redis_client.delete(lock_key)
            redis_client.delete(session_key)

            logger.info(f"✅ GCS 해제 성공: user={user_id}, server={server}, session={session_id}")
            return True

        except Exception as e:
            logger.error(f"❌ GCS 해제 실패: session={session_id}, error={e}")
            return False

    @classmethod
    def get_queue_info(cls) -> Dict:
        """
        대기열 정보 조회

        Returns:
            {
                "total": 1,
                "available": 0,
                "in_use": 1
            }
        """
        try:
            total_servers = len(cls.GCS_SERVERS)
            used_servers = 0

            for server in cls.GCS_SERVERS:
                lock_key = f"gcs:lock:{server}"
                if redis_client.exists(lock_key):
                    used_servers += 1

            return {
                "total": total_servers,
                "available": total_servers - used_servers,
                "in_use": used_servers
            }

        except Exception as e:
            logger.error(f"❌ 대기열 정보 조회 실패: {e}")
            return {"total": 0, "available": 0, "in_use": 0}

    @classmethod
    def extend_session(cls, session_id: str) -> bool:
        """
        세션 타임아웃 연장 (긴 시뮬레이션용)

        Args:
            session_id: 세션 ID

        Returns:
            True: 연장 성공
            False: 세션이 없거나 실패
        """
        try:
            session_key = f"gcs:session:{session_id}"
            session_data = redis_client.hgetall(session_key)

            if not session_data:
                logger.warning(f"⚠️ 세션 없음: {session_id}")
                return False

            server = session_data.get("server")
            lock_key = f"gcs:lock:{server}"

            # 타임아웃 연장
            redis_client.expire(lock_key, cls.SESSION_TIMEOUT)
            redis_client.expire(session_key, cls.SESSION_TIMEOUT)

            logger.info(f"✅ 세션 연장: session={session_id}")
            return True

        except Exception as e:
            logger.error(f"❌ 세션 연장 실패: session={session_id}, error={e}")
            return False

    @classmethod
    def get_session_info(cls, session_id: str) -> Optional[Dict]:
        """세션 정보 조회 (디버깅용)"""
        try:
            session_key = f"gcs:session:{session_id}"
            session_data = redis_client.hgetall(session_key)

            if session_data:
                return dict(session_data)
            return None

        except Exception as e:
            logger.error(f"❌ 세션 정보 조회 실패: {session_id}, error={e}")
            return None


# 테스트 코드
if __name__ == "__main__":
    print("🔧 GCS Manager 테스트 시작...")

    # 1. 첫 번째 할당
    result1 = GCSManager.get_available_gcs(user_id=1)
    print(f"1️⃣ 첫 번째 할당: {result1}")

    # 2. 두 번째 할당 (실패해야 함)
    result2 = GCSManager.get_available_gcs(user_id=2)
    print(f"2️⃣ 두 번째 할당: {result2}")

    # 3. 대기열 정보
    queue_info = GCSManager.get_queue_info()
    print(f"3️⃣ 대기열 정보: {queue_info}")

    # 4. 세션 정보
    if result1:
        session_info = GCSManager.get_session_info(result1["session_id"])
        print(f"4️⃣ 세션 정보: {session_info}")

    # 5. 세션 연장
    if result1:
        extended = GCSManager.extend_session(result1["session_id"])
        print(f"5️⃣ 세션 연장: {extended}")

    # 6. 해제
    if result1:
        released = GCSManager.release_gcs(result1["session_id"])
        print(f"6️⃣ 해제: {released}")

    # 7. 다시 할당 (성공해야 함)
    result3 = GCSManager.get_available_gcs(user_id=2)
    print(f"7️⃣ 재할당: {result3}")

    # 정리
    if result3:
        GCSManager.release_gcs(result3["session_id"])

    print("✅ 테스트 완료!")