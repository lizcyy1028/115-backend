"""harness.py 的測試。用替身模型，不需要 API key，也不連外部網路。

執行：python -m unittest test_harness -v
"""

import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import harness


def ask(name, arguments):
    """替身模型的一次回應：要求一個工具。"""
    call = {"id": "call_1", "type": "function", "function": {"name": name, "arguments": arguments}}
    return 200, "tool_calls", {"role": "assistant", "content": None, "tool_calls": [call]}


ANSWER = (200, "stop", {"role": "assistant", "content": "完成"})


class HarnessTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.workspace = self.root / "workspace"
        self.workspace.mkdir()
        (self.workspace / "a.txt").write_text("hello", encoding="utf-8")
        (self.root / "secret.txt").write_text("secret", encoding="utf-8")
        for name, value in {"WORKSPACE": self.workspace, "MAX_STEPS": 3, "API_KEY": "key-123"}.items():
            patcher = mock.patch.object(harness, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def run_with(self, replies, task="測試", **options):
        """照順序使用替身回應，回傳 (停止原因, trace 的每一行)。"""
        trace = harness.Trace(self.root / "trace.jsonl")
        with mock.patch.object(harness, "call_model", side_effect=replies):
            with contextlib.redirect_stdout(io.StringIO()):
                reason = harness.run(task, trace, **options)
        lines = trace.path.read_text(encoding="utf-8").splitlines()
        return reason, [json.loads(line) for line in lines]

    def test_tool_result_reaches_next_request(self):
        reason, rows = self.run_with([ask("read_file", '{"path": "a.txt"}'), ANSWER])
        self.assertEqual(reason, "no_tool_calls")
        second = [row for row in rows if row["event"] == "model_request"][1]
        self.assertEqual([m["role"] for m in second["new_messages"]], ["assistant", "tool"])
        self.assertIn("hello", second["new_messages"][1]["content"])

    def test_paths_outside_workspace_are_denied(self):
        os.symlink(self.root / "secret.txt", self.workspace / "link")
        for path in ["../secret.txt", str(self.root / "secret.txt"), "link", "a\0b"]:
            with self.subTest(path=path):
                _, error = harness.check("read_file", json.dumps({"path": path}))
                self.assertEqual(error["error"]["type"], "permission_denied")

    def test_bad_calls_become_errors(self):
        cases = [
            ("rm", "{}", "unknown_tool"),
            ("http_get", "{", "bad_arguments_json"),
            ("http_get", None, "bad_arguments_json"),
            ("http_get", "{}", "missing_argument"),
            ("read_file", '{"path": 5}', "bad_argument_type"),
            ("http_get", '{"url": "file:///etc/hosts"}', "permission_denied"),
        ]
        for name, arguments, expected in cases:
            with self.subTest(expected=expected, arguments=arguments):
                self.assertEqual(harness.check(name, arguments)[1]["error"]["type"], expected)

    def test_dry_run_does_not_execute(self):
        with mock.patch.object(harness, "execute") as execute:
            reason, rows = self.run_with([ask("read_file", '{"path": "a.txt"}')], dry_run=True)
        execute.assert_not_called()
        self.assertEqual(reason, "dry_run")
        self.assertEqual(rows[-2]["plan"], "would_execute")

    def test_max_steps(self):
        reason, rows = self.run_with([ask("read_file", '{"path": "a.txt"}')] * 3)
        self.assertEqual((reason, rows[-1]["step"]), ("max_steps", 3))

    def test_model_error_and_interrupt_still_write_stop(self):
        reason, rows = self.run_with([harness.ModelError("Unauthorized", 401)])
        self.assertEqual((reason, rows[-1]["status"]), ("model_error", 401))
        reason, rows = self.run_with([KeyboardInterrupt()])
        self.assertEqual((reason, rows[-1]["event"]), ("interrupted", "stop"))

    def test_api_key_is_not_written(self):
        _, rows = self.run_with([ANSWER], task="我的 key 是 key-123")
        self.assertEqual(rows[0]["task"], "我的 key 是 ***")

    def test_redaction_keeps_trace_readable(self):
        with mock.patch.object(harness, "API_KEY", "1"):  # 很短的 key 也不能破壞 JSON 格式
            _, rows = self.run_with([ANSWER], task="第 1 題")
        self.assertEqual(rows[0]["task"], "第 *** 題")

    def test_malformed_model_replies_become_model_errors(self):
        messages = [
            None,
            {"tool_calls": "abc"},
            {"tool_calls": [{"id": "call_1"}]},
            {"tool_calls": [{"function": {"name": "read_file", "arguments": "{}"}}]},
        ]
        for message in messages:
            response = mock.Mock(ok=True, status_code=200)
            response.json.return_value = {"choices": [{"message": message}]}
            with self.subTest(message=message):
                with mock.patch.object(harness.requests, "post", return_value=response):
                    with self.assertRaises(harness.ModelError):
                        harness.call_model([])

    def test_unencodable_characters_do_not_stop_the_run(self):
        reason, rows = self.run_with([ask("read_file", '{"path": "\\udc80"}'), ANSWER])
        self.assertEqual((reason, rows[-1]["event"]), ("no_tool_calls", "stop"))


if __name__ == "__main__":
    unittest.main()
