# Smart Sign Language Interpreter

**Text-to-Avatar Sign Language Translator** — converts typed text and spoken phrases into sequential animated sign language gestures (`.mp4` avatar animations) with multi-dialect support (`ASL` / `ISL`), custom SQLite dictionary expansion, and optional user accounts.

## Tech Stack
- **Frontend:** HTML, CSS, JavaScript (with Web Speech API for Speech-to-Sign)
- **Backend:** Python (Flask)
- **Database:** SQLite (`sign_language.db`, automatically copied to `/tmp/sign_language.db` on Vercel)
- **Avatar / Animations:** Pre-rendered H.264 `.mp4` animations in `public/static/animations/` with PNG sequence thumbnails in `public/static/thumbnails/`
- **Hosting:** Ready for Vercel (`vercel.json` + `api/index.py` + `public/`) and local development (`app.py`)

## Project Structure
```text
├── api/
│   └── index.py               # Vercel serverless WSGI & Flask routes
├── public/
│   ├── css/style.css          # Responsive UI styles
│   ├── js/app.js              # Sequential MP4 player, Speech-to-Sign, modals
│   └── static/
│       ├── animations/*.mp4   # Pre-rendered avatar sign language videos
│       └── thumbnails/*.png   # Sequence strip thumbnails
├── scripts/
│   └── generate_animations.py # Re-generates MP4s, thumbnails, and SQLite seed
├── templates/
│   └── index.html             # Main web interface
├── app.py                     # Local dev entrypoint
├── db.py                      # SQLite schema, seeding, and query helpers
├── requirements.txt           # Python dependencies
└── vercel.json                # Vercel rewrite configuration
```

## Run Locally
```bash
pip install -r requirements.txt
python app.py
```
Open `http://127.0.0.1:5000` in your browser.

## Deploy to Vercel
1. Push this repository to GitHub (or deploy directly with Vercel CLI: `vercel --prod`).
2. Vercel detects `requirements.txt` and `vercel.json`, serves `public/` via CDN, and routes dynamic Flask endpoints (`/`, `/translate`, `/api/*`) to `api/index.py`.
3. Optionally set `SECRET_KEY` in Vercel Project Environment Variables for production session cookies.
