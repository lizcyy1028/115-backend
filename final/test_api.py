"""服務的測試。用替身模型，不需要 API key，也不連外部網路。

執行（在 repo 根目錄）：final/.venv/bin/python -m unittest final.test_api -v
"""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

import harness
from final import database, main

CALL = {
    "id": "call_1",
    "type": "function",
    "function": {"name": "read_file", "arguments": '{"path": "notes.txt"}'},
}
ASK = (200, "tool_calls", {"role": "assistant", "content": None, "tool_calls": [CALL]})
ANSWER = (200, "stop", {"role": "assistant", "content": "完成"})


class ApiTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.enter(mock.patch.object(database, "DB_PATH", str(Path(folder.name) / "test.db")))
        self.enter(mock.patch.object(harness, "API_KEY", "key-123"))
        self.enter(contextlib.redirect_stdout(io.StringIO()))
        self.model = self.enter(mock.patch.object(harness, "call_model"))
        self.client = self.enter(TestClient(main.app))

    def enter(self, context):
        value = context.__enter__()
        self.addCleanup(context.__exit__, None, None, None)
        return value

    def submit(self, replies, **body):
        """送出任務並取回結果。TestClient 會等背景任務做完才返回。"""
        self.model.side_effect = replies
        response = self.client.post("/runs", json={"task": "測試", **body})
        self.assertEqual(response.status_code, 202)
        return self.client.get(response.headers["Location"]).json()

    def test_health(self):
        self.assertEqual(self.client.get("/health").status_code, 200)

    def test_run_is_saved_with_every_step(self):
        run = self.submit([ASK, ANSWER])
        self.assertEqual((run["status"], run["answer"]), ("finished", "完成"))
        self.assertEqual(
            [event["event"] for event in run["events"]],
            ["run_start", "model_request", "model_response", "tool_result"]
            + ["model_request", "model_response", "stop"],
        )
        self.assertEqual([row["id"] for row in self.client.get("/runs").json()], [run["id"]])

    def test_failures_are_saved(self):
        run = self.submit([harness.ModelError("Unauthorized", 401)])
        self.assertEqual((run["status"], run["stop_reason"]), ("failed", "model_error"))
        with self.assertLogs("uvicorn.error", "ERROR"):
            run = self.submit([RuntimeError("bug")])
        self.assertEqual((run["status"], run["stop_reason"]), ("failed", "crashed"))

    def test_dry_run(self):
        run = self.submit([ASK], dry_run=True)
        self.assertEqual((run["status"], run["stop_reason"]), ("finished", "dry_run"))
        self.assertNotIn("tool_result", [event["event"] for event in run["events"]])

    def test_bad_requests(self):
        for body in [{}, {"task": ""}, {"task": "   "}, {"task": 5}, {"task": "x" * 2001}]:
            with self.subTest(body=str(body)[:30]):
                self.assertEqual(self.client.post("/runs", json=body).status_code, 422)
        # 損壞的 Unicode 字元：曾經讓伺服器回 500
        broken = self.client.post("/runs", content='{"task": "\\ud800"}')
        self.assertEqual(broken.status_code, 422)
        self.assertEqual(self.client.get("/runs/999").status_code, 404)
        self.assertEqual(self.client.get("/runs/abc").status_code, 422)
        self.assertEqual(self.client.get(f"/runs/{2**70}").status_code, 422)
        self.assertEqual(self.client.get("/runs").json(), [])

    def test_missing_key_is_reported(self):
        with mock.patch.object(harness, "API_KEY", ""):
            self.assertEqual(self.client.post("/runs", json={"task": "x"}).status_code, 503)

    def test_api_key_is_not_saved(self):
        run = self.submit([ANSWER], task="我的 key 是 key-123")
        self.assertNotIn("key-123", str(run))

    def test_unfinished_runs_are_closed_on_restart(self):
        run_id = database.create_run("中斷的任務", False)
        database.start_run(run_id)
        database.init()
        self.assertEqual(database.get_run(run_id)["stop_reason"], "server_restarted")


if __name__ == "__main__":
    unittest.main()
