# 📄 DocuChat: chat with your documents and tables

A full-stack AI app. Sign up, upload documents (including scanned PDFs), then ask questions in a chat. Answers about text come with page citations, and answers about CSV or Excel files come with exact numbers, tables and charts.

![Chat with citations](docs/screenshots/chat-documents.png)
![Chat with a table and a chart](docs/screenshots/chat-data.png)

## Features
- **Accounts:** sign up, sign in, change name and password, "remember me", expired-session handling
- **Private by design:** every document, chat and search is filtered by the logged-in user
- **Upload center:** drag and drop PDF, scanned PDF, DOCX, TXT, CSV, XLS and XLSX, with real processing stages
- **OCR:** scanned PDFs are read with Tesseract
- **RAG chat:** answers use only your documents, with numbered citations (file and page), chat history, regenerate and copy
- **Exact data answers:** for CSV and Excel, the AI writes a small JSON plan, and the server runs it with pandas, so numbers are calculated, not guessed
- **Dashboard, library, profile, settings**

![Dashboard](docs/screenshots/dashboard.png)
![Upload](docs/screenshots/upload.png)
![Library](docs/screenshots/library.png)

## How it works
```
Browser (React)  ──►  FastAPI  ──►  SQLite (users, documents, chats)
                          │
                          ├─►  ChromaDB (one private collection per user)
                          └─►  Gemini API
```
1. **Upload:** the file is saved, and a background job extracts text (OCR if scanned), splits it into chunks, embeds them (sentence-transformers) and stores them in the user's collection. The status is saved at every stage.
2. **Text questions:** the question is rewritten if it's a follow-up, the closest chunks are retrieved from the user's chosen documents, and Gemini answers using only them. Citations come from the database, never from the AI.
3. **Table questions:** Gemini returns a JSON plan (operation, column, filters). The server validates it against the real columns, runs it with pandas, and writes the sentence itself. The "how this was calculated" chip shows the steps.

## Security
- Passwords are hashed with bcrypt, and sign-in uses JWT tokens
- Changing the password revokes every existing token
- Rate limits on sign-in, sign-up and password changes
- AI-generated code is never executed. Only a fixed list of operations runs
- Uploads are validated by type and size, and stored under random file names

## Tech stack
Python, FastAPI, SQLAlchemy, SQLite, ChromaDB, sentence-transformers, Gemini API, pandas, PyMuPDF, Tesseract OCR, React, Vite, Recharts

## Run it locally
You need Python 3.10+, Node.js (LTS), and Tesseract OCR installed (github.com/UB-Mannheim/tesseract/wiki).

**Backend**
```
cd backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```
Copy `.env.example` to `.env` and fill in both values. Create a secret key with:
```
python -c "import secrets; print(secrets.token_hex(32))"
```
Get a free Gemini key at aistudio.google.com/apikey. Then start the server:
```
python -m uvicorn main:app --reload
```

**Frontend** (in a second terminal)
```
cd frontend
npm install
npm run dev
```
Open http://localhost:5173

## Limitations
- Built for local use. See the deployment checklist before putting it online
- SQLite, local file storage and in-memory rate limits don't scale to many users
- Background jobs stop if the server restarts (the document is then marked failed)
- Excel: first sheet only. One table per question, with no joins
- No email verification, password reset or account deletion yet
- The chat answers in one piece, with no word-by-word streaming
- The free Gemini tier is rate limited and busy at peak times
