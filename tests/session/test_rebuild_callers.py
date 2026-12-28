"""每個重建 session 的呼叫端都要帶自己的 store_name，補題才不會用到別店的題庫。"""

import asyncio
from unittest.mock import MagicMock, create_autospec

import pytest
from fastapi import HTTPException

from tests.support.app_test_support import install_app_import_mocks

install_app_import_mocks()

from app.routers.hciot import chat as hciot_chat
from app.schemas.chat import ChatRequest
from app.services.general.managed_chat import ManagedChatConfig, ManagedChatService
from app.services.general.quiz_helpers import _get_or_rebuild_session
from app.services.quiz.config import (
    ESG_STORE_NAME,
    HCIOT_STORE_NAME,
    QuizFlowConfig,
)
from app.services.session.mongo_session_manager import MongoSessionManager

SESSION_ID = "session-1"


@pytest.fixture
def manager():
    # autospec 會檢查參數，漏帶 store_name 會丟 TypeError。
    # 重建回傳 None，流程會停在重建失敗，不會往下呼叫模型。
    manager = create_autospec(MongoSessionManager, instance=True)
    manager.rebuild_session_from_logs.return_value = None
    return manager


def _conversation_logger(log):
    conversation_logger = MagicMock()
    conversation_logger.delete_turns_from.return_value = 1
    conversation_logger.get_session_logs.return_value = [log]
    return conversation_logger


def _esg_quiz_config(manager, log):
    return QuizFlowConfig(
        session_manager_getter=lambda: manager,
        conversation_logger_getter=lambda: _conversation_logger(log),
        store_name=ESG_STORE_NAME,
        mode="esg",
    )


def test_expired_session_rebuild_uses_own_store(manager):
    log = {"mode": "esg"}
    manager.get_session.return_value = None

    assert _get_or_rebuild_session(SESSION_ID, _esg_quiz_config(manager, log)) is None

    manager.rebuild_session_from_logs.assert_called_once_with(
        SESSION_ID, [log], store_name=ESG_STORE_NAME
    )


def test_managed_chat_rollback_uses_own_store(manager):
    log = {"mode": "esg"}
    quiz = _esg_quiz_config(manager, log)
    service = ManagedChatService(
        ManagedChatConfig(
            app="esg",
            opening_messages={"zh": ""},
            session_manager_getter=quiz.session_manager_getter,
            conversation_logger_getter=quiz.conversation_logger_getter,
            agent=MagicMock(),
            quiz=quiz,
        )
    )
    manager.get_session.return_value = MagicMock(selected_questions=None)

    with pytest.raises(HTTPException):
        asyncio.run(
            service.send_message(
                ChatRequest(session_id=SESSION_ID, message="A", turn_number=2)
            )
        )

    manager.rebuild_session_from_logs.assert_called_once_with(
        SESSION_ID, [log], store_name=ESG_STORE_NAME
    )


def test_hciot_rollback_uses_own_store(manager, monkeypatch):
    log = {"mode": "hciot"}
    monkeypatch.setattr(hciot_chat, "_get_session_manager", lambda: manager)
    monkeypatch.setattr(
        hciot_chat, "_get_conversation_logger", lambda: _conversation_logger(log)
    )

    with pytest.raises(HTTPException):
        asyncio.run(
            hciot_chat.chat(
                ChatRequest(session_id=SESSION_ID, message="hi", turn_number=2)
            )
        )

    manager.rebuild_session_from_logs.assert_called_once_with(
        SESSION_ID, [log], store_name=HCIOT_STORE_NAME
    )
