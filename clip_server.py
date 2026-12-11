"""iPad -> Windows clipboard image server.

POST raw PNG/JPEG bytes to /clip with header X-Token; the image is placed on
the Windows clipboard (registered "PNG" format + CF_DIB).
"""
import io
import logging
import secrets
import socket
import sys
import time
import winsound
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import win32clipboard
from PIL import Image

HOST = "0.0.0.0"
PORT = 5000
MAX_BYTES = 25 * 1024 * 1024
HERE = Path(__file__).resolve().parent
TOKEN_FILE = HERE / "clip_token.txt"
LOG_FILE = HERE / "clip_server.log"

log = logging.getLogger("clip")


def setup_logging():
    log.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s %(message)s", "%Y-%m-%d %H:%M:%S")
    fh = logging.FileHandler(LOG_FILE, encoding="utf-8")
    fh.setFormatter(fmt)
    log.addHandler(fh)
    if sys.stdout is not None:  # None under pythonw
        sh = logging.StreamHandler(sys.stdout)
        sh.setFormatter(fmt)
        log.addHandler(sh)


def load_token() -> bytes:
    if TOKEN_FILE.exists():
        tok = TOKEN_FILE.read_text(encoding="utf-8").strip()
        if tok:
            return tok.encode()
    tok = secrets.token_urlsafe(32)
    TOKEN_FILE.write_text(tok, encoding="utf-8")
    log.info("Generated new token, saved to %s", TOKEN_FILE)
    return tok.encode()


def local_ipv4s():
    ips = set()
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.add(info[4][0])
    except OSError:
        pass
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))  # no packets sent; just picks the route
            ips.add(s.getsockname()[0])
    except OSError:
        pass
    return sorted(ip for ip in ips if not ip.startswith("127."))


def open_clipboard(retries=10, delay=0.05):
    for i in range(retries):
        try:
            win32clipboard.OpenClipboard()
            return
        except Exception:
            if i == retries - 1:
                raise
            time.sleep(delay)


def set_clipboard(img: Image.Image):
    png = io.BytesIO()
    img.save(png, format="PNG")

    rgb = img
    if img.mode in ("RGBA", "LA", "P"):
        rgba = img.convert("RGBA")
        rgb = Image.new("RGB", rgba.size, (255, 255, 255))
        rgb.paste(rgba, mask=rgba.split()[3])
    elif img.mode != "RGB":
        rgb = img.convert("RGB")
    bmp = io.BytesIO()
    rgb.save(bmp, format="BMP")
    dib = bmp.getvalue()[14:]

    png_fmt = win32clipboard.RegisterClipboardFormat("PNG")
    open_clipboard()
    try:
        win32clipboard.EmptyClipboard()
        win32clipboard.SetClipboardData(png_fmt, png.getvalue())
        win32clipboard.SetClipboardData(win32clipboard.CF_DIB, dib)
    finally:
        win32clipboard.CloseClipboard()


class Handler(BaseHTTPRequestHandler):
    token = b""

    def log_message(self, *args):
        pass

    def reply(self, code, text, close=False):
        body = text.encode()
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        if close:
            self.send_header("Connection", "close")
            self.close_connection = True
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/":
            self.reply(200, "clip server running")
        else:
            self.reply(404, "not found")

    def do_POST(self):
        ip = self.client_address[0]
        if self.path != "/clip":
            return self.reply(404, "not found", close=True)

        given = (self.headers.get("X-Token") or "").encode()
        if not secrets.compare_digest(given, self.token):
            log.info("%s: rejected, bad token", ip)
            return self.reply(403, "bad token", close=True)

        cl = self.headers.get("Content-Length")
        if cl is None:
            log.info("%s: rejected, no Content-Length (chunked?)", ip)
            return self.reply(411, "Content-Length required", close=True)
        try:
            n = int(cl)
            if n < 0:
                raise ValueError
        except ValueError:
            log.info("%s: rejected, invalid Content-Length %r", ip, cl)
            return self.reply(400, "invalid Content-Length", close=True)
        if n > MAX_BYTES:
            log.info("%s: rejected, body too large (%d bytes)", ip, n)
            return self.reply(413, "too large", close=True)

        data = self.rfile.read(n)
        try:
            img = Image.open(io.BytesIO(data))
            img.load()
        except Exception:
            log.info("%s: rejected, not a valid image (%d bytes)", ip, len(data))
            return self.reply(400, "not an image")

        try:
            set_clipboard(img)
        except Exception as e:
            log.error("%s: clipboard error: %s", ip, e)
            return self.reply(500, f"clipboard error: {e}")

        winsound.MessageBeep()
        log.info("Copied %dx%d image", img.width, img.height)
        self.reply(200, "copied")


def main():
    setup_logging()
    Handler.token = load_token()
    server = HTTPServer((HOST, PORT), Handler)
    log.info("clip server listening on %s:%d", HOST, PORT)
    for ip in local_ipv4s():
        log.info("  URL: http://%s:%d/clip", ip, PORT)
    log.info("  Token (X-Token header): %s", Handler.token.decode())
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        log.info("shutting down")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
