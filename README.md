# GST Invoice Extractor (Stop Point 1)

Upload a photo of an invoice → OCR reads the text → an LLM pulls out structured fields
(vendor, GSTIN, amount, tax, date) → stored and shown in a table, with low-confidence
fields flagged for human review.

## 1. Install system dependency (OCR engine)

Tesseract is the OCR engine `pytesseract` calls under the hood — it's a separate install, not just a pip package.

- **Ubuntu/Debian/WSL:** `sudo apt-get install tesseract-ocr`
- **Mac:** `brew install tesseract`
- **Windows:** install from https://github.com/UB-Mannheim/tesseract/wiki and add it to PATH

## 2. Backend setup

```bash
cd backend
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# edit .env and paste your real ANTHROPIC_API_KEY
uvicorn main:app --reload --port 8000
```

Leave this running. Visit http://127.0.0.1:8000 — you should see `{"status": "ok"}`.

## 3. Frontend

No build step needed. Just open `frontend/index.html` directly in your browser
(double-click it, or right-click → Open With → Browser).

Upload a clear photo of an invoice and click Extract.

## How it works (for your resume writeup)

1. **OCR** (`pytesseract`) converts the image to raw text — this step is "dumb" text
   extraction, no understanding of structure.
2. **LLM extraction** takes that raw text and a strict JSON schema prompt, and returns
   structured fields — this is where "vendor name," "GSTIN," etc. get identified.
3. **Confidence scoring** — the model self-reports how sure it is about each field, so
   low-confidence fields get flagged in the UI (yellow highlight) instead of silently
   trusting a possibly-wrong extraction. This is the "reliability layer" that separates
   this from a naive LLM wrapper.
4. **SQLite storage** keeps a history of every processed invoice.

## Next milestones (whenever you have time)

- **Stop Point 2:** add an editable review UI so a human can correct flagged fields
  (right now they're just displayed, not editable) + basic GSTIN format validation.
- **Stop Point 3:** auth, deploy backend (Render/Railway) + frontend (Vercel/Netlify),
  swap the plain JS frontend for React if you want the polish.

## Troubleshooting

- **"TesseractNotFoundError"** → Tesseract isn't installed or not on PATH (step 1).
- **"ANTHROPIC_API_KEY is not set"** → check your `.env` file is in `backend/` and has
  a real key, and that you restarted `uvicorn` after editing it.
- **Frontend can't reach backend** → make sure `uvicorn` is running and the URL in
  `app.js` (`API_BASE`) matches where it's running.
