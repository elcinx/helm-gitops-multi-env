"""Küçük demo uygulaması: sürüm ve ortam bilgisini gösterir.

Odak uygulama değil, Helm + GitOps dağıtım hattıdır. /version çıktısı
promotion ve rollback demosunda hangi sürümün çalıştığını gösterir.
"""
import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer

APP_VERSION = os.getenv("APP_VERSION", "1.0.0")
APP_ENV = os.getenv("APP_ENV", "local")
# Key Vault'tan External Secrets ile gelir; değerin kendisi asla yazdırılmaz.
SECRET_LOADED = bool(os.getenv("APP_SECRET"))


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json"):
        data = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/health":
            self._send(200, json.dumps({"status": "ok"}))
        elif self.path == "/version":
            self._send(200, json.dumps({
                "version": APP_VERSION,
                "environment": APP_ENV,
                "secret_loaded": SECRET_LOADED,
            }))
        elif self.path == "/":
            html = (f"<h1>Helm + GitOps demo</h1><p>Ortam: <b>{APP_ENV}</b></p>"
                    f"<p>Sürüm: <b>{APP_VERSION}</b></p>"
                    f"<p>Secret yüklendi mi: <b>{SECRET_LOADED}</b></p>")
            self._send(200, html, "text/html; charset=utf-8")
        else:
            self._send(404, json.dumps({"error": "not found"}))


if __name__ == "__main__":
    HTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
