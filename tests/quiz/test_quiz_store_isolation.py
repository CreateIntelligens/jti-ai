"""題庫與測驗結果依 store 隔離，需要真的 MongoDB。

設定 JTI_INDEX_TEST_MONGO_URI 指向可丟棄的資料庫才會執行。刻意不讀 MONGODB_URI：
那是正式服務用的變數，測試會寫入與刪除資料。
"""

import os
import unittest
import uuid
from unittest.mock import patch

from pymongo import MongoClient

from app.services.jti import quiz_bank_store, quiz_results_store

TEST_MONGO_URI = os.getenv("JTI_INDEX_TEST_MONGO_URI")


@unittest.skipUnless(TEST_MONGO_URI, "JTI_INDEX_TEST_MONGO_URI is not set")
class TestQuizStoreIsolation(unittest.TestCase):
    def setUp(self):
        client = MongoClient(TEST_MONGO_URI, serverSelectionTimeoutMS=5000)
        self.addCleanup(client.close)
        db_name = "test_quiz_isolation_" + uuid.uuid4().hex
        self.addCleanup(client.drop_database, db_name)

        with (
            patch.object(quiz_bank_store, "get_mongo_db", lambda _: client[db_name]),
            patch.object(quiz_results_store, "get_mongo_db", lambda _: client[db_name]),
        ):
            self.bank_store = quiz_bank_store.QuizBankStore()
            self.results_store = quiz_results_store.QuizResultsStore()

    def test_bank_store_isolation(self):
        # Create bank in store 1
        bank_1 = self.bank_store.create_bank("zh", "Bank 1", store_name="test_store_1", clone_default=False)
        # Create bank in store 2 with same details
        bank_2 = self.bank_store.create_bank("zh", "Bank 2", store_name="test_store_2", clone_default=False)

        # Check banks list for each store
        banks_1 = self.bank_store.list_banks("zh", store_name="test_store_1")
        banks_2 = self.bank_store.list_banks("zh", store_name="test_store_2")

        self.assertEqual(len(banks_1), 1)
        self.assertEqual(banks_1[0]["name"], "Bank 1")

        self.assertEqual(len(banks_2), 1)
        self.assertEqual(banks_2[0]["name"], "Bank 2")

    def test_results_store_isolation(self):
        # Create set in store 1
        set_1 = self.results_store.create_set("zh", "Set 1", store_name="test_store_1")
        set_2 = self.results_store.create_set("zh", "Set 2", store_name="test_store_2")

        sets_1 = self.results_store.list_sets("zh", store_name="test_store_1")
        sets_2 = self.results_store.list_sets("zh", store_name="test_store_2")

        self.assertEqual(len(sets_1), 1)
        self.assertEqual(sets_1[0]["name"], "Set 1")

        self.assertEqual(len(sets_2), 1)
        self.assertEqual(sets_2[0]["name"], "Set 2")
