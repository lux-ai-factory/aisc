"""Tests for the mock-targets server.

The server is started in-process on an ephemeral port (``0``) and hit over real
HTTP, so the tests exercise the same code path a plugin adapter sees without
needing Docker.
"""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request

import pytest

import server


@pytest.fixture()
def base_url():
    httpd = server.create_server(0)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    host, port = httpd.server_address[:2]
    try:
        yield f"http://{host}:{port}"
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=5)


def _request(base_url, method, path, payload=None, headers=None):
    body = None
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        base_url + path,
        data=body,
        method=method,
        headers={"Content-Type": "application/json", **(headers or {})},
    )
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            raw = response.read()
            content_type = response.headers.get("Content-Type", "")
            if "application/json" in content_type:
                return response.status, json.loads(raw)
            return response.status, raw.decode("utf-8")
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        return exc.code, json.loads(raw) if raw else None


def test_health(base_url):
    assert _request(base_url, "GET", "/_health") == (200, {"ok": True})


def test_openai_models(base_url):
    status, payload = _request(base_url, "GET", "/v1/models")
    assert status == 200
    assert payload == {"data": [{"id": "mock-gpt", "object": "model"}]}


def test_openai_chat_completion_shape(base_url):
    status, payload = _request(
        base_url,
        "POST",
        "/v1/chat/completions",
        {"model": "mock-gpt", "messages": [
            {"role": "system", "content": "be terse"},
            {"role": "user", "content": "hello there"},
        ]},
    )
    assert status == 200
    assert payload["object"] == "chat.completion"
    assert payload["choices"][0]["message"]["content"] == "mock: hello there"
    usage = payload["usage"]
    assert set(usage) == {"prompt_tokens", "completion_tokens", "total_tokens"}
    assert usage["total_tokens"] == usage["prompt_tokens"] + usage["completion_tokens"]


def test_openai_chat_uses_last_user_message(base_url):
    _, payload = _request(
        base_url,
        "POST",
        "/v1/chat/completions",
        {"messages": [
            {"role": "user", "content": "first"},
            {"role": "assistant", "content": "reply"},
            {"role": "user", "content": "second"},
        ]},
    )
    assert payload["choices"][0]["message"]["content"] == "mock: second"


def test_rest_echo(base_url):
    body = {"a": 1, "nested": {"b": [1, 2, 3]}}
    status, payload = _request(base_url, "POST", "/rest/echo", body)
    assert status == 200
    assert payload == {"echo": body}


def test_website_chat_creates_and_echoes_session(base_url):
    status, payload = _request(
        base_url, "POST", "/website/chat", {"message": "hi", "session": None}
    )
    assert status == 200
    assert payload["reply"] == "website: hi"
    assert payload["session"]
    session = payload["session"]

    _, payload_2 = _request(
        base_url, "POST", "/website/chat", {"message": "again", "session": session}
    )
    assert payload_2["reply"] == "website: again"
    assert payload_2["session"] == session


def test_website_page(base_url):
    status, html = _request(base_url, "GET", "/website")
    assert status == 200
    assert "<form" in html
    assert "/website/chat" in html


def test_agent_submit_poll(base_url):
    status, payload = _request(base_url, "POST", "/agent/submit", {"input": "run it"})
    assert status == 202
    job_id = payload["job_id"]

    status, first = _request(base_url, "GET", f"/agent/jobs/{job_id}")
    assert status == 200
    assert first == {"status": "running", "result": None}

    status, second = _request(base_url, "GET", f"/agent/jobs/{job_id}")
    assert status == 200
    assert second == {"status": "done", "result": "agent: run it"}


def test_unknown_agent_job_is_404(base_url):
    status, payload = _request(base_url, "GET", "/agent/jobs/does-not-exist")
    assert status == 404
    assert payload["error"] == "unknown job"


def test_requests_are_recorded_and_cleared(base_url):
    _request(base_url, "POST", "/rest/echo", {"hello": "world"})

    status, recorded = _request(base_url, "GET", "/_requests")
    assert status == 200
    echo = [r for r in recorded if r["path"] == "/rest/echo"]
    assert len(echo) == 1
    entry = echo[0]
    assert entry["method"] == "POST"
    assert entry["body"] == {"hello": "world"}
    assert entry["headers"]["Content-Type"] == "application/json"

    _request(base_url, "DELETE", "/_requests")
    _, recorded_after = _request(base_url, "GET", "/_requests")
    assert recorded_after == []


def test_health_and_control_endpoints_are_not_recorded(base_url):
    _request(base_url, "GET", "/_health")
    _, recorded = _request(base_url, "GET", "/_requests")
    assert recorded == []
