# Telegram AI Chatbot Assistant

A Telegram bot that uses Claude AI to process documents and answer questions. Send PDFs, Word files, spreadsheets, or CSVs along with a natural language instruction — the bot extracts the content, runs it through Claude, and returns a text reply, formatted document, or updated spreadsheet.

## Features

- **Document support** — PDF, Word (.docx), Excel (.xls/.xlsx/.xlsm), and CSV
- **Smart output routing** — short answers as text, long answers as a downloadable `.docx`, tabular results written back to a spreadsheet
- **Multi-file sessions** — upload several files before sending your instruction; the bot accumulates them all
- **Zero friction** — no login, no installation for end users; just Telegram

## Project Structure

```
├── main.py                  # Entry point — initialises bot and registers handlers
├── config.py                # Loads environment variables
├── requirements.txt
├── bot/
│   ├── handlers.py          # Message, file, and command handlers
│   └── session.py           # Per-user file accumulation
└── processing/
    ├── extractor.py         # PDF and Word text extraction
    ├── excel_handler.py     # Excel/CSV read and write
    ├── claude_client.py     # Async Claude API calls
    └── document_writer.py   # Generates formatted .docx output
```

## Setup

### Prerequisites

- Python 3.11+
- A Telegram bot token from [@BotFather](https://t.me/BotFather)
- An Anthropic API key from [console.anthropic.com](https://console.anthropic.com)

### Local development

```bash
# Clone and enter the repo
git clone https://github.com/Lornng/Telegram-AI-chatbot-assistant.git
cd Telegram-AI-chatbot-assistant

# Create and activate a virtual environment
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure environment variables
cp .env.example .env            # then edit .env with your keys
```

**.env file:**
```
TELEGRAM_BOT_TOKEN=your_telegram_bot_token
ANTHROPIC_API_KEY=your_anthropic_api_key
# Leave WEBHOOK_URL unset for local polling mode
```

```bash
python main.py
```

## Deployment (Render)

1. Push the repo to GitHub.
2. Create a new **Web Service** on [Render](https://render.com) and connect the repo.
3. Set the build command: `pip install -r requirements.txt`
4. Set the start command: `python main.py`
5. Add the following environment variables in the Render dashboard:

| Variable | Description |
|---|---|
| `TELEGRAM_BOT_TOKEN` | Token from BotFather |
| `ANTHROPIC_API_KEY` | Key from Anthropic console |
| `WEBHOOK_URL` | Your Render service URL, e.g. `https://your-app.onrender.com` |
| `PORT` | `8080` (Render sets this automatically) |

Render free tier has ~30 s cold-start delays after 15 min of inactivity. Upgrade to a paid plan for always-on behaviour.

## Bot Commands

| Command | Description |
|---|---|
| `/start` | Welcome message |
| `/help` | List commands and supported file types |
| `/clear` | Reset session and discard uploaded files |

## How It Works

1. User sends one or more files to the bot.
2. Bot stores them in the session.
3. User sends a natural language instruction (e.g. *"Summarise each client row and calculate their premium"*).
4. Bot extracts text from documents and converts spreadsheets to markdown tables.
5. Everything is sent to Claude Sonnet 4.6 with a system prompt that instructs it to return either prose or a JSON array for tabular results.
6. Response is routed:
   - **JSON array with `row_index`** → values written back to the original spreadsheet, file returned to user
   - **Long text** → formatted and returned as a `.docx`
   - **Short text** → sent as a plain Telegram message
7. Temp files are deleted and session is cleared.

## Dependencies

| Package | Purpose |
|---|---|
| `python-telegram-bot[webhooks]==21.0` | Telegram Bot API client |
| `anthropic` | Claude API client |
| `pymupdf` | PDF text extraction |
| `python-docx` | Read/write `.docx` files |
| `pandas` | Spreadsheet data handling |
| `openpyxl` | Excel file I/O |
| `xlrd` | Legacy `.xls` support |
| `tabulate` | Markdown table generation |
| `aiohttp` | Async HTTP |
| `python-dotenv` | Load `.env` variables |

## Limitations

- File size limit: 20 MB (Telegram API limit)
- Scanned/image-only PDFs are not supported (no OCR)
- Very large spreadsheets (1000+ rows) may exceed the Claude context window
- Legacy `.doc` files (pre-2007) must be converted to `.docx` before uploading

## License

MIT
