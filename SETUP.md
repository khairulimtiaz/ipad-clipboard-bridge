# iPad → Windows clipboard: setup

## a) Install and run

```
pip install -r requirements.txt
python clip_server.py
```

On first run the server creates `clip_token.txt` and prints the token and the URL(s) to use, for example `http://192.168.1.23:5000/clip`. All output also goes to `clip_server.log` next to the script.

**Firewall (Private networks only).** If Windows asks, tick **Private networks** only and leave Public unticked. To add the rule yourself, run this in an **admin** PowerShell:

```
New-NetFirewallRule -DisplayName "clip_server 5000" -Direction Inbound -Protocol TCP -LocalPort 5000 -Profile Private -RemoteAddress LocalSubnet -Action Allow
```

Also make sure your Wi-Fi network is set to Private: Settings › Network & internet › Wi-Fi › (your network) › Network profile type › **Private**.

Check that it works by opening `http://<laptop-ip>:5000/` in iPad Safari. It should show `clip server running`.

## b) Start automatically at login

Create `start_clip.bat` (adjust both paths):

```bat
@echo off
start "" "C:\Path\To\Python\pythonw.exe" "C:\Path\To\clip_server.py"
```

Press Win+R, type `shell:startup`, and put the .bat file (or a shortcut to it) in that folder. `pythonw` runs without a console window. Use `clip_server.log` to see what it's doing, and stop it from Task Manager (pythonw.exe).

## c) iPad Shortcut

1. Open Shortcuts and tap **+**. Name it "Clip to PC".
2. *(Optional)* **Wait** 1 second. Add this first if Control Center or the AssistiveTouch menu shows up in the screenshot.
3. **Take Screenshot**.
4. **Get Contents of URL**
   - URL: `http://<laptop-ip>:5000/clip`
   - Tap ▸ to expand. Method: **POST**
   - Headers: add `X-Token` = the contents of `clip_token.txt`
   - Request Body: **File**, set to the **Screenshot** variable
5. **Show Notification**, with the text set to **Contents of URL**. It should say `copied`.

The first time you run it, iPadOS asks whether Shortcuts may access devices on your local network. Tap **Allow**.

**One-tap triggers**
- **Control Center:** open Control Center, long-press an empty area (or tap +), choose Add a Control › Shortcuts › Run Shortcut, then pick "Clip to PC".
- **AssistiveTouch:** Settings › Accessibility › Touch › AssistiveTouch. Turn it on, then under Custom Actions set Single-Tap, Double-Tap or Long Press to "Clip to PC". You can also add it to the top-level menu.

**Final check:** run the shortcut, then click in the claude.ai chat box in your laptop browser and press **Ctrl+V**. The screenshot should attach as an image.

## d) Troubleshooting

- **Safari can't reach the server:** check that the firewall rule exists and that the network profile is **Private**. With the Public profile the rule doesn't apply. Make sure the server is still running (`clip_server.log`).
- **Wrong IP:** the laptop's IP can change between networks or after a reconnect. Restart the server, use one of the URLs it prints, and update the Shortcut.
- **University / campus Wi-Fi:** these networks often block device-to-device traffic (client isolation). Use Windows Mobile Hotspot instead: Settings › Network & internet › Mobile hotspot › On, then join the iPad to it. The laptop is usually `192.168.137.1`, so test `http://192.168.137.1:5000/` in Safari first. Set the hotspot's network profile to Private if Windows shows it as Public. The `LocalSubnet` firewall rule covers it.
- **iPad Local Network permission:** if you tapped "Don't Allow", go to Settings › Privacy & Security › Local Network and turn on **Shortcuts**. Safari tests can still work while the Shortcut fails, which points to this setting.
- **403 bad token:** the X-Token header doesn't match `clip_token.txt`. Watch for stray spaces. If you delete the file, a new token is generated.
- **411 Content-Length required:** the Shortcut sent a chunked body with no length. Make sure Request Body is **File** (not Form or JSON) and points straight at the screenshot. If it still happens, add **Convert Image** (to PNG or JPEG) between Take Screenshot and Get Contents of URL, so the body is a fixed-size file.
- **400 not an image:** the body wasn't the image. The Request Body is probably set to the wrong variable.
- **413 too large:** the body is over 25 MB. Add a **Convert Image** → JPEG step.
- **Paste gives nothing:** check that the log says `Copied WxH image`. Clipboard history or a manager app holding the clipboard can block it briefly; send it again.
