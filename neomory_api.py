"""Strict model client for two protocols; no offline fallback, never mutates the game.

Protocol is chosen by NEOMORY_API_FORMAT (or api_format=):
  "openai"    (default) POST a chat/completions endpoint with Authorization: Bearer
  "anthropic"            POST a /messages endpoint with x-api-key + anthropic-version

Both must return the requested strict JSON object; anything else fails the operation,
so a reply that merely "looks like" an answer can never change game state.

Injected transport signature: transport(urllib.request.Request, timeout_seconds)
-> UTF-8 response bytes. Raise urllib.error.HTTPError / URLError on failures.
required_keys is an iterable of exact output keys, or a mapping of keys to Python
JSON value types (str, int, float, bool, list, dict, type(None)). Extra keys fail.
"""
import json
import math
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Mapping


class APIError(RuntimeError):
    """Safe, user-displayable API failure (never includes response or credentials)."""


class ConfigurationError(APIError):
    pass


class SchemaError(APIError):
    pass


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Do not forward credentials to a redirected endpoint.
        return None


# Cloudflare-protected relays answer 403 (error 1010) to the default "Python-urllib"
# signature, so identify as a normal API client. Overridable for other gateways.
USER_AGENT = os.getenv("NEOMORY_USER_AGENT", "OpenAI/Python 1.0.0")


def _transport(request, timeout):
    opener = urllib.request.build_opener(_NoRedirect)
    with opener.open(request, timeout=timeout) as response:
        raw = response.read(2_000_001)
    if len(raw) > 2_000_000:
        raise SchemaError("API response exceeds size limit")
    return raw


def _pairs(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("Duplicate JSON key")
        obj[key] = value
    return obj


def _constant(value):
    raise ValueError("Non-finite JSON number")


def _finite_float(value):
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("Non-finite JSON number")
    return result


def _json(raw):
    return json.loads(raw, object_pairs_hook=_pairs,
                      parse_constant=_constant, parse_float=_finite_float)


class Client:
    FORMATS = ("openai", "anthropic")

    def __init__(self, *, transport=None, max_retries=2, timeout=30,
                 retry_delay=0.5, sleep=time.sleep, api_url=None, api_base=None,
                 model=None, api_key=None, api_format=None):
        self._url = api_url if api_url is not None else os.getenv("NEOMORY_API_URL", "")
        base = api_base if api_base is not None else os.getenv("NEOMORY_API_BASE", "")
        self._model = model if model is not None else os.getenv("NEOMORY_MODEL", "")
        self._key = api_key if api_key is not None else os.getenv("NEOMORY_API_KEY", "")
        chosen = api_format if api_format is not None else os.getenv("NEOMORY_API_FORMAT", "openai")
        self._format = (chosen or "openai").strip().lower()
        self._base_used = ""
        if not self._url.strip() and base.strip():
            # Accept the same base_url style the official SDKs use; append the route.
            self._base_used = base.strip()
            self._url = self._endpoint_from_base(base.strip(), self._format)
        try:
            parsed = urllib.parse.urlsplit(self._url)
            valid_url = (parsed.scheme in ("http", "https") and parsed.hostname
                         and not parsed.username and not parsed.password
                         and not parsed.fragment and not parsed.query)
        except ValueError:
            valid_url = False
        if not valid_url or not self._model.strip() or not self._key.strip():
            raise ConfigurationError(
                "Set NEOMORY_API_URL (full endpoint) or NEOMORY_API_BASE, "
                "plus NEOMORY_MODEL and NEOMORY_API_KEY")
        if self._format not in self.FORMATS:
            raise ConfigurationError("NEOMORY_API_FORMAT must be openai or anthropic")
        if any(c in self._key for c in "\r\n"):
            raise ConfigurationError("Invalid API credential configuration")
        if type(max_retries) is not int or not 0 <= max_retries <= 5:
            raise ValueError("max_retries must be an integer from 0 to 5")
        if not math.isfinite(timeout) or timeout <= 0 or not math.isfinite(retry_delay) or retry_delay < 0:
            raise ValueError("timeout must be positive; retry_delay must be nonnegative")
        self._transport = transport or _transport
        self._retries = max_retries
        self._timeout = timeout
        self._delay = retry_delay
        try:
            self._max_tokens = int(os.getenv('NEOMORY_MAX_TOKENS', '4096'))
        except ValueError:
            raise ConfigurationError('NEOMORY_MAX_TOKENS must be an integer') from None
        if not 128 <= self._max_tokens <= 32768:
            raise ConfigurationError('NEOMORY_MAX_TOKENS must be between 128 and 32768')
        self._sleep = sleep

    @property
    def protocol(self):
        return self._format

    @property
    def endpoint(self):
        return self._url

    @staticmethod
    def _endpoint_from_base(base, fmt):
        route = "/messages" if fmt == "anthropic" else "/chat/completions"
        trimmed = base.rstrip("/")
        return trimmed if trimmed.endswith(route) else trimmed + route

    def _request(self, system, user, instruction):
        """Build (url, body, headers) for the configured protocol."""
        base_headers = {"Content-Type": "application/json", "Accept": "application/json",
                        "User-Agent": os.getenv("NEOMORY_USER_AGENT", USER_AGENT)}
        if self._format == "anthropic":
            body = {"model": self._model, "max_tokens": self._max_tokens,
                    "system": system + instruction,
                    "messages": [{"role": "user", "content": user}]}
            headers = dict(base_headers, **{"x-api-key": self._key,
                                            "anthropic-version": "2023-06-01"})
        else:
            body = {"model": self._model, "max_tokens": self._max_tokens, "temperature": 0.7,
                    "messages": [{"role": "system", "content": system + instruction},
                                 {"role": "user", "content": user}]}
            headers = dict(base_headers, **{"Authorization": "Bearer " + self._key})
        return (self._url, json.dumps(body, ensure_ascii=False, allow_nan=False).encode("utf-8"), headers)

    def generate(self, system, user, required_keys):
        """Return a strictly validated JSON object, or raise APIError."""
        if not isinstance(system, str) or not isinstance(user, str):
            raise TypeError("system and user must be strings")
        if isinstance(required_keys, str):
            raise TypeError("required_keys must be an iterable or mapping")
        keys = list(required_keys)
        if any(not isinstance(k, str) or not k for k in keys) or len(set(keys)) != len(keys):
            raise ValueError("required_keys must contain unique nonempty strings")
        types = dict(required_keys) if isinstance(required_keys, Mapping) else {}
        allowed_types = (str, int, float, bool, list, dict, type(None))
        if any(t not in allowed_types for t in types.values()):
            raise TypeError("Unsupported required_keys value type")
        schema = {k: types[k].__name__ if k in types else "JSON value" for k in keys}
        instruction = ("\nReturn ONLY one strict JSON object, no Markdown or commentary. "
                       "Use exactly these keys and types, no extras: "
                       + json.dumps(schema, ensure_ascii=False)
                       + ". Do not emit NaN, Infinity or duplicate keys.")
        url, body, headers = self._request(system, user, instruction)
        error_kind = "API request failed"
        schema_failure = False
        for attempt in range(self._retries + 1):
            request = urllib.request.Request(url, data=body, method="POST", headers=headers)
            retry = True
            try:
                raw = self._transport(request, self._timeout)
                return self._decode(raw, keys, types)
            except urllib.error.HTTPError as exc:
                code = exc.code
                detail = ""
                try:
                    raw_err = exc.read(4096)
                    text = raw_err.decode("utf-8", "replace") if isinstance(raw_err, bytes) else str(raw_err)
                    try:
                        parsed = _json(text)
                        err = parsed.get("error") if isinstance(parsed, dict) else None
                        if isinstance(err, dict):
                            detail = ": " + self._sanitize("{} {}".format(err.get("type", ""), err.get("message", "")))
                        elif isinstance(err, str):
                            detail = ": " + self._sanitize(err)
                    except (ValueError, TypeError):
                        detail = ": " + self._sanitize(text)
                except Exception:
                    detail = ""
                finally:
                    exc.close()
                if self._key and self._key in detail:
                    detail = detail.replace(self._key, "***")
                retry = code in (408, 429) or 500 <= code <= 599
                error_kind = "API HTTP error ({}){}".format(code, detail)
                schema_failure = False
            except (urllib.error.URLError, TimeoutError, OSError):
                error_kind = "API connection failed or timed out"
                schema_failure = False
            except SchemaError as exc:
                error_kind = str(exc)
                schema_failure = True
            except Exception:
                # A custom transport can expose secrets in its exception message.
                error_kind = "API transport failed"
                schema_failure = False
                retry = False
            if not retry or attempt == self._retries:
                break
            self._sleep(min(self._delay * (2 ** attempt), 5.0))
        error_type = SchemaError if schema_failure else APIError
        raise error_type(error_kind + "; operation not completed") from None

    @staticmethod
    def _sanitize(text):
        """Bounded single-line server detail for diagnostics."""
        return " ".join(str(text).split())[:300]

    def _decode(self, raw, keys, types):
        stage = 'invalid response envelope (expected provider JSON, not HTML/SSE)'
        try:
            if not isinstance(raw, (bytes, str)) or len(raw) > 2_000_000:
                raise ValueError()
            envelope = _json(raw.decode("utf-8") if isinstance(raw, bytes) else raw)
            stage = 'missing assistant content or unsupported provider response'
            if isinstance(envelope, dict):
                choices = envelope.get('choices')
                if isinstance(choices, list) and choices and isinstance(choices[0], dict):
                    reason = choices[0].get('finish_reason')
                    if reason == 'length':
                        stage = 'output token limit reached; increase NEOMORY_MAX_TOKENS'
                    elif reason not in (None, 'stop'):
                        stage = 'provider did not finish normally (refusal/filter/tool call)'
                elif envelope.get('stop_reason') == 'max_tokens':
                    stage = 'output token limit reached; increase NEOMORY_MAX_TOKENS'
            text = self._extract(envelope)
            stage = 'assistant content is not strict JSON (Markdown or commentary is not accepted)'
            result = _json(text)
            stage = 'JSON keys or value types do not match requested schema'
            if not isinstance(result, dict) or set(result) != set(keys):
                raise ValueError()
            if any(type(result[k]) is not expected for k, expected in types.items()):
                raise ValueError()
            return result
        except (ValueError, TypeError, KeyError, UnicodeError, RecursionError):
            raise SchemaError('API returned invalid structured output: ' + stage) from None

    def _extract(self, envelope):
        """Return the assistant text from either protocol envelope."""
        if not isinstance(envelope, dict):
            raise ValueError()
        if self._format == "anthropic":
            if envelope.get("type") != "message" or envelope.get("role") != "assistant":
                raise ValueError()
            if envelope.get("stop_reason") != "end_turn":
                raise ValueError()
            blocks = envelope.get("content")
            if not isinstance(blocks, list) or not blocks:
                raise ValueError()
            if any(not isinstance(b, dict) or b.get("type") != "text"
                   or not isinstance(b.get("text"), str) for b in blocks):
                raise ValueError()
            return "".join(b["text"] for b in blocks)
        choices = envelope.get("choices")
        if not isinstance(choices, list) or not choices:
            raise ValueError()
        first = choices[0]
        if not isinstance(first, dict):
            raise ValueError()
        if first.get("finish_reason") not in (None, "stop"):
            raise ValueError()
        message = first.get("message")
        if not isinstance(message, dict):
            raise ValueError()
        content = message.get("content")
        if isinstance(content, str):
            return content
        if (isinstance(content, list) and content
                and all(isinstance(p, dict) and isinstance(p.get("text"), str) for p in content)):
            return "".join(p["text"] for p in content)
        raise ValueError()
