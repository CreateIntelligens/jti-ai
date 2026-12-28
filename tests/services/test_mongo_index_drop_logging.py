"""舊索引刪不掉時要留下 warning，且不能擋住啟動。"""

import importlib
import logging
import sys
from collections import defaultdict
from unittest.mock import MagicMock

import pytest
from pymongo.errors import OperationFailure

INDEX_NOT_FOUND = 27
UNAUTHORIZED = 13


@pytest.fixture
def mongo_client(monkeypatch):
    """載入真正的模組：其他測試會在 sys.modules 放 mock，結束後要還原。"""
    import app.services

    name = "app.services.mongo_client"
    # 先記下原值，monkeypatch 才會在測試後把模組與 package 屬性都還原
    monkeypatch.setattr(app.services, "mongo_client", None, raising=False)
    monkeypatch.delitem(sys.modules, name, raising=False)
    module = importlib.import_module(name)
    monkeypatch.setitem(sys.modules, name, module)
    return module


def _collection(name, indexes=None, drop_error=None):
    collection = MagicMock()
    collection.name = name
    collection.index_information.return_value = indexes or {}
    collection.drop_index.side_effect = drop_error
    return collection


def _drop_quiz_index(mongo_client, error):
    collection = _collection(
        "quiz_results",
        {"legacy_unique": {"key": [("language", 1), ("quiz_id", 1)], "unique": True}},
        error,
    )
    mongo_client._drop_legacy_uniques_without_store_name(collection)
    return collection


def _drop_knowledge_index(mongo_client, error):
    collection = _collection(
        "knowledge_files",
        {"legacy_unique": {"key": [("language", 1), ("filename", 1)], "unique": True}},
        error,
    )
    collection.update_many.return_value.modified_count = 0
    collections = defaultdict(lambda: _collection("other"), knowledge_files=collection)
    db = MagicMock()
    db.__getitem__.side_effect = lambda name: collections[name]
    instance = object.__new__(mongo_client.MongoDBClient)
    instance._client = {mongo_client.JTI_DB_NAME: db}
    instance._initialize_collections()
    # 刪除失敗後仍要繼續建立新的索引
    assert collection.create_index.call_count == 3
    return collection


@pytest.mark.parametrize("drop", [_drop_quiz_index, _drop_knowledge_index])
def test_failed_drop_logs_collection_and_index(mongo_client, drop, caplog):
    with caplog.at_level(logging.WARNING, logger=mongo_client.logger.name):
        collection = drop(mongo_client, OperationFailure("not authorized", UNAUTHORIZED))

    collection.drop_index.assert_called_once_with("legacy_unique")
    messages = [r.getMessage() for r in caplog.records if "legacy_unique" in r.getMessage()]
    assert len(messages) == 1
    assert collection.name in messages[0]
    assert "not authorized" in messages[0]


@pytest.mark.parametrize("drop", [_drop_quiz_index, _drop_knowledge_index])
def test_index_already_dropped_by_another_worker_is_not_a_warning(mongo_client, drop, caplog):
    with caplog.at_level(logging.WARNING, logger=mongo_client.logger.name):
        collection = drop(mongo_client, OperationFailure("index not found", INDEX_NOT_FOUND))

    collection.drop_index.assert_called_once_with("legacy_unique")
    assert not [r for r in caplog.records if "legacy_unique" in r.getMessage()]
