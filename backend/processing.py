import io
import os
from pathlib import Path

import fitz  # PyMuPDF
import pandas as pd
import pytesseract
from PIL import Image, ImageOps

import models
import vector_store
from database import SessionLocal

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"

TESSERACT_PATH = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
if os.path.exists(TESSERACT_PATH):
    pytesseract.pytesseract.tesseract_cmd = TESSERACT_PATH


def tesseract_available():
    try:
        pytesseract.get_tesseract_version()
        return True
    except Exception:
        return False


def set_stage(db, doc, stage, status=None):
    doc.stage = stage
    if status:
        doc.status = status
    db.commit()


# ---------- reading each file type: returns [(page_number, text), ...] ----------
def ocr_page(page):
    pix = page.get_pixmap(dpi=300)
    img = Image.open(io.BytesIO(pix.tobytes("png"))).convert("L")
    img = ImageOps.autocontrast(img)
    return pytesseract.image_to_string(img)


def extract_pdf(path, on_ocr_start):
    pages, used_ocr = [], False
    with fitz.open(path) as pdf:
        for i, page in enumerate(pdf):
            text = page.get_text() or ""
            if len(text.strip()) < 30:               # almost empty: probably a scan
                if tesseract_available():
                    if not used_ocr:
                        on_ocr_start()
                    used_ocr = True
                    text = ocr_page(page)
                else:
                    text = ""
            pages.append((i + 1, text))
    return pages, used_ocr


def extract_txt(path):
    raw = Path(path).read_bytes()
    return [(1, raw.decode("utf-8", errors="replace"))]


def extract_docx(path):
    from docx import Document as DocxDocument

    d = DocxDocument(path)
    parts = [p.text for p in d.paragraphs if p.text.strip()]
    for table in d.tables:
        for row in table.rows:
            parts.append(" | ".join(c.text.strip() for c in row.cells))
    return [(1, "\n".join(parts))]


def extract_table(path, ext, filename):
    """CSV/Excel: index a summary now. Exact calculations come in a later phase."""
    if ext == "csv":
        try:
            df = pd.read_csv(path)
        except UnicodeDecodeError:
            df = pd.read_csv(path, encoding="latin-1")
    else:
        df = pd.read_excel(path)          # first sheet

    lines = [
        f"Dataset: {filename}",
        f"Rows: {len(df)}, Columns: {df.shape[1]}",
        "Columns:",
    ]
    lines += [f"- {c} ({df[c].dtype})" for c in df.columns]
    lines += ["First rows:", df.head(5).to_string()]
    return [(1, "\n".join(lines))]


def chunk_text(text, size=300, overlap=50):
    words = text.split()
    chunks, start = [], 0
    while start < len(words):
        chunks.append(" ".join(words[start : start + size]))
        start += size - overlap
    return chunks


# ---------- the whole pipeline ----------
def process_document(doc_id: int):
    db = SessionLocal()
    try:
        doc = db.get(models.Document, doc_id)
        if doc is None:
            return

        user_id, filename, ext = doc.user_id, doc.filename, doc.file_type
        path = UPLOAD_DIR / str(user_id) / doc.stored_name

        set_stage(db, doc, "Extracting text", "processing")

        if ext == "pdf":
            pages, used_ocr = extract_pdf(
                path, lambda: set_stage(db, doc, "OCR processing")
            )
            doc.used_ocr = used_ocr
        elif ext == "txt":
            pages = extract_txt(path)
        elif ext == "docx":
            pages = extract_docx(path)
        elif ext in ("csv", "xls", "xlsx"):
            pages = extract_table(path, ext, filename)
        else:
            raise ValueError(f"Unsupported file type: {ext}")

        doc.page_count = len(pages) if ext in ("pdf", "docx", "txt") else 0
        db.commit()

        # Save the extracted text next to the file (used later to "view extracted text")
        sidecar = path.with_suffix(path.suffix + ".txt")
        sidecar.write_text(
            "\n\n".join(f"=== Page {n} ===\n{t}" for n, t in pages), encoding="utf-8"
        )

        set_stage(db, doc, "Chunking text")
        chunks, metas = [], []
        for page_no, text in pages:
            for c in chunk_text(text):
                chunks.append(c)
                metas.append({"document_id": doc_id, "filename": filename, "page": page_no})

        if not chunks:
            raise ValueError(
                "No readable text was found. If this is a scanned file, "
                "make sure Tesseract OCR is installed."
            )

        set_stage(db, doc, "Generating embeddings")
        embeddings = vector_store.get_embedder().encode(chunks, batch_size=32).tolist()

        set_stage(db, doc, "Indexing in vector database")
        vector_store.add_chunks(user_id, doc_id, chunks, metas, embeddings)

        doc.status = "completed"
        doc.stage = "Ready for questions"
        doc.error_message = None
        db.commit()

    except Exception as e:
        db.rollback()
        try:
            doc = db.get(models.Document, doc_id)
            if doc:
                vector_store.delete_document_chunks(doc.user_id, doc_id)
                doc.status = "failed"
                doc.stage = "Failed"
                doc.error_message = str(e)[:500]
                db.commit()
        except Exception:
            db.rollback()
    finally:
        db.close()