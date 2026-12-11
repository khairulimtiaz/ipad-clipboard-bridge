"""Test clip_server.py without the iPad.

    python test_send.py            # send a sample image, verify clipboard
    python test_send.py --all      # also test 403 / 400 / 413 / GET /
    python test_send.py --host 192.168.1.5
"""
import argparse
import io
import socket
import sys
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageGrab

TOKEN = (Path(__file__).resolve().parent / "clip_token.txt").read_text().strip()


def post(url, body, token):
    req = urllib.request.Request(url, data=body, method="POST",
                                 headers={"X-Token": token})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


def sample_png(w=321, h=123):
    img = Image.new("RGB", (w, h), (30, 120, 200))
    ImageDraw.Draw(img).text((10, 10), "clip test", fill="white")
    b = io.BytesIO()
    img.save(b, "PNG")
    return b.getvalue()


def check(name, ok, detail=""):
    print(f"[{'PASS' if ok else 'FAIL'}] {name} {detail}")
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=5000)
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    base = f"http://{a.host}:{a.port}"
    url = base + "/clip"
    results = []

    code, text = post(url, sample_png(), TOKEN)
    results.append(check("valid image -> 200", code == 200 and text == "copied", f"({code} {text!r})"))
    clip = ImageGrab.grabclipboard()
    results.append(check("clipboard holds 321x123 image",
                         isinstance(clip, Image.Image) and clip.size == (321, 123),
                         f"({getattr(clip, 'size', clip)})"))
    try:
        import win32clipboard
        win32clipboard.OpenClipboard()
        try:
            has_png = win32clipboard.IsClipboardFormatAvailable(
                win32clipboard.RegisterClipboardFormat("PNG"))
            has_dib = win32clipboard.IsClipboardFormatAvailable(win32clipboard.CF_DIB)
        finally:
            win32clipboard.CloseClipboard()
        results.append(check("PNG + CF_DIB formats present", bool(has_png and has_dib)))
    except ImportError:
        pass

    if a.all:
        with urllib.request.urlopen(base + "/", timeout=5) as r:
            t = r.read().decode()
        results.append(check("GET / -> running", t == "clip server running", f"({t!r})"))

        code, _ = post(url, sample_png(), "wrong-token")
        results.append(check("wrong token -> 403", code == 403, f"({code})"))

        code, _ = post(url, b"this is not an image", TOKEN)
        results.append(check("non-image -> 400", code == 400, f"({code})"))

        # Claim 26 MB but send nothing; server must refuse before reading.
        with socket.create_connection((a.host, a.port), timeout=10) as s:
            s.sendall((f"POST /clip HTTP/1.1\r\nHost: x\r\nX-Token: {TOKEN}\r\n"
                       f"Content-Length: {26 * 1024 * 1024}\r\n\r\n").encode())
            resp = s.recv(1024).decode(errors="replace")
        code = int(resp.split()[1]) if resp.startswith("HTTP/") else None
        results.append(check("oversized -> 413", code == 413, f"({code})"))

    print("ALL PASSED" if all(results) else "SOME TESTS FAILED")
    sys.exit(0 if all(results) else 1)


if __name__ == "__main__":
    main()
