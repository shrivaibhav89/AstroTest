# Hindi Kundali Web App

Local Kundali generator for Indian users. Calculation runs on your own server with Swiss Ephemeris through `pyswisseph`; no third-party astrology API is used.

## Run

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m uvicorn server.main:app --reload --host 127.0.0.1 --port 8000
```

Open:

```text
http://127.0.0.1:8000
```

## Optional Gemini Chat

The app works without AI. To use Gemini for better chat wording, set environment variables before starting the server:

```powershell
$env:GEMINI_API_KEY="your_rotated_gemini_key"
$env:GEMINI_MODEL="gemini-2.5-flash-lite"
python -m uvicorn server.main:app --reload --host 127.0.0.1 --port 8000
```

Do not commit API keys. If Gemini is not configured or fails, chat falls back to local rule-based answers.

For easier local testing, create `.env` in the project root:

```text
GEMINI_API_KEY=your_rotated_gemini_key
GEMINI_MODEL=gemini-2.5-flash-lite
```

## Notes

- Uses Lahiri ayanamsa and sidereal zodiac.
- Uses whole-sign houses for a stable Indian-style chart.
- Built-in place search covers common Indian cities in `server/data/indian_places.json`.
- For exact birthplace, enter latitude and longitude manually.
