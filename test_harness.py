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


def ask(name, arguments, call_id="call_1"):
    """替身模型的一次回應：要求一個工具。"""
    call = {"id": call_id, "type": "function", "function": {"name": name, "arguments": arguments}}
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
        settings = {  # 固定設定，測試結果才不會受環境變數影響
            "WORKSPACE": self.workspace,
            "ALLOWED_URLS": ["https://example.com/"],
            "MAX_STEPS": 3,
            "MAX_SAME_CALLS": 2,
            "API_KEY": "key-123",
        }
        for name, value in settings.items():
            patcher = mock.patch.object(harness, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def run_with(self, replies, task="測試", **options):
        """照順序使用替身回應，回傳 (停止原因, trace 的每一行)。"""
        trace = harness.Trace(self.root / "trace.jsonl")
        with mock.patch.object(harness, "call_model", side_effect=replies) as self.model:
            with contextlib.redirect_stdout(io.StringIO()):
                reason = harness.run(task, trace, **options)
        lines = trace.path.read_text(encoding="utf-8").splitlines()
        return reason, [json.loads(line) for line in lines]

    def test_tool_result_reaches_next_request(self):
        reason, rows = self.run_with([ask("read_file", '{"path": "a.txt"}'), ANSWER])
        self.assertEqual(reason, "no_tool_calls")
        second = [row for row in rows if row["event"] == "model_request"][1]
        self.assertEqual(second["new_roles"], ["assistant", "tool"])
        sent = self.model.call_args.args[0]
        self.assertIn("hello", sent[-1]["content"])

    def test_failure_is_fed_back_before_switching_tools(self):
        """期末示範：讀檔失敗 → 模型看到失敗 → 改用 http_get → 完成。"""

        def model(messages):  # 依收到的訊息決定下一步，沒看到失敗就不會換工具
            last = messages[-1]
            if last["role"] == "user":
                return ask("read_file", '{"path": "missing.txt"}', "call_read")
            result = json.loads(last["content"])
            if not result["ok"]:
                self.assertEqual(last["tool_call_id"], "call_read")
                self.assertEqual(result["error"]["type"], "file_not_found")
                return ask("http_get", '{"url": "https://example.com/"}', "call_get")
            self.assertEqual((last["tool_call_id"], result["tool"]), ("call_get", "http_get"))
            self.assertEqual(result["result"]["status_code"], 200)
            return ANSWER

        page = mock.Mock(status_code=200, text="hello", headers={})
        with mock.patch.object(harness.requests, "get", return_value=page):
            reason, rows = self.run_with(model)
        results = [r for r in rows if r["event"] == "tool_result"]
        self.assertEqual([(r["step"], r["tool"]) for r in results], [(1, "read_file"), (2, "http_get")])
        self.assertEqual((results[0]["error"], results[1]["status_code"]), ("file_not_found", 200))
        self.assertEqual((reason, rows[-1]["step"]), ("no_tool_calls", 3))

    def test_web_page_is_turned_into_text(self):
        body = "<style>p{}</style><h1 title='a > b'>標題</h1><!-- <b>註解</b> --><p>a &amp; b, 1 < 2</p><script>x()</script>" + "<p>字</p>" * 300
        page = mock.Mock(status_code=200, text=body, headers={"Content-Type": "Text/HTML"})
        with mock.patch.object(harness.requests, "get", return_value=page):
            result = harness.http_get("https://example.com/")
        self.assertTrue(result["body_summary"].startswith("標題 a & b, 1 < 2 字"))
        self.assertEqual((len(result["body_summary"]), result["truncated"]), (300, True))
        page.headers = {"Content-Type": "application/json"}  # 不是 HTML 就保留原文
        self.assertTrue(harness.read_page(page)["body_summary"].startswith("<style>"))

    def test_trace_has_no_message_or_file_content(self):
        answer = (200, "stop", {"role": "assistant", "content": "私人回答"})
        _, rows = self.run_with([ask("read_file", '{"path": "a.txt"}'), answer], task="私人任務")
        for text in ["hello", "私人任務", "私人回答"]:
            self.assertNotIn(text, json.dumps(rows, ensure_ascii=False))

    def test_same_call_is_limited(self):
        (self.workspace / "b.txt").write_text("world", encoding="utf-8")
        paths = ["a.txt", "b.txt", "./a.txt", "a.txt", "b.txt"]
        replies = [ask("read_file", json.dumps({"path": path})) for path in paths]
        with mock.patch.object(harness, "MAX_STEPS", 6):
            _, limited = self.run_with(replies + [ANSWER])
            with mock.patch.object(harness, "MAX_SAME_CALLS", 0):
                _, unlimited = self.run_with(replies + [ANSWER])
        errors = [row.get("error") for row in limited if row["event"] == "tool_result"]
        self.assertEqual(errors, [None, None, None, "repeated_call", None])
        self.assertTrue(all(row["ok"] for row in unlimited if row["event"] == "tool_result"))

    def test_equivalent_paths_read_the_same_file(self):
        """通過檢查、算成同一份的路徑，實際上也要讀得到，否則會白白用掉次數。"""
        paths = ["not-a-directory/../a.txt", str(self.workspace / "a.txt"), "a.txt"]
        replies = [ask("read_file", json.dumps({"path": path})) for path in paths]
        with mock.patch.object(harness, "MAX_STEPS", 4):
            _, rows = self.run_with(replies + [ANSWER])
        results = [row.get("error", "ok") for row in rows if row["event"] == "tool_result"]
        self.assertEqual(results, ["ok", "ok", "repeated_call"])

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
            ("http_get", '{"url": "https://example.org/"}', "permission_denied"),
            ("read_file", '{"path": "a.md"}', "permission_denied"),
            ("read_file", '{"path": "a.txt", "x": 1}', "unknown_argument"),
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
        with mock.patch.object(harness.requests, "post", side_effect=harness.requests.Timeout):
            with self.assertRaises(harness.ModelError) as caught:
                harness.call_model([])
        reason, rows = self.run_with([caught.exception])
        self.assertEqual((reason, rows[-1]["status"]), ("timeout", None))
        reason, rows = self.run_with([KeyboardInterrupt()])
        self.assertEqual((reason, rows[-1]["event"]), ("interrupted", "stop"))

    def test_api_key_is_not_written(self):
        _, rows = self.run_with([ask("read_file", '{"path": "key-123"}'), ANSWER])
        self.assertNotIn("key-123", str(rows))

    def test_redaction_keeps_trace_readable(self):
        with mock.patch.object(harness, "API_KEY", "1"):  # 很短的 key 也不能破壞 JSON 格式
            _, rows = self.run_with([ask("read_file", '{"path": "1.txt"}'), ANSWER])
        self.assertEqual(rows[3]["input"], {"path": "***.txt"})

    def test_malformed_model_replies_stop_without_running_tools(self):
        call = {"id": "1", "type": "function", "function": {"name": "read_file", "arguments": '{"path": "a.txt"}'}}
        messages = [
            {"role": "assistant", "content": "   "},
            {"role": "assistant", "content": "完成", "tool_calls": {}},
            {"role": "assistant", "content": False, "tool_calls": [call]},
            {"role": "assistant", "content": [], "tool_calls": [call]},
            {"role": "assistant", "content": None, "tool_calls": [{**call, "id": ""}]},
            {"role": "assistant", "content": None, "tool_calls": [{**call, "type": "other"}]},
            {"role": "assistant", "content": None, "tool_calls": [{"id": "1", "function": call["function"]}]},
            {"role": "assistant", "content": None, "tool_calls": [call, call]},
            {"role": "assistant", "content": None, "tool_calls": [{**call, "function": {"name": "read_file", "arguments": {}}}]},
            None,
            {},
            {"content": "沒有 role"},
            {"role": "assistant", "content": None},
            {"role": "assistant", "content": 42},
            {"role": "assistant", "tool_calls": "abc"},
            {"role": "assistant", "tool_calls": [{"id": "call_1"}]},
            {"role": "assistant", "tool_calls": [{"function": {"name": "x", "arguments": "{}"}}]},
            {"role": "assistant", "tool_calls": [{"id": "1", "function": {"name": [], "arguments": ""}}]},
        ]
        for message in messages:
            response = mock.Mock(status_code=200)
            response.json.return_value = {"choices": [{"message": message}]}
            trace = harness.Trace(self.root / "trace.jsonl")
            with self.subTest(message=message), contextlib.redirect_stdout(io.StringIO()):
                with mock.patch.object(harness.requests, "post", return_value=response):
                    with mock.patch.object(harness, "execute") as execute:
                        self.assertEqual(harness.run("測試", trace), "model_error")
                execute.assert_not_called()

    def test_private_text_in_urls_and_api_errors_is_not_recorded(self):
        url = json.dumps({"url": "https://example.com/?q=私人文字"})
        response = mock.Mock(status_code=400, text="私人文字")
        with mock.patch.object(harness.requests, "post", return_value=response):
            with self.assertRaises(harness.ModelError) as caught:
                harness.call_model([])
        _, rows = self.run_with([ask("http_get", url), caught.exception])
        self.assertNotIn("私人文字", json.dumps(rows, ensure_ascii=False))
        self.assertEqual(rows[-1]["message"], "HTTP 400")

    def test_private_text_in_settings_and_bad_arguments_is_not_recorded(self):
        secret = "private-text"
        bad_inputs = [
            ("http_get", {"url": "https://example.com/", "path": secret}),
            ("http_get", {"url": f"https://user:{secret}@example.com/#{secret}"}),
            ("read_file", {"path": [{secret: secret}]}),
            ("no_such_tool", {"path": secret}),
            ("read_file", {"path": f"{secret}.txt", "extra": True}),
            ("read_file", {"path": f"https://example.com/?token={secret}"}),
            ("http_get", {"url": f"user:{secret}@example.com/"}),
        ]
        replies = [ask(name, json.dumps(args)) for name, args in bad_inputs]
        with mock.patch.multiple(
            harness,
            MAX_STEPS=8,
            API_URL=f"https://user:{secret}@model.test/v1?key={secret}",
            ALLOWED_URLS=[f"https://example.com/?q={secret}"],
        ):
            _, rows = self.run_with(replies + [ANSWER])
        self.assertEqual(rows[1]["url"], "https://model.test/v1")
        self.assertNotIn(secret, json.dumps(rows))

    def test_program_errors_still_write_stop(self):
        with self.assertRaises(RuntimeError):
            self.run_with([RuntimeError("bug")])
        last = (self.root / "trace.jsonl").read_text(encoding="utf-8").splitlines()[-1]
        self.assertEqual(json.loads(last)["reason"], "crashed")

    def test_unencodable_characters_do_not_stop_the_run(self):
        reason, rows = self.run_with([ask("read_file", '{"path": "\\udc80"}'), ANSWER])
        self.assertEqual((reason, rows[-1]["event"]), ("no_tool_calls", "stop"))


if __name__ == "__main__":
    unittest.main()
