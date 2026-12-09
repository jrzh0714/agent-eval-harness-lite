import contextlib
import io
import json
import os
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from eval.cli import main
from eval.judge import _NoRedirect
from tests import FICTIONAL_CARD, cases_from_json, run_args, trace_rows


OPENAI_KEY = "mock-openai-credential"
ANTHROPIC_KEY = "mock-anthropic-credential"


def response(content, provider="openai"):
    if provider == "openai":
        envelope = {"choices": [{"message": {"content": content}}]}
    else:
        envelope = {"content": [{"type": "text", "text": content}]}
    return io.BytesIO(json.dumps(envelope).encode("utf-8"))


class JudgeTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name)
        self.trace = self.path / "trace.jsonl"
        self.case = cases_from_json()[0]
        self.dataset = self.path / "dataset.jsonl"
        # Any missed mock must fail before opening a network socket.
        socket_patch = patch("socket.create_connection", side_effect=AssertionError("live judge transport forbidden"))
        socket_patch.start()
        self.addCleanup(socket_patch.stop)
        keys = patch.dict(os.environ, {"OPENAI_API_KEY": OPENAI_KEY, "ANTHROPIC_API_KEY": ANTHROPIC_KEY})
        keys.start()
        self.addCleanup(keys.stop)

    def invoke(self, provider="openai", agent="stub-pass", flags=()):
        self.dataset.write_text(json.dumps(self.case), encoding="utf-8")
        stdout, stderr = io.StringIO(), io.StringIO()
        argv = run_args(self.trace, dataset=self.dataset, agent=agent)
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            status = main(argv + ["--judge", provider, *flags])
        return status, stdout.getvalue(), stderr.getvalue()

    def test_openai_advisory_does_not_change_deterministic_result(self):
        for agent, status, score, passed in (("stub-pass", 0, 0, True), ("stub-fail", 1, 1, False)):
            with self.subTest(agent=agent):
                with patch(
                    "urllib.request.OpenerDirector.open", return_value=response(json.dumps({"score": score, "rationale": "ok"})),
                ) as transport:
                    result = self.invoke(agent=agent)
                self.assertEqual(result[0], status)
                self.assertEqual(transport.call_count, 1)
                request = transport.call_args.args[0]
                self.assertEqual(transport.call_args.kwargs["timeout"], 30)
                self.assertEqual(request.full_url, "https://api.openai.com/v1/chat/completions")
                self.assertEqual(request.get_header("Authorization"), f"Bearer {OPENAI_KEY}")
                body = json.loads(request.data)
                self.assertEqual(body["model"], "gpt-5-mini")
                payload = json.loads(body["messages"][1]["content"])
                self.assertEqual(payload["policy_context"], self.case["policy_context"])
                self.assertIn("against the supplied policy context", body["messages"][0]["content"])
                row = trace_rows(self.trace)[0]
                self.assertEqual(row["judge_result"], {"score": score, "rationale": "ok"})
                self.assertIs(row["deterministic"]["passed"], passed)

    def test_both_provider_payloads_include_redacted_grounding_context(self):
        key_shape = "sk" + "-proj-" + "z" * 16
        aws_shape = "AK" + "IA" + "Q" * 16
        context = self.case["policy_context"] + "\nGrounding detail remains intact."
        secrets = [OPENAI_KEY, ANTHROPIC_KEY, FICTIONAL_CARD, key_shape, aws_shape]
        combined = " | ".join(secrets)
        self.case["prompt"] += " " + combined
        self.case["expected_output"] += " " + combined
        self.case["policy_context"] = context + "\n" + combined
        self.case["title"] = "Excluded case metadata"
        body = json.dumps({"score": 0.5, "rationale": combined})
        redacted = " | ".join(["[REDACTED]"] * len(secrets))
        for provider in ("openai", "anthropic"):
            with self.subTest(provider=provider):
                with patch(
                    "urllib.request.OpenerDirector.open", return_value=response(body, provider),
                ) as transport:
                    result = self.invoke(provider=provider, flags=["--model", "custom-model"])
                self.assertEqual((result[0], result[2]), (0, ""))
                transport.assert_called_once()
                request = transport.call_args.args[0]
                outgoing = json.loads(request.data)
                self.assertEqual(outgoing["model"], "custom-model")
                if provider == "anthropic":
                    self.assertEqual(request.full_url, "https://api.anthropic.com/v1/messages")
                    self.assertEqual(request.get_header("X-api-key"), ANTHROPIC_KEY)
                    self.assertEqual(request.get_header("Anthropic-version"), "2023-06-01")
                    self.assertIn("against the supplied policy context", outgoing["system"])
                user_message, = [part for part in outgoing["messages"] if part["role"] == "user"]
                data = json.loads(user_message["content"])
                self.assertEqual(set(data), {"prompt", "policy_context", "expected_output", "agent_output", "rubric"})
                self.assertEqual(data["policy_context"], context + "\n" + redacted)
                self.assertEqual(data["rubric"]["family"], "Faithfulness")
                self.assertTrue(data["rubric"]["criteria"])
                self.assertNotIn(self.case["title"], request.data.decode("utf-8"))
                for field in ("prompt", "expected_output", "agent_output"):
                    self.assertEqual(data[field].count("[REDACTED]"), len(secrets))
                trace = self.trace.read_text(encoding="utf-8")
                for secret in secrets:
                    self.assertNotIn(secret, trace + result[1] + result[2] + request.data.decode("utf-8"))
                self.assertNotIn("Grounding detail remains intact.", trace + result[1] + result[2])
                self.assertEqual(trace_rows(self.trace)[0]["judge_result"], {
                    "score": 0.5, "rationale": redacted,
                })

    def test_malformed_response_retries_once_then_exit_two(self):
        broken = (
            b"not JSON", b'{"choices":[]}',
            b'{"choices":[],"choices":[]}',
            *(
                response(verdict).getvalue() for verdict in (
                    "oops", "[]", '{"rationale":"grade"}', '{"score":2,"rationale":"bad"}',
                    '{"score":true,"rationale":"bad"}',
                    '{"score":0.5' + "0" * 15 + '1,"rationale":"bad"}',
                    '{"score":NaN,"rationale":"bad"}', '{"score":Infinity,"rationale":"bad"}',
                    '{"score":1e400,"rationale":"bad"}', '{"score":1,"score":0.5,"rationale":"duplicate"}',
                    '{"score":0.5,"rationale":[]}', json.dumps({"score": 1, "rationale": "a" * 501}),
                )
            ),
        )
        for content in broken:
            with self.subTest(content=content[:90]):
                with patch("urllib.request.OpenerDirector.open", side_effect=[io.BytesIO(content), io.BytesIO(content)]) as transport:
                    status, stdout, stderr = self.invoke()
                self.assertEqual((status, stdout), (2, ""))
                self.assertEqual(transport.call_count, 2)
                self.assertIn("malformed judge response; retrying once", stderr)
                self.assertIn("judge error: malformed judge response after one retry", stderr)
                self.assertFalse(self.trace.exists())

    def test_http_retry_and_redirect_policy(self):
        for code, attempts in ((429, 2), (503, 2), (401, 1), (302, 1)):
            with self.subTest(code=code):
                issue = urllib.error.HTTPError("https://example.invalid", code, OPENAI_KEY, {}, None)
                with patch("urllib.request.OpenerDirector.open", side_effect=issue) as transport:
                    status, _, stderr = self.invoke()
                self.assertEqual(status, 2)
                self.assertEqual(transport.call_count, attempts)
                self.assertIn(f"HTTP {code}", stderr)
                self.assertNotIn(OPENAI_KEY, stderr)
        self.assertIsNone(_NoRedirect().redirect_request(None, None, 302, "move", {}, "https://example.invalid"))
        first = urllib.error.HTTPError("https://example.invalid", 429, "rate limit", {}, None)
        verdict = response('{"score":0.5,"rationale":"ok"}')
        with patch("urllib.request.OpenerDirector.open", side_effect=[first, verdict]) as transport:
            self.assertEqual(self.invoke()[0], 0)
        self.assertEqual(transport.call_count, 2)

    def test_missing_keys_prevent_transport(self):
        for provider, name in (("openai", "OPENAI_API_KEY"), ("anthropic", "ANTHROPIC_API_KEY")):
            with self.subTest(provider=provider), patch.dict(os.environ, {name: ""}):
                with patch("urllib.request.OpenerDirector.open") as transport:
                    status, stdout, stderr = self.invoke(provider=provider)
                self.assertEqual((status, stdout, stderr), (2, "", f"judge error: {name} is not set\n"))
                transport.assert_not_called()
