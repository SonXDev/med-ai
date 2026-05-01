import io
import json
import os
import re

import pdfplumber
import pytesseract
from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from openai import OpenAI
from pdf2image import convert_from_bytes
from pydantic import BaseModel

load_dotenv()

app = FastAPI(title="Medical PDF Simplifier API")


def get_openai_client() -> OpenAI:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise HTTPException(status_code=500, detail="OPENAI_API_KEY not found. Check your .env file.")
    return OpenAI(api_key=api_key)


def clean_text(text: str) -> str:
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[^\x20-\x7E\n]", "", text)
    return text.strip()


def extract_text_from_pdf_with_pdfplumber(pdf_bytes: bytes) -> str:
    try:
        extracted_parts = []
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            for page in pdf.pages:
                page_text = (page.extract_text() or "").strip()
                if page_text:
                    extracted_parts.append(page_text)
        return "\n\n".join(extracted_parts).strip()
    except Exception:
        return ""


def extract_text_from_pdf_with_ocr(pdf_bytes: bytes) -> str:
    try:
        images = convert_from_bytes(pdf_bytes, poppler_path=os.getenv("POPPLER_PATH") or None)
        extracted_parts = []
        for image in images:
            text = pytesseract.image_to_string(image).strip()
            if text:
                extracted_parts.append(text)
        extracted_text = "\n\n".join(extracted_parts).strip()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"OCR failed: {exc}") from exc

    if not extracted_text:
        raise HTTPException(status_code=422, detail="OCR completed but no text was extracted.")
    return extracted_text


def extract_text_from_pdf(pdf_bytes: bytes) -> str:
    extracted_text = extract_text_from_pdf_with_pdfplumber(pdf_bytes)
    if extracted_text:
        return extracted_text
    return extract_text_from_pdf_with_ocr(pdf_bytes)


def simplify_text_with_openai(client: OpenAI, text: str) -> dict:
    try:
        text = clean_text(text)[:12000]

        prompt = f"""You are an educational medical text simplifier. Analyze this medical report and return ONLY valid JSON.

Do not provide a diagnosis. Do not prescribe medicines or treatment. Keep it educational only.

Return this exact JSON structure:
{{
  "summary": "Plain English summary of the report in 2-3 sentences.",
  "key_findings": ["finding 1", "finding 2"],
  "abnormal_values": ["abnormal test or value with brief explanation"],
  "advice": "Questions or actions the patient can discuss with their doctor."
}}

Report:
{text}"""

        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"OpenAI request failed: {exc}") from exc

    raw = (response.choices[0].message.content or "").strip()
    if not raw:
        raise HTTPException(status_code=502, detail="OpenAI returned an empty response.")

    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=502, detail="OpenAI returned invalid JSON.") from exc


class ChatRequest(BaseModel):
    report_text: str
    question: str


@app.post("/chat")
async def chat_endpoint(req: ChatRequest) -> dict:
    client = get_openai_client()
    try:
        prompt = f"""You are a helpful medical assistant. A patient has uploaded the following medical report and has a question.

Answer in simple, plain English. Do not diagnose or prescribe. Suggest consulting a licensed clinician for medical decisions.

Report:
{req.report_text[:8000]}

Question: {req.question}"""

        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"OpenAI request failed: {exc}") from exc

    answer = (response.choices[0].message.content or "").strip()
    if not answer:
        raise HTTPException(status_code=502, detail="OpenAI returned an empty response.")

    return {"answer": answer}


@app.post("/upload")
async def upload_pdf(file: UploadFile = File(...)) -> dict:
    filename = file.filename or ""
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    pdf_bytes = await file.read()
    if not pdf_bytes:
        raise HTTPException(status_code=400, detail="Uploaded PDF is empty.")

    extracted_text = extract_text_from_pdf(pdf_bytes)
    if len(extracted_text) < 50:
        raise HTTPException(
            status_code=422,
            detail="Extracted text is too short. The PDF may be image-only, empty, or corrupted. Try a different file.",
        )
    client = get_openai_client()
    structured = simplify_text_with_openai(client, extracted_text)

    return {
        "status": "success",
        "filename": filename,
        "report_text": extracted_text,
        **structured,
    }
