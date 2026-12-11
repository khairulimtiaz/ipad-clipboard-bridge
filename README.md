# iPad → Windows clipboard bridge

Take a screenshot on an iPad with one tap and paste it straight into anything on a Windows laptop with Ctrl+V. No cloud service, no app to install on the iPad: an iOS Shortcut POSTs the image to a small Python server on the laptop, which puts it on the Windows clipboard.

```
iPad Shortcut ──POST /clip (X-Token, PNG/JPEG)──▶ clip_server.py ──▶ Windows clipboard (PNG + CF_DIB)
```

## How it works

- **`clip_server.py`**: a standard-library `http.server` that accepts `POST /clip` with the raw image as the body.
  - **Auth:** a random token (`secrets.token_urlsafe(32)`) generated on first run, checked with `secrets.compare_digest` to avoid timing leaks.
  - **Validation before work:** rejects a missing (411) or invalid (400) `Content-Length` and oversized bodies (413, 25 MB cap) before reading the body, then verifies the bytes really decode as an image (400).
  - **Clipboard:** writes both the registered `PNG` format (keeps transparency for apps that support it) and `CF_DIB` (for everything else), flattening alpha onto white for the DIB copy. Clipboard opening is retried because other apps can briefly hold the lock.
- **Network exposure:** the Windows firewall rule only allows inbound traffic from the local subnet on the Private profile (see [SETUP.md](SETUP.md)).
- **`test_send.py`**: 7 automated checks against a running server: a valid image returns 200 and lands on the clipboard at the right size, both clipboard formats are present, `GET /` health check, wrong token → 403, non-image → 400, and an oversized `Content-Length` → 413 (sent over a raw socket to prove the server refuses before reading).

## Run it

```
pip install -r requirements.txt
python clip_server.py          # prints the URL(s) and the token to put in the Shortcut
python test_send.py --all      # in another terminal
```

Full setup, including the iOS Shortcut, autostart and troubleshooting: [SETUP.md](SETUP.md).

## Notes

Windows only (uses `pywin32` and `winsound`). The token file and log are git-ignored. I wrote the spec and security model; the implementation was built with an AI coding assistant, then tested and deployed by me.
