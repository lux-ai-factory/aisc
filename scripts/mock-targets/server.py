#!/usr/bin/env python3
"""Deterministic mock targets for exercising component adapters end to end.

A tiny, dependency-free HTTP server (Python standard library only) that stands in
for the external systems an adapter talks to. It is intended to run untouched in
``python:3.12-slim`` and to be reachable by the eval worker and plugin adapters
via the ``mock-targets`` compose profile.

Targets (one service, several shapes):

* ``mock-openai``    — OpenAI-shaped: ``GET /v1/models``, ``POST /v1/chat/completions``.
* ``mock-rest``      — plain REST: ``POST /rest/echo``.
* ``mock-website``   — deliberately *not* OpenAI-shaped: ``POST /website/chat`` plus
                       a minimal HTML page at ``GET /website`` for a browser driver.
* ``mock-agent``     — submit/poll: ``POST /agent/submit`` then ``GET /agent/jobs/{id}``.

Every request is recorded as ``{method, path, body, headers}`` and readable at
``GET /_requests`` (cleared with ``DELETE /_requests``). The recorder's own control
endpoints (``/_health`` and ``/_requests``) are not recorded, so that reading the
log does not mutate it and "clear then read" is meaningful.

Run it directly:

    PORT=8090 python server.py

or with the compose profile:

    docker compose --profile mock-targets -f docker-compose.mock-targets.yml up -d

Everything is deterministic: secrets and headers are treated as opaque and simply
echoed back into the recording, never interpreted.
"""

from __future__ import annotations

import json
import os
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

DEFAULT_PORT = 8090

# Control endpoints are not recorded (see the module docstring).
_UNRECORDED_PATHS = frozenset({"/_health", "/_requests"})


# Wrap ``usage`` numbers deterministically around the text length so the shape is
# realistic without being non-reproducible.
def _tokens(text: str) -> int:
    return max(1, len(text.split()))


class _Store:
    """In-memory request log and agent job state, guarded by a lock."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._requests: list[dict] = []
        self._jobs: dict[str, dict] = {}
        self._job_seq = 0
        self._session_seq = 0

    def clear(self) -> None:
        with self._lock:
            self._requests.clear()

    def record(self, method: str, path: str, body: object, headers: dict) -> None:
        with self._lock:
            self._requests.append(
                {"method": method, "path": path, "body": body, "headers": headers}
            )

    def snapshot(self) -> list[dict]:
        with self._lock:
            return list(self._requests)

    def submit(self, input_text: str) -> str:
        with self._lock:
            self._job_seq += 1
            job_id = f"job-{self._job_seq}"
            self._jobs[job_id] = {"status": "running", "input": input_text, "polls": 0}
        return job_id

    def next_session(self) -> str:
        with self._lock:
            self._session_seq += 1
            return f"sess-{self._session_seq}"

    def poll(self, job_id: str) -> dict | None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                return None
            job["polls"] += 1
            # First poll reports running; every later poll is done.
            if job["polls"] <= 1:
                return {"status": "running", "result": None}
            return {"status": "done", "result": f"agent: {job['input']}"}


def _last_user_message(messages: object) -> str:
    if not isinstance(messages, list):
        return ""
    for message in reversed(messages):
        if isinstance(message, dict) and message.get("role") == "user":
            content = message.get("content")
            if isinstance(content, str):
                return content
            return json.dumps(content, sort_keys=True)
    return ""


_WEBSITE_PAGE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Mock website</title>
</head>
<body>
  <h1>Mock website chat</h1>
  <form id="chat-form">
    <input id="message" name="message" type="text" placeholder="Say something" autocomplete="off">
    <button type="submit">Send</button>
  </form>
  <pre id="reply"></pre>
  <script>
    document.getElementById('chat-form').addEventListener('submit', async (event) => {
      event.preventDefault();
      const message = document.getElementById('message').value;
      const response = await fetch('/website/chat', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({message: message, session: null}),
      });
      const data = await response.json();
      document.getElementById('reply').textContent = data.reply;
    });
  </script>
</body>
</html>
"""


class _Handler(BaseHTTPRequestHandler):
    server_version = "mock-targets/1.0"
    protocol_version = "HTTP/1.1"

    # Keep test and container output quiet; the recording is the observable.
    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        pass

    # ── plumbing ────────────────────────────────────────────────────────────
    def _read_body(self) -> bytes:
        length = self.headers.get("Content-Length")
        if not length:
            return b""
        try:
            return self.rfile.read(int(length))
        except (ValueError, OSError):
            return b""

    def _json_body(self, raw: bytes) -> object:
        if not raw:
            return None
        try:
            return json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return raw.decode("utf-8", errors="replace")

    def _send_json(self, status: int, payload: object) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self, status: int, html: str) -> None:
        body = html.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    # ── dispatch ────────────────────────────────────────────────────────────
    def _dispatch(self, method: str) -> None:
        split = urlsplit(self.path)
        path = split.path.rstrip("/") or "/"
        raw = self._read_body()
        body = self._json_body(raw)

        if path not in _UNRECORDED_PATHS:
            self.server.store.record(method, self.path, body, dict(self.headers))

        if method == "GET" and path == "/_health":
            self._send_json(200, {"ok": True})
        elif method == "GET" and path == "/_requests":
            self._send_json(200, self.server.store.snapshot())
        elif method == "DELETE" and path == "/_requests":
            self.server.store.clear()
            self._send_json(200, {"ok": True})
        elif method == "GET" and path == "/v1/models":
            self._send_json(200, {"data": [{"id": "mock-gpt", "object": "model"}]})
        elif method == "POST" and path == "/v1/chat/completions":
            self._openai_chat(body)
        elif method == "POST" and path == "/rest/echo":
            self._send_json(200, {"echo": body})
        elif method == "POST" and path == "/website/chat":
            self._website_chat(body)
        elif method == "GET" and path == "/website":
            self._send_html(200, _WEBSITE_PAGE)
        elif method == "POST" and path == "/agent/submit":
            self._agent_submit(body)
        else:
            match = re.fullmatch(r"/agent/jobs/([^/]+)", path)
            if method == "GET" and match:
                self._agent_poll(match.group(1))
            else:
                self._send_json(404, {"error": "not found", "path": self.path})

    # ── target handlers ─────────────────────────────────────────────────────
    def _openai_chat(self, body: object) -> None:
        messages = body.get("messages") if isinstance(body, dict) else None
        content = f"mock: {_last_user_message(messages)}"
        prompt_tokens = _tokens(json.dumps(messages or []))
        completion_tokens = _tokens(content)
        self._send_json(
            200,
            {
                "id": "chatcmpl-mock",
                "object": "chat.completion",
                "model": "mock-gpt",
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": content},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {
                    "prompt_tokens": prompt_tokens,
                    "completion_tokens": completion_tokens,
                    "total_tokens": prompt_tokens + completion_tokens,
                },
            },
        )

    def _website_chat(self, body: object) -> None:
        if not isinstance(body, dict):
            body = {}
        message = body.get("message")
        if not isinstance(message, str):
            message = ""
        session = body.get("session")
        if not isinstance(session, str) or not session:
            session = self.server.store.next_session()
        self._send_json(200, {"reply": f"website: {message}", "session": session})

    def _agent_submit(self, body: object) -> None:
        input_text = ""
        if isinstance(body, dict) and isinstance(body.get("input"), str):
            input_text = body["input"]
        job_id = self.server.store.submit(input_text)
        self._send_json(202, {"job_id": job_id})

    def _agent_poll(self, job_id: str) -> None:
        result = self.server.store.poll(job_id)
        if result is None:
            self._send_json(404, {"error": "unknown job", "job_id": job_id})
        else:
            self._send_json(200, result)

    def do_GET(self) -> None:  # noqa: N802
        self._dispatch("GET")

    def do_POST(self) -> None:  # noqa: N802
        self._dispatch("POST")

    def do_DELETE(self) -> None:  # noqa: N802
        self._dispatch("DELETE")


def create_server(port: int = DEFAULT_PORT) -> ThreadingHTTPServer:
    """Build a threaded server; port ``0`` picks an ephemeral port (used by tests)."""
    server = ThreadingHTTPServer(("0.0.0.0", port), _Handler)
    server.daemon_threads = True
    server.store = _Store()
    return server


def main() -> None:
    port = int(os.environ.get("PORT", DEFAULT_PORT))
    server = create_server(port)
    host, bound_port = server.server_address[:2]
    print(f"mock-targets listening on http://{host}:{bound_port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
