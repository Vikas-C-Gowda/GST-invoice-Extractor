"""
GST Invoice Automation - Backend
---------------------------------
Flow: image upload -> OCR (pytesseract) -> LLM structured extraction -> store in SQLite -> return JSON

Run:
    uvicorn main:app --reload --port 8000
"""

import os
import io
import json
import sqlite3
from datetime import datetime, timezone

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from PIL import Image
import pytesseract
from google import genai
from google.genai import types
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(title="GST Invoice Extractor")

# Allow the simple frontend (opened as a local file or served separately) to call this API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

DB_PATH = os.path.join(os.path.dirname(__file__), "invoices.db")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
MODEL_NAME = os.getenv("MODEL_NAME", "gemini-2.5-flash")

client = genai.Client(api_key=GEMINI_API_KEY) if GEMINI_API_KEY else None
# The exact fields we want out of every invoice. Keeping this in one place
# makes it easy to extend later (e.g. add "line_items") without touching the rest of the code.
EXTRACTION_SCHEMA_DESCRIPTION = """
Return ONLY a JSON object (no markdown, no commentary) with this exact shape:
{
  "vendor_name": string or null,
  "gstin": string or null,          // 15-character GST Identification Number
  "invoice_number": string or null,
  "invoice_date": string or null,   // format YYYY-MM-DD if determinable, else the raw text
  "taxable_amount": number or null, // amount before tax
  "tax_amount": number or null,     // total GST charged (CGST+SGST+IGST combined)
  "total_amount": number or null,   // final payable amount
  "confidence": {                   // your OWN confidence 0.0-1.0 for each field above, based on how clearly it appeared in the text
    "vendor_name": number,
    "gstin": number,
    "invoice_number": number,
    "invoice_date": number,
    "taxable_amount": number,
    "tax_amount": number,
    "total_amount": number
  }
}
If a field cannot be determined from the text, set it to null and give it a low confidence score.
"""


def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS invoices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            vendor_name TEXT,
            gstin TEXT,
            invoice_number TEXT,
            invoice_date TEXT,
            taxable_amount REAL,
            tax_amount REAL,
            total_amount REAL,
            confidence_json TEXT,
            raw_ocr_text TEXT,
            created_at TEXT
        )
        """
    )
    conn.commit()
    conn.close()


init_db()


def run_ocr(image_bytes: bytes) -> str:
    image = Image.open(io.BytesIO(image_bytes))
    text = pytesseract.image_to_string(image)
    return text


def extract_fields_with_llm(ocr_text: str) -> dict:
    if client is None:
        raise HTTPException(
            status_code=500,
            detail="GEMINI_API_KEY is not set. Add it to backend/.env",
        )

    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=f"OCR TEXT:\n{ocr_text}",
        config=types.GenerateContentConfig(
            system_instruction=(
                "You extract structured data from OCR text of Indian GST invoices. "
                "The OCR text may contain errors, garbled characters, or missing lines. "
                "Do your best to identify the fields even with noisy input. "
                + EXTRACTION_SCHEMA_DESCRIPTION
            ),
            temperature=0,
            response_mime_type="application/json",
        ),
    )

    raw = (response.text or "").strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        raise HTTPException(status_code=502, detail=f"Model did not return valid JSON: {raw[:300]}")

def save_invoice(fields: dict, ocr_text: str) -> int:
    conn = sqlite3.connect(DB_PATH)
    cur = conn.execute(
        """
        INSERT INTO invoices
            (vendor_name, gstin, invoice_number, invoice_date, taxable_amount, tax_amount, total_amount, confidence_json, raw_ocr_text, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            fields.get("vendor_name"),
            fields.get("gstin"),
            fields.get("invoice_number"),
            fields.get("invoice_date"),
            fields.get("taxable_amount"),
            fields.get("tax_amount"),
            fields.get("total_amount"),
            json.dumps(fields.get("confidence", {})),
            ocr_text,
            datetime.now(timezone.utc).isoformat(),
        ),
    )
    conn.commit()
    invoice_id = cur.lastrowid
    conn.close()
    return invoice_id


@app.post("/extract")
async def extract_invoice(file: UploadFile = File(...)):
    if not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Please upload an image file (jpg/png).")

    image_bytes = await file.read()
    ocr_text = run_ocr(image_bytes)

    if not ocr_text.strip():
        raise HTTPException(status_code=422, detail="No text could be read from this image. Try a clearer photo.")

    fields = extract_fields_with_llm(ocr_text)
    invoice_id = save_invoice(fields, ocr_text)

    return {"id": invoice_id, "ocr_text": ocr_text, **fields}


@app.get("/invoices")
def list_invoices():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute("SELECT * FROM invoices ORDER BY id DESC").fetchall()
    conn.close()
    result = []
    for row in rows:
        d = dict(row)
        d["confidence"] = json.loads(d.pop("confidence_json") or "{}")
        result.append(d)
    return result


@app.get("/")
def health_check():
    return {"status": "ok", "message": "GST Invoice Extractor API is running"}
