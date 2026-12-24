"""服務的測試。用替身模型，不需要 API key，也不連外部網路。

執行（在 repo 根目錄）：final/.venv/bin/python -m unittest final.test_api -v
"""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

import harness
from final import auth, database, main, safe_http

CALL = {
    "id": "call_1",
    "type": "function",
    "function": {"name": "read_file", "arguments": '{"path": "notes.txt"}'},
}
ASK = (200, "tool_calls", {"role": "assistant", "content": None, "tool_calls": [CALL]})
ANSWER = (200, "stop", {"role": "assistant", "content": "完成"})


class ServiceTest(unittest.TestCase):
    """準備一個暫時的資料庫、替身模型，並以 alice 登入。"""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.enter(mock.patch.object(database, "DB_PATH", str(Path(folder.name) / "test.db")))
        self.enter(mock.patch.object(harness, "API_KEY", "key-123"))
        self.enter(mock.patch.object(auth, "SECRET", "s" * 32))
        self.log = self.enter(contextlib.redirect_stderr(io.StringIO()))
        self.model = self.enter(mock.patch.object(harness, "call_model"))
        self.client = self.enter(TestClient(main.app))
        self.client.headers.update(self.sign_up("alice"))

    def enter(self, context):
        value = context.__enter__()
        self.addCleanup(context.__exit__, None, None, None)
        return value

    def log_rows(self, event):
        rows = [json.loads(line) for line in self.log.getvalue().splitlines()]
        return [row for row in rows if row["event"] == event]

    def sign_up(self, username):
        """註冊並登入，回傳要帶的 Header。"""
        account = {"username": username, "password": "password-1"}
        self.assertEqual(self.client.post("/register", json=account).status_code, 201)
        token = self.client.post("/login", json=account).json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    def submit(self, replies, **body):
        """送出任務並取回結果。TestClient 會等背景任務做完才返回。"""
        self.model.side_effect = replies
        response = self.client.post("/runs", json={"task": "測試", **body})
        self.assertEqual(response.status_code, 202)
        return self.client.get(response.headers["Location"]).json()


class RunTest(ServiceTest):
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
        run = self.submit([RuntimeError("bug")])
        self.assertEqual((run["status"], run["stop_reason"]), ("failed", "crashed"))

    def test_dry_run(self):
        run = self.submit([ASK], dry_run=True)
        self.assertEqual((run["status"], run["stop_reason"]), ("finished", "dry_run"))
        self.assertNotIn("tool_result", [event["event"] for event in run["events"]])

    def test_bad_requests(self):
        for body in [{}, {"task": ""}, {"task": "   "}, {"task": 5}, {"task": "x" * 2001}, {"task": "x", "user_id": 2}]:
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
        run_id = database.create_run(1, "req", "中斷的任務", False)
        database.start_run(run_id)
        database.init()
        self.assertEqual(database.get_run(run_id)["stop_reason"], "server_restarted")

    def test_web_page(self):
        page = self.client.get("/")
        self.assertEqual(page.status_code, 200)
        self.assertIn("default-src 'self'", page.headers["Content-Security-Policy"])
        for name in ["app.js", "style.css"]:
            self.assertIn(f"/static/{name}", page.text)
            self.assertEqual(self.client.get(f"/static/{name}").status_code, 200)


class LogTest(ServiceTest):
    def test_one_request_id_connects_request_run_and_tools(self):
        run = self.submit([ASK, ANSWER])
        for event in ["request", "model_response", "tool_result", "run_finished"]:
            with self.subTest(event=event):
                self.assertIn(run["request_id"], [row["request_id"] for row in self.log_rows(event)])

    def test_crash_shows_only_an_id_to_the_client(self):
        with mock.patch.object(database, "list_runs", side_effect=RuntimeError("秘密細節")):
            response = self.client.get("/runs")
        self.assertEqual(response.status_code, 500)
        self.assertNotIn("秘密細節", response.text)
        error = self.log_rows("error")[0]
        self.assertIn("秘密細節", error["traceback"])
        self.assertEqual(error["request_id"], response.json()["request_id"])

    def test_log_has_no_secrets(self):
        self.submit([ANSWER], task="私人任務內容")
        token = self.client.headers["Authorization"].split()[1]
        for secret in ["私人任務內容", "password-1", token, "key-123"]:
            self.assertNotIn(secret, self.log.getvalue())


class AuthTest(ServiceTest):
    def assert_unauthorized(self, response):
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.headers["WWW-Authenticate"], "Bearer")

    def test_login_is_required(self):
        del self.client.headers["Authorization"]
        for method, path in [("GET", "/me"), ("GET", "/runs"), ("GET", "/runs/1"), ("POST", "/runs")]:
            with self.subTest(path=path, method=method):
                self.assert_unauthorized(self.client.request(method, path, json={"task": "x"}))

    def test_wrong_password_and_unknown_user_look_the_same(self):
        replies = [
            self.client.post("/login", json={"username": name, "password": "wrong-password"})
            for name in ("alice", "nobody")
        ]
        for reply in replies:
            self.assert_unauthorized(reply)
        self.assertEqual(replies[0].json(), replies[1].json())

    def test_bad_tokens(self):
        header, payload, signature = auth.issue_token(1).split(".")
        other = auth.issue_token(2).split(".")[1]
        with mock.patch.object(auth, "SECRET", "x" * 32):
            other_secret = auth.issue_token(1)
        cases = {
            "格式錯誤": "abc",
            "內容被換掉": f"{header}.{other}.{signature}",
            "沒有簽名": f"{header}.{payload}.",
            "別的密鑰": other_secret,
            "過期": auth.issue_token(1, seconds=-1),
            "使用者不存在": auth.issue_token(999),
        }
        for name, token in cases.items():
            with self.subTest(name):
                bearer = {"Authorization": f"Bearer {token}"}
                self.assert_unauthorized(self.client.get("/me", headers=bearer))

    def test_users_only_see_their_own_runs(self):
        run = self.submit([ANSWER])
        bob = self.sign_up("bob")
        self.assertEqual(self.client.get(f"/runs/{run['id']}", headers=bob).status_code, 403)
        self.assertEqual(self.client.get("/runs", headers=bob).json(), [])
        database.make_admin("bob")  # 不用重新登入，權限立刻生效
        self.assertEqual(self.client.get(f"/runs/{run['id']}", headers=bob).status_code, 200)
        self.assertEqual(self.client.get("/runs", headers=bob).json()[0]["username"], "alice")

    def test_register_rules(self):
        good = {"username": "carol", "password": "password-1"}
        self.assertEqual(self.client.post("/register", json={**good, "username": "ALICE"}).status_code, 409)
        for change in [{"username": "a b"}, {"username": "ab"}, {"password": "short"}, {"role": "admin"}]:
            with self.subTest(change=change):
                self.assertEqual(self.client.post("/register", json={**good, **change}).status_code, 422)

    def test_password_is_not_stored(self):
        stored = database.find_user("alice")["password_hash"]
        self.assertNotIn("password-1", stored)
        self.assertNotEqual(stored, auth.hash_password("password-1"))  # salt 不同，雜湊就不同


class SafeHttpTest(unittest.TestCase):
    def test_internal_addresses_are_denied(self):
        urls = [
            "http://127.0.0.1:11434/",
            "http://localhost/",
            "http://[::1]/",
            "http://[::ffff:127.0.0.1]/",
            "http://10.0.0.1/",
            "http://192.168.1.1/",
            "http://169.254.169.254/",
            "http://0.0.0.0/",
            "http://2130706433/",  # 127.0.0.1 的十進位寫法
            "http://127.0.0.1\\@example.com/",  # 不同程式對這個網址的解析不同
            "file:///etc/hosts",
        ]
        for url in urls:
            with self.subTest(url=url):
                self.assertIsNotNone(safe_http.guard_public_url({"url": url}))
        self.assertIsNone(safe_http.guard_public_url({"url": "https://1.1.1.1/"}))

    def test_service_uses_the_safe_version(self):
        self.assertIs(harness.TOOLS["http_get"]["guard"], safe_http.guard_public_url)
        self.assertIs(harness.TOOLS["http_get"]["handler"], safe_http.http_get)


if __name__ == "__main__":
    unittest.main()
