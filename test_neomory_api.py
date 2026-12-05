"""Offline protocol and failure tests. Never uses a live endpoint."""
import io
import json
import os
import unittest
import urllib.error
from unittest.mock import patch

from neomory_api import APIError, Client, ConfigurationError, SchemaError


def response(text='{"text":"你好"}', **overrides):
    message = {"type": "message", "role": "assistant", "stop_reason": "end_turn",
               "content": [{"type": "text", "text": text}]}
    message.update(overrides)
    return json.dumps(message, ensure_ascii=False).encode("utf-8")


def completion(text='{"text":"你好"}', finish_reason="stop"):
    return json.dumps({"id": "chatcmpl-1", "object": "chat.completion",
                       "choices": [{"index": 0, "finish_reason": finish_reason,
                                    "message": {"role": "assistant", "content": text}}]},
                      ensure_ascii=False).encode("utf-8")


class ClientTests(unittest.TestCase):
    def client(self, transport, **kwargs):
        kwargs.setdefault("api_format", "anthropic")
        return Client(api_url="https://example.invalid/v1/messages", model="test-model",
                      api_key="SECRET_TEST_KEY", transport=transport, retry_delay=0,
                      **kwargs)

    def test_messages_protocol_and_environment(self):
        captured = []
        def transport(request, timeout):
            captured.append((request, timeout))
            return response()
        with patch.dict(os.environ, {"NEOMORY_API_URL": "https://example.invalid/custom/messages",
                                     "NEOMORY_MODEL": "test-model", "NEOMORY_API_KEY": "secret",
                                     "NEOMORY_API_FORMAT": "anthropic"}):
            result = Client(transport=transport).generate("你是居民", "你好", {"text": str})
        self.assertEqual(result, {"text": "你好"})
        req, timeout = captured[0]
        self.assertEqual(req.full_url, "https://example.invalid/custom/messages")
        self.assertEqual(req.method, "POST")
        self.assertEqual(req.get_header("X-api-key"), "secret")
        self.assertEqual(req.get_header("Anthropic-version"), "2023-06-01")
        self.assertEqual(req.get_header("Content-type"), "application/json")
        payload = json.loads(req.data)
        self.assertEqual(payload["messages"], [{"role": "user", "content": "你好"}])
        self.assertEqual(payload["model"], "test-model")
        self.assertTrue(payload["system"].startswith("你是居民"))
        self.assertIn("strict JSON", payload["system"])
        self.assertEqual(timeout, 30)
        self.assertNotIn("secret", req.data.decode())

    def test_strict_schema(self):
        invalid = ['{}', '{"text":"ok","coins":1000}', '["ok"]',
                   '```json\n{"text":"ok"}\n```', '{"text":42}',
                   '{"text":"a","text":"b"}', '{"text":NaN}',
                   '{"text":Infinity}', '{"text":1e999}', '{broken']
        for text in invalid:
            with self.subTest(text=text):
                with self.assertRaises(SchemaError):
                    self.client(lambda *_: response(text), max_retries=0).generate("", "", {"text": str})

    def test_boolean_not_integer(self):
        with self.assertRaises(SchemaError):
            self.client(lambda *_: response('{"count":true}'), max_retries=0).generate("", "", {"count": int})

    def test_envelope_rejections(self):
        invalid = [b"not json", b"\xff", response(stop_reason="max_tokens"),
                   response(role="user"), response(type="error"), response(content=[]),
                   response(content=[{"type": "tool_use", "input": {}}]),
                   response(content=[{"type": "text", "text": 1}])]
        for raw in invalid:
            with self.subTest(raw=raw):
                with self.assertRaises(SchemaError):
                    self.client(lambda *_: raw, max_retries=0).generate("", "", ["text"])

    def test_invalid_schema_retries_then_succeeds(self):
        outputs = iter([response('{}'), response()])
        calls = []
        def transport(req, timeout):
            calls.append(req.data)
            return next(outputs)
        self.assertEqual(self.client(transport).generate("", "", ["text"]), {"text": "你好"})
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0], calls[1])

    def test_transient_http_retry(self):
        for code in (408, 429, 500, 503):
            calls = []
            def transport(req, timeout):
                calls.append(req)
                if len(calls) == 1:
                    raise urllib.error.HTTPError(req.full_url, code, "SECRET_TEST_KEY", {}, io.BytesIO())
                return response()
            with self.subTest(code=code):
                self.client(transport).generate("", "", ["text"])
                self.assertEqual(len(calls), 2)

    def test_auth_failure_no_retry_and_secret_redaction(self):
        calls = []
        def transport(req, timeout):
            calls.append(req)
            raise urllib.error.HTTPError(req.full_url, 401, "SECRET_TEST_KEY", {}, io.BytesIO())
        with self.assertRaises(APIError) as raised:
            self.client(transport).generate("", "", ["text"])
        self.assertEqual(len(calls), 1)
        self.assertNotIn("SECRET_TEST_KEY", str(raised.exception))
        self.assertTrue(raised.exception.__suppress_context__)

    def test_http_error_detail_is_reported_and_redacted(self):
        body = json.dumps({"type": "error",
                           "error": {"type": "permission_error",
                                     "message": "key rejected: SECRET_TEST_KEY"}}).encode()
        def transport(req, timeout):
            raise urllib.error.HTTPError(req.full_url, 403, "Forbidden", {}, io.BytesIO(body))
        with self.assertRaises(APIError) as raised:
            self.client(transport, max_retries=0).generate("", "", ["text"])
        message = str(raised.exception)
        self.assertIn("403", message)
        self.assertIn("permission_error", message)
        self.assertNotIn("SECRET_TEST_KEY", message)

    def test_http_error_detail_is_bounded(self):
        body = json.dumps({"error": {"type": "x", "message": "A" * 5000}}).encode()
        def transport(req, timeout):
            raise urllib.error.HTTPError(req.full_url, 403, "Forbidden", {}, io.BytesIO(body))
        with self.assertRaises(APIError) as raised:
            self.client(transport, max_retries=0).generate("", "", ["text"])
        self.assertLess(len(str(raised.exception)), 400)

    def test_network_retry_is_bounded(self):
        calls, delays = [], []
        def transport(*args):
            calls.append(1)
            raise urllib.error.URLError("SECRET_TEST_KEY")
        with self.assertRaises(APIError) as raised:
            self.client(transport, max_retries=2, sleep=delays.append).generate("", "", ["text"])
        self.assertEqual(len(calls), 3)
        self.assertEqual(len(delays), 2)
        self.assertNotIn("SECRET_TEST_KEY", str(raised.exception))

    def test_schema_retry_exhaustion_never_falls_back(self):
        calls = []
        def transport(*args):
            calls.append(1)
            return response('{}')
        with self.assertRaises(SchemaError):
            self.client(transport, max_retries=1).generate("", "", ["text"])
        self.assertEqual(len(calls), 2)

    def test_unknown_transport_exception_is_sanitized(self):
        def transport(*args):
            raise RuntimeError("SECRET_TEST_KEY")
        with self.assertRaises(APIError) as raised:
            self.client(transport).generate("", "", ["text"])
        self.assertNotIn("SECRET_TEST_KEY", str(raised.exception))

    def test_configuration(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(ConfigurationError):
                Client(transport=lambda *_: self.fail("must not send"))
        for url in ("file:///secret", "https://user:secret@example.invalid/messages", "https://example.invalid/messages?key=secret"):
            with self.subTest(url=url), self.assertRaises(ConfigurationError):
                Client(api_url=url, model="model", api_key="secret")
        with self.assertRaises(ValueError):
            self.client(lambda *_: response(), max_retries=6)

    def test_multiple_text_blocks(self):
        raw = response(content=[{"type": "text", "text": '{"text":'},
                                {"type": "text", "text": '"ok"}'}])
        self.assertEqual(self.client(lambda *_: raw).generate("", "", ["text"]), {"text": "ok"})


class OpenAITests(unittest.TestCase):
    """Default protocol is OpenAI-compatible chat/completions."""

    def client(self, transport, **kwargs):
        return Client(api_url="https://example.invalid/v1/chat/completions", model="test-model",
                      api_key="SECRET_TEST_KEY", transport=transport, retry_delay=0, **kwargs)

    def test_default_format_is_openai_and_request_shape(self):
        captured = []
        def transport(request, timeout):
            captured.append(request)
            return completion('{"text":"好的"}')
        with patch.dict(os.environ, {"NEOMORY_API_URL": "https://example.invalid/v1/chat/completions",
                                     "NEOMORY_MODEL": "some-model", "NEOMORY_API_KEY": "secret"}):
            client = Client(transport=transport)
            self.assertEqual(client.protocol, "openai")
            self.assertEqual(client.generate("你是居民", "你好", {"text": str}), {"text": "好的"})
        req = captured[0]
        self.assertEqual(req.get_header("Authorization"), "Bearer secret")
        self.assertIsNone(req.get_header("X-api-key"))
        payload = json.loads(req.data)
        self.assertEqual(payload["model"], "some-model")
        self.assertEqual([m["role"] for m in payload["messages"]], ["system", "user"])
        self.assertTrue(payload["messages"][0]["content"].startswith("你是居民"))
        self.assertEqual(payload["messages"][1]["content"], "你好")
        self.assertNotIn("secret", req.data.decode())

    def test_content_parts_and_missing_finish_reason(self):
        raw = json.dumps({"choices": [{"message": {"content": [
            {"type": "text", "text": '{"text":'}, {"type": "text", "text": '"拼接"}'}]}}]}).encode()
        self.assertEqual(self.client(lambda *_: raw).generate("", "", {"text": str}), {"text": "拼接"})

    def test_openai_envelope_rejections(self):
        invalid = [
            b"not json",
            json.dumps({}).encode(),
            json.dumps({"choices": []}).encode(),
            json.dumps({"choices": [{"finish_reason": "length",
                                     "message": {"content": '{"text":"x"}'}}]}).encode(),
            json.dumps({"choices": [{"finish_reason": "stop", "message": {"content": None}}]}).encode(),
            json.dumps({"choices": [{"finish_reason": "stop", "message": {"content": "not json"}}]}).encode(),
            json.dumps({"choices": [{"finish_reason": "stop", "message": {"content": '{"text":"x","extra":1}'}}]}).encode(),
            json.dumps({"choices": [{"finish_reason": "stop", "message": {"content": '```json\n{"text":"x"}\n```'}}]}).encode(),
        ]
        for raw in invalid:
            with self.subTest(raw=raw):
                with self.assertRaises(SchemaError):
                    self.client(lambda *_: raw, max_retries=0).generate("", "", {"text": str})

    def test_openai_403_detail_redacted(self):
        body = json.dumps({"error": {"message": "invalid api key SECRET_TEST_KEY",
                                     "type": "invalid_request_error"}}).encode()
        def transport(req, timeout):
            raise urllib.error.HTTPError(req.full_url, 403, "Forbidden", {}, io.BytesIO(body))
        with self.assertRaises(APIError) as raised:
            self.client(transport, max_retries=0).generate("", "", {"text": str})
        self.assertIn("403", str(raised.exception))
        self.assertNotIn("SECRET_TEST_KEY", str(raised.exception))

    def test_base_url_style_configuration(self):
        captured = []
        def transport(request, timeout):
            captured.append(request)
            return completion('{"text":"好"}')
        client = Client(api_base="https://api.openai-next.com/v1", model="gpt-6.2-sol",
                        api_key="SECRET_TEST_KEY", transport=transport, retry_delay=0)
        self.assertEqual(client.endpoint, "https://api.openai-next.com/v1/chat/completions")
        self.assertEqual(client.generate("s", "u", {"text": str}), {"text": "好"})
        self.assertEqual(captured[0].full_url, "https://api.openai-next.com/v1/chat/completions")
        self.assertEqual(captured[0].get_header("Authorization"), "Bearer SECRET_TEST_KEY")

    def test_base_url_not_doubled_and_anthropic_route(self):
        self.assertEqual(Client._endpoint_from_base("https://h/v1/chat/completions/", "openai"),
                         "https://h/v1/chat/completions")
        self.assertEqual(Client._endpoint_from_base("https://h/v1", "anthropic"), "https://h/v1/messages")

    def test_url_wins_over_base(self):
        client = Client(api_url="https://h/custom/chat/completions",
                        api_base="https://ignored/v1", model="m", api_key="k",
                        transport=lambda *_: completion('{"text":"x"}'), retry_delay=0)
        self.assertEqual(client.endpoint, "https://h/custom/chat/completions")

    def test_unknown_format_is_rejected(self):
        with self.assertRaises(ConfigurationError):
            self.client(lambda *_: completion('{"text":"x"}'), api_format="gemini")



if __name__ == "__main__":
    unittest.main()
