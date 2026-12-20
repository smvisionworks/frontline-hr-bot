"""Local test server for the bot. Standard library only.

Run from anywhere:  .venv\\Scripts\\python bot/server.py
Then open http://127.0.0.1:8765
"""
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

from bot.engine import Bot  # noqa: E402

PORT = 8765
PAGE = (ROOT / "bot" / "static" / "index.html").read_bytes()
BOT = Bot()


class Handler(BaseHTTPRequestHandler):
    def _send(self, body, ctype="application/json", status=200):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", f"{ctype}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/":
            self._send(PAGE, "text/html")
        elif self.path == "/api/workers":
            self._send([{"phone": p, "name": f"{w['name']} {w['surname']}",
                         "role": w["role"]} for p, w in BOT.workers.items()]
                       + [{"phone": "0719999999", "name": "Unknown number", "role": ""}])
        elif self.path == "/api/inbox":
            self._send(BOT.inbox[::-1])
        else:
            self._send({"error": "not found"}, status=404)

    def do_POST(self):
        if self.path != "/api/message":
            return self._send({"error": "not found"}, status=404)
        length = int(self.headers.get("Content-Length", 0))
        try:
            data = json.loads(self.rfile.read(length) or b"{}")
            text = str(data["text"]).strip()[:500]
            phone = str(data["phone"])
        except (ValueError, KeyError):
            return self._send({"error": "send JSON with phone and text"}, status=400)
        if not text:
            return self._send({"error": "empty message"}, status=400)
        self._send(BOT.handle(phone, text))

    def log_message(self, fmt, *args):
        sys.stderr.write("%s\n" % (fmt % args))


if __name__ == "__main__":
    print(f"Bot ready on http://127.0.0.1:{PORT}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
