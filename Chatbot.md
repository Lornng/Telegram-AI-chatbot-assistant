# Personal AI Assistant — Project Plan

## Overview

A Telegram bot that lets a non-technical user send a message, documents, or both — and Claude figures out what to do from the natural language instruction. Supports PDF, Word, and Excel files. The reply can be text, a generated document, an updated spreadsheet, or a combination.

---

## Goals

- Zero friction for the end user — no accounts, no installs, just Telegram
- Works on mobile (phone-first)
- Handles PDF, Word (.docx), and Excel (.xlsx) uploads
- Accepts multiple files in one session before processing
- Natural language instructions — no buttons or menus required
- Reply with text, `.docx`, `.xlsx`, or a combination depending on what's needed
- Free or near-free hosting

---

## Architecture

```
[Friend's Phone]
      |
      | Sends (any combination):
      |   - Text message only
      |   - One or more files (PDF / .docx / .xlsx)
      |   - Files + text instruction together
      |
[Telegram Bot API]
      |
      | Webhook (HTTPS POST)
      |
[Python Backend — Render / Oracle Cloud]
      |
      |-- Accumulate files in session (user can send multiple before instructing)
      |-- On instruction received:
      |     ├── PDF / Word  → extract full text (pymupdf / python-docx)
      |     └── Excel       → extract as structured table (openpyxl / pandas)
      |-- Build unified prompt:
      |     instruction + all document contents + table data
      |-- Send to Claude API
      |
[Claude API — Anthropic]
      |   Reads all provided content
      |   Applies rules, judgment, and user instruction
      |   Returns: text answer, document content, or structured data (JSON)
      |
[Python Backend]
      |
      |-- Text answer   → reply as Telegram message
      |-- Document      → write .docx → send as file
      |-- Spreadsheet   → write updated .xlsx → send as file
      |-- Mix           → send both text + file
      |
[Telegram Bot API]
      |
[Friend's Phone]
```

### Example interactions

| What friend sends | What Claude returns |
|---|---|
| "Summarise this" + PDF | Text summary or .docx |
| "Rewrite this as a formal letter" + .docx | New .docx in formal style |
| "What are the key dates in this contract?" + PDF | Text reply |
| "Write me a leave application for next Monday" (no doc) | .docx leave letter |
| Client list (.xlsx) + rate card (.pdf) + "Allocate premiums for each client" | Updated .xlsx with premium column filled in |
| Client list (.xlsx) + policy doc (.docx) + "Apply 10% loading for clients over 60" | Updated .xlsx with adjusted premiums |
| "Translate this to English" + PDF | .docx translated document |

---

## Tech Stack

| Layer | Tool | Why |
|---|---|---|
| Interface | Telegram Bot | Phone-native, no login, free |
| Bot framework | `python-telegram-bot` v21 | Most maintained Python Telegram library |
| AI model | Claude Sonnet 4.5 (Anthropic) | Better reasoning for structured data tasks like premium allocation |
| PDF extraction | `pymupdf` (fitz) | Reliable text + table extraction from PDFs |
| Word handling | `python-docx` | Read `.docx` input, write `.docx` output |
| Excel handling | `openpyxl` + `pandas` | Read/write `.xlsx`, preserve formatting |
| Hosting | Render (free tier) or Oracle Cloud Always Free | Free |
| Language | Python 3.11+ | |

> **Note on model choice:** Claude Haiku is sufficient for summarising and rewriting. For premium allocation — where Claude must read a rate card, cross-reference client data, apply rules, and produce structured output — Claude Sonnet gives significantly more reliable results. Cost is still low (~$0.01–0.05 per allocation run).

---

## Project Folder Structure

```
personal-ai-assistant/
├── main.py                    # Entry point — starts the bot
├── bot/
│   ├── __init__.py
│   ├── handlers.py            # Telegram message & file handlers
│   └── session.py             # Per-user session: accumulates files before processing
├── processing/
│   ├── __init__.py
│   ├── extractor.py           # PDF + Word text extraction
│   ├── excel_handler.py       # Excel read (to text/JSON) + write (from Claude output)
│   ├── claude_client.py       # Claude API calls
│   └── document_writer.py     # Generates output .docx files
├── templates/
│   └── base_template.docx     # Base Word template for output docs
├── config.py                  # Env vars (tokens, API keys)
├── requirements.txt
├── Procfile                   # For deployment
└── .env                       # Local secrets (never commit this)
```

---

## User Flow (Step by Step)

```
1. Friend opens Telegram → finds the bot → sends /start
   Bot replies: "Hi! Send me files and tell me what you need.
   You can send multiple files before giving me an instruction."

── Single file + instruction ──────────────────────────────────────

2a. Friend uploads a PDF + types "Summarise the key points"
    → Bot extracts text → Claude summarises → Bot replies with text

2b. Friend uploads a .docx + types "Rewrite this as a formal report"
    → Claude rewrites → Bot sends back .docx file

── Multiple files + instruction (e.g. premium allocation) ─────────

2c. Friend sends File 1: clients.xlsx  (no instruction yet)
    Bot: "Got clients.xlsx. Send more files or tell me what to do."

    Friend sends File 2: rate_card.pdf  (no instruction yet)
    Bot: "Got rate_card.pdf. Send more files or tell me what to do."

    Friend types: "Allocate insurance premiums for each client based on the rate card"
    → Bot now has both files + instruction
    → Extracts Excel table as structured data
    → Extracts rate card rules from PDF
    → Sends everything to Claude with the instruction
    → Claude reads each client row, applies rate card logic, assigns premium
    → Bot writes results back into the Excel file (new "Premium" column)
    → Bot sends back updated clients.xlsx

── Text only ───────────────────────────────────────────────────────

2d. Friend: "Write me a resignation letter, last day is 30 June"
    → Claude generates the letter → Bot sends .docx

3. Friend types /clear to reset the session and start fresh
```

---

## Core Modules — Implementation Detail

### `bot/session.py`
Tracks uploaded files per user across multiple messages before an instruction is given.

```python
# Stored in context.user_data per user

def add_file(context, file_path: str, file_name: str):
    if "files" not in context.user_data:
        context.user_data["files"] = []
    context.user_data["files"].append({"path": file_path, "name": file_name})

def get_files(context) -> list:
    return context.user_data.get("files", [])

def clear_session(context):
    context.user_data.clear()
```

---

### `processing/extractor.py`
Handles text extraction from PDF and Word files.

```python
import fitz  # pymupdf
from docx import Document

def extract_text(file_path: str) -> str:
    if file_path.endswith(".pdf"):
        return _extract_pdf(file_path)
    elif file_path.endswith(".docx"):
        return _extract_docx(file_path)
    raise ValueError("Unsupported file type")

def _extract_pdf(path: str) -> str:
    doc = fitz.open(path)
    return "\n".join(page.get_text() for page in doc)

def _extract_docx(path: str) -> str:
    doc = Document(path)
    return "\n".join(p.text for p in doc.paragraphs if p.text.strip())
```

---

### `processing/excel_handler.py`
Reads Excel data as structured text for Claude, then writes Claude's output back into the spreadsheet.

```python
import pandas as pd
import openpyxl
import json

def excel_to_text(file_path: str) -> str:
    """Convert Excel to a readable text table for Claude."""
    df = pd.read_excel(file_path)
    return df.to_markdown(index=False)  # Neat table format Claude reads well

def excel_to_json(file_path: str) -> list[dict]:
    """Convert Excel rows to JSON for structured processing."""
    df = pd.read_excel(file_path)
    return df.to_dict(orient="records")

def write_column_to_excel(
    source_path: str,
    output_path: str,
    column_name: str,
    values: list
) -> str:
    """
    Opens an existing Excel file and appends a new column with Claude's output.
    Preserves all original formatting and data.
    """
    df = pd.read_excel(source_path)
    df[column_name] = values
    df.to_excel(output_path, index=False)
    return output_path
```

---

### `processing/claude_client.py`
Sends all documents + instruction to Claude and returns the response.

```python
import anthropic
import json

client = anthropic.Anthropic()

SYSTEM_PROMPT = """You are a personal AI assistant that works with documents and data.

You may receive:
- A text instruction only
- One or more documents (PDF, Word) with their extracted text
- An Excel spreadsheet represented as a table
- Any combination of the above

For document tasks (summarise, rewrite, translate):
  Return clean, well-structured text. No meta-commentary.

For structured data tasks (premium allocation, data processing):
  Return a JSON array where each object has a "row_index" and the computed value.
  Example: [{"row_index": 0, "Premium": 1200.00}, {"row_index": 1, "Premium": 950.00}]
  Apply the rules from any provided documents carefully and consistently.
  If a value cannot be determined, use null and briefly explain why in a "note" field.

Always respond in the same language the user writes in."""

async def process_with_claude(instruction: str, documents: list[dict]) -> str:
    """
    documents: list of {"name": filename, "content": extracted text or table}
    """
    parts = [f"Instruction: {instruction}\n"]
    for doc in documents:
        parts.append(f"--- {doc['name']} ---\n{doc['content']}\n")
    user_message = "\n".join(parts)

    message = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=8096,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_message}]
    )
    return message.content[0].text
```

---

### `bot/handlers.py`
Single entry point that handles all message types and orchestrates the pipeline.

```python
async def start(update, context):
    await update.message.reply_text(
        "Hi! Send me files and tell me what you need.\n"
        "You can send multiple files before giving an instruction.\n"
        "Use /clear to start a new task."
    )

async def handle_message(update, context):
    message = update.message
    instruction = message.caption or message.text or ""
    new_file_received = False

    # 1. Download and save any attached file
    if message.document:
        file = await message.document.get_file()
        file_path = f"/tmp/{message.document.file_name}"
        await file.download_to_drive(file_path)
        add_file(context, file_path, message.document.file_name)
        new_file_received = True

    files = get_files(context)

    # 2. File received but no instruction yet — wait for more
    if new_file_received and not instruction:
        names = [f["name"] for f in files]
        await message.reply_text(
            f"Got {', '.join(names)}. Send more files or tell me what to do."
        )
        return

    # 3. No files and no instruction — prompt the user
    if not files and not instruction:
        await message.reply_text("Send me a file or tell me what you need!")
        return

    # 4. Have instruction — process everything
    await message.reply_text("On it...")

    documents = []
    has_excel = False
    excel_path = None

    for f in files:
        if f["name"].endswith(".xlsx"):
            has_excel = True
            excel_path = f["path"]
            documents.append({"name": f["name"], "content": excel_to_text(f["path"])})
        else:
            documents.append({"name": f["name"], "content": extract_text(f["path"])})

    result = await process_with_claude(instruction, documents)

    # 5. Route output: Excel update, document, or text
    if has_excel and result.strip().startswith("["):
        # Claude returned structured JSON — write it back to Excel
        rows = json.loads(result)
        col_name = list(rows[0].keys())[-1]  # Last key = new column
        values = [r.get(col_name) for r in sorted(rows, key=lambda x: x["row_index"])]
        out_path = write_column_to_excel(excel_path, "/tmp/output.xlsx", col_name, values)
        await message.reply_document(document=open(out_path, "rb"), filename="output.xlsx")
    elif len(result) > 1500:
        out_path = write_docx(result, "/tmp/output.docx")
        await message.reply_document(document=open(out_path, "rb"), filename="output.docx")
    else:
        await message.reply_text(result)

    clear_session(context)

async def clear(update, context):
    clear_session(context)
    await update.message.reply_text("Session cleared. Ready for a new task.")
```

---

### `processing/document_writer.py`
Generates formatted `.docx` output from Claude's text response.

```python
from docx import Document
from docx.shared import Pt

def write_docx(text: str, output_path: str, title: str = "Document") -> str:
    doc = Document()
    heading = doc.add_heading(title, level=1)
    heading.runs[0].font.size = Pt(16)

    for block in text.split("\n\n"):
        block = block.strip()
        if not block:
            continue
        if block.startswith("# "):
            doc.add_heading(block[2:], level=2)
        elif block.startswith("- ") or block.startswith("• "):
            for line in block.splitlines():
                doc.add_paragraph(line.lstrip("-•").strip(), style="List Bullet")
        else:
            doc.add_paragraph(block)

    doc.save(output_path)
    return output_path
```

---

## Premium Allocation — How It Works

This is the most complex use case and is worth describing in full.

**Inputs the friend sends:**
- `clients.xlsx` — one row per client with columns like Name, Age, Coverage Amount, Health Status
- `rate_card.pdf` — the insurer's pricing rules (e.g. base rate by age band, loadings for health conditions)
- Instruction: "Allocate premiums for each client based on the rate card"

**What happens:**
1. `excel_handler.py` reads the client Excel as a markdown table
2. `extractor.py` reads the rate card PDF as plain text
3. Both are passed to Claude with the instruction
4. Claude reads each client row, looks up the applicable rate from the rate card, applies any loadings, and returns a JSON array with a premium value per row
5. `excel_handler.py` writes the premium values into a new "Premium" column in the spreadsheet
6. Bot sends back the updated `.xlsx`

**Example Claude output (JSON):**
```json
[
  {"row_index": 0, "Premium": 1200.00},
  {"row_index": 1, "Premium": 2150.00},
  {"row_index": 2, "Premium": null, "note": "Health status 'unknown' — cannot determine loading"}
]
```

**Important:** Claude applies judgment where rules are ambiguous. The friend can refine by sending a follow-up like "Apply 10% additional loading for clients in Category B" — Claude will adjust.

---

## Environment Variables

```
TELEGRAM_BOT_TOKEN=your_telegram_bot_token
ANTHROPIC_API_KEY=your_anthropic_api_key
WEBHOOK_URL=https://your-app.onrender.com
PORT=8080
```

---

## Deployment: Render (Recommended — Free)

1. Push code to a GitHub repository
2. Sign up at [render.com](https://render.com) — free tier available
3. Create a new **Web Service** → connect your GitHub repo
4. Set build command: `pip install -r requirements.txt`
5. Set start command: `python main.py`
6. Add environment variables in the Render dashboard (`TELEGRAM_BOT_TOKEN`, `ANTHROPIC_API_KEY`, `WEBHOOK_URL`, `PORT`)
7. Render provides a public HTTPS URL → register it as your Telegram webhook

```bash
curl "https://api.telegram.org/bot<TOKEN>/setWebhook?url=https://your-app.onrender.com/webhook"
```

> **Note:** Render's free tier spins down after 15 minutes of inactivity. The first message after an idle period may have a ~30 second cold-start delay. For always-on behaviour, upgrade to a paid plan or use Oracle Cloud.

---

## Deployment: Oracle Cloud Always Free (Alternative)

If you want a full Linux VM with no platform restrictions:

1. Sign up at [cloud.oracle.com](https://cloud.oracle.com) (credit card for verification only, not charged)
2. Create an Always Free VM (AMD shape, 1GB RAM)
3. SSH in, install Python 3.11, clone repo, install dependencies
4. Use `systemd` to keep the bot running after logout
5. Use Caddy or nginx + Let's Encrypt for HTTPS

---

## requirements.txt

```
python-telegram-bot==21.0
anthropic
pymupdf
python-docx
pandas
openpyxl
tabulate          # needed for pandas .to_markdown()
aiohttp
```

## Cost Estimate

| Item | Cost |
|---|---|
| Telegram Bot API | Free |
| Render hosting | Free (with cold starts) |
| Oracle Cloud VM | Free forever |
| Claude Sonnet API | ~$0.01–0.05 per premium allocation run |
| Claude Sonnet API | ~$0.001–0.005 per doc summarise/rewrite |
| **Typical monthly total** | **~$1–5/month** |

---

## Limitations & Considerations

- **File size:** Telegram limits bot uploads to 20MB. Sufficient for typical client lists and rate cards.
- **Scanned PDFs:** `pymupdf` cannot extract text from image-only scanned PDFs. OCR (via `pytesseract`) can be added later.
- **Excel complexity:** Very large spreadsheets (1000+ rows) may hit Claude's context window. Solution: process in batches of ~200 rows.
- **Premium accuracy:** Claude applies rules as written in the rate card. Ambiguous or missing rules will return a `null` with a note. Always have a human review the output before using commercially.
- **Data privacy:** Files are processed in memory, temp files deleted after each session. No persistent storage of user data.
- **Multi-user:** Each user's session is isolated via `context.user_data`.
- **Language:** Claude Sonnet handles multilingual input — documents in any language are processed correctly.

---

## Future Enhancements

- OCR for scanned PDFs (`pytesseract`)
- Batch processing for large Excel files (1000+ rows)
- `/history` to recall the last output without reprocessing
- Support for CSV files
- Persistent storage (save processed files to Google Drive or S3)
- Web UI fallback if Telegram is unavailable

---

## Summary: What You Need to Get Started

1. **Telegram bot token** — create via [@BotFather](https://t.me/botfather) on Telegram (free, instant)
2. **Anthropic API key** — [console.anthropic.com](https://console.anthropic.com) (requires $5 credit top-up, lasts weeks at moderate use)
3. **GitHub account** — to host the code
4. **Render account** — to deploy for free ([render.com](https://render.com))
