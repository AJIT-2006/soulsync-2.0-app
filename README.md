# SoulSync 2.0 — Streamlit app

## Files
- `app.py`: Streamlit interface.
- `database.py`: local SQLite or remote Turso/libSQL database.
- `requirements.txt`: Python dependencies.

## Local run
```powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Without Turso environment variables, the app uses a local `soulsync.db`.

## Cloud secrets
In Streamlit Community Cloud → App → Settings → Secrets, add:

```toml
TURSO_DATABASE_URL = "libsql://YOUR_DATABASE.turso.io"
TURSO_AUTH_TOKEN = "YOUR_TURSO_AUTH_TOKEN"
HF_SPACE_ID = "YOUR_HUGGINGFACE_USERNAME/YOUR_SPACE_NAME"
```

Do not commit credentials or `secrets.toml` to GitHub.

## Important
This is a deployment starter. Before public use, test migration and authentication, add rate limiting and account recovery, establish a privacy policy/data deletion process, and verify the AI model output. Free AI hosting may sleep when idle.
