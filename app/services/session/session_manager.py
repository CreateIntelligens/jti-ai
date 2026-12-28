"""
Session 管理服務

職責：
1. Session CRUD
2. 狀態機管理

注意：目前使用記憶體存儲，生產環境應該換成 Redis
"""

from typing import Dict, List, Optional
from app.models.session import Session
from .session_state_mixin import SessionStateMixin
import logging

logger = logging.getLogger(__name__)


class SessionManager(SessionStateMixin):
    """Session 管理器（記憶體版本）"""

    def __init__(self):
        self._sessions: Dict[str, Session] = {}

    def create_session(self, language: str = "zh") -> Session:
        """建立新 session"""
        session = Session(language=language)
        self._sessions[session.session_id] = session
        logger.info(f"Created session: {session.session_id} (language={language})")
        return session

    def get_session(self, session_id: str) -> Optional[Session]:
        """取得 session"""
        session = self._sessions.get(session_id)
        if session is not None:
            return session
        logger.warning(f"Session not found: {session_id}")
        return None

    def update_session(self, session: Session) -> Session:
        """更新 session"""
        session.update_timestamp()
        self._sessions[session.session_id] = session
        logger.info(f"Updated session: {session.session_id}, step={session.step}")
        return session

    def delete_session(self, session_id: str) -> bool:
        """刪除 session"""
        session = self._sessions.pop(session_id, None)
        if session is None:
            return False
        logger.info(f"Deleted session: {session_id}")
        return True

    def rebuild_session_from_logs(
        self, session_id: str, logs: List[Dict], *, store_name: str
    ) -> Optional[Session]:
        """In-memory fallback — no persistent logs, always returns None."""
        return None

    # === 輔助方法 ===

    def get_all_sessions(self) -> list[Session]:
        """取得所有 sessions（測試用）"""
        return list(self._sessions.values())
