AVIATOR INTELLIGENCE - EXTENSION + SQLITE BACKEND
=================================================
This package combines the existing Telegram/FastAPI/SQLite project with a Chrome extension.

IMPORTANT DATA LIMITATION
The extension reads visible .payout text and sends a complete visible-history snapshot.
The game page does not currently expose a verified round ID in this collector. Therefore
the backend stores each received snapshot value as a candidate record and may contain
duplicates across snapshots. Do not treat these records as a unique, authoritative round
history. The extension is for permitted visible-data research only; do not bypass access
controls, inspect private endpoints, or collect session tokens.

BACKEND SETUP
1. Install Python 3.10+ and Tesseract OCR if you want Telegram screenshot OCR.
2. Install requirements: py -m pip install -r requirements.txt
3. Copy .env.example to .env.
4. Set BOT_TOKEN to your Telegram bot token locally (never share it).
5. Set EXTENSION_API_KEY to a long random secret. Use the exact same value in the extension popup.
6. Start: py -m uvicorn app:app --host 0.0.0.0 --port 8000
7. Test /health and open the dashboard.

CHROME EXTENSION
1. Open aviator_collector/manifest.json.
2. Replace https://YOUR-RENDER-SERVICE.onrender.com/* with your exact backend origin.
3. Open chrome://extensions, enable Developer mode, click Load unpacked, select aviator_collector.
4. Open the extension popup. Set Backend URL and the same EXTENSION_API_KEY; enable auto-send; Save Settings.
5. Reload the game tab. Verify popup last-sync status and backend dashboard.
6. The extension sends only when the visible multiplier snapshot changes.

SECURITY
- Never upload .env, BOT_TOKEN, EXTENSION_API_KEY, database files, cookies, or session URLs to GitHub.
- Use HTTPS for a deployed backend.
- Keep API key private. If exposed, rotate it in .env and extension settings.

DATA
- SQLite file defaults to aviator.db in project folder.
- Browser extension local storage holds latestCapture and settings.
- Backend endpoint: POST /api/extension/snapshot with X-Extension-Key header.
- This version stores candidates from snapshots; duplicates may occur because round IDs are not captured.
- Back up aviator.db regularly. Render ephemeral disk may lose SQLite data after restart/redeploy unless persistent storage is configured.

STATISTICAL NOTE
Past multipliers cannot reliably predict future crash points. Scenarios are historical resamples, not forecasts.
