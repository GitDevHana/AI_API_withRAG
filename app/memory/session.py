"""
Redis 기반 대화 세션 관리

저장 구조:
  key   : session:{session_id}
  type  : Redis List
  value : JSON 직렬화된 메시지 [{"role": "user"|"assistant", "content": "..."}]
  TTL   : 기본 24시간 (설정 가능)

멀티턴 흐름:
  1. 요청 수신 → Redis에서 session_id로 기존 히스토리 로드
  2. 현재 질문을 히스토리에 추가
  3. LLM 호출 시 히스토리 포함 → 문맥 인식 답변 생성
  4. 답변을 히스토리에 저장 → 다음 턴에서 활용
"""

import json
import redis.asyncio as aioredis
from typing import Optional
from app.config import settings


class SessionManager:
    _client: Optional[aioredis.Redis] = None

    @classmethod
    def get_client(cls) -> aioredis.Redis:
        if cls._client is None:
            cls._client = aioredis.from_url(
                settings.redis_url,
                encoding="utf-8",
                decode_responses=True,
            )
        return cls._client

    @classmethod
    async def close(cls) -> None:
        if cls._client:
            await cls._client.aclose()
            cls._client = None

    @classmethod
    def _key(cls, session_id: str) -> str:
        return f"session:{session_id}"

    @classmethod
    async def load_history(cls, session_id: str) -> list[dict]:
        """Redis에서 대화 히스토리 로드. 없으면 빈 리스트 반환."""
        client = cls.get_client()
        raw = await client.lrange(cls._key(session_id), 0, -1)
        return [json.loads(msg) for msg in raw]

    @classmethod
    async def append_message(
        cls,
        session_id: str,
        role: str,
        content: str,
        ttl: int = 86400,  # 24시간
    ) -> None:
        """메시지 1개를 히스토리에 추가하고 TTL 갱신."""
        client = cls.get_client()
        key = cls._key(session_id)
        message = json.dumps({"role": role, "content": content}, ensure_ascii=False)
        await client.rpush(key, message)
        await client.expire(key, ttl)

    @classmethod
    async def save_turn(
        cls,
        session_id: str,
        user_message: str,
        assistant_message: str,
        ttl: int = 86400,
    ) -> None:
        """user / assistant 메시지를 한 턴으로 함께 저장."""
        await cls.append_message(session_id, "user", user_message, ttl)
        await cls.append_message(session_id, "assistant", assistant_message, ttl)

    @classmethod
    async def delete_session(cls, session_id: str) -> None:
        """세션 삭제."""
        await cls.get_client().delete(cls._key(session_id))

    @classmethod
    async def get_ttl(cls, session_id: str) -> int:
        """남은 TTL 반환 (초). 키 없으면 -2."""
        return await cls.get_client().ttl(cls._key(session_id))
