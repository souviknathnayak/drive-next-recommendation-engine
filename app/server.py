"""Small standard-library HTTP server for the demo UI and JSON API."""
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .catalog import DEMO_CATALOG
from .engine import RecommendationAgent, fairness_audit

INDEX = Path(__file__).parent / "static" / "index.html"
MAX_BODY_BYTES = 1_000_000
agent = RecommendationAgent()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path == "/":
            self._send(200, INDEX.read_bytes(), "text/html; charset=utf-8")
        elif self.path == "/api/status":
            self._json(200, {"monitor": agent.monitor.snapshot()})
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 <= length <= MAX_BODY_BYTES:
                return self._json(413, {"error": "request body too large"})
            body = json.loads(self.rfile.read(length))
            if not isinstance(body, dict):
                raise ValueError("body must be a JSON object")
            if self.path == "/api/recommend":
                self._json(
                    200,
                    agent.recommend(
                        body.get("profile", {}),
                        body.get("session_events", []),
                        body.get("catalog", DEMO_CATALOG),
                    ),
                )
            elif self.path == "/api/fairness-audit":
                self._json(200, fairness_audit(body.get("rows", [])))
            else:
                self._json(404, {"error": "not found"})
        except ValueError as exc:  # includes malformed JSON
            self._json(400, {"error": str(exc)})

    def _json(self, status: int, value: dict) -> None:
        self._send(status, json.dumps(value).encode(), "application/json")

    def _send(self, status: int, data: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *_: object) -> None:
        pass


def main() -> None:
    host, port = os.getenv("HOST", "127.0.0.1"), int(os.getenv("PORT", "8080"))
    print(f"DriveNext listening at http://{host}:{port}")
    ThreadingHTTPServer((host, port), Handler).serve_forever()


if __name__ == "__main__":
    main()
