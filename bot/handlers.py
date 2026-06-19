import json
import logging
import os
import tempfile

from bot.session import add_file, clear_session, get_files
from processing.claude_client import process_with_claude
from processing.document_writer import write_docx
from processing.excel_handler import csv_to_text, excel_to_text, write_column_to_csv, write_column_to_excel
from processing.extractor import extract_text

logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = (".pdf", ".doc", ".docx", ".xls", ".xlsx", ".xlsm", ".csv")
EXCEL_EXTENSIONS = (".xls", ".xlsx", ".xlsm")
CSV_EXTENSIONS = (".csv",)

HELP_TEXT = (
    "Available commands:\n"
    "  /start — Welcome message\n"
    "  /help  — Show this help\n"
    "  /clear — Clear session and uploaded files\n"
    "\n"
    "Supported file types:\n"
    "  PDF    — .pdf\n"
    "  Word   — .doc, .docx\n"
    "  Excel  — .xls, .xlsx, .xlsm\n"
    "  CSV    — .csv\n"
    "\n"
    "How to use:\n"
    "1. Send one or more files (or a file with a caption).\n"
    "2. Give me an instruction — I'll process everything and reply.\n"
    "\n"
    "Output:\n"
    "  Excel data tasks → updated .xlsx file\n"
    "  CSV data tasks   → updated .csv file\n"
    "  Long text → formatted .docx file\n"
    "  Short text → message"
)


async def start(update, context):
    await update.message.reply_text(
        "Hi! Send me files and tell me what you need.\n"
        "You can send multiple files before giving me an instruction.\n\n"
        "Supported: PDF, Word (.doc/.docx), Excel (.xls/.xlsx), CSV (.csv)\n"
        "Use /help for all commands or /clear to start over."
    )


async def help_command(update, context):
    await update.message.reply_text(HELP_TEXT)


async def handle_message(update, context):
    message = update.message
    if not message:
        return

    instruction = message.caption or message.text or ""
    new_file_received = False

    # 1. Download and save any attached file
    if message.document:
        user_id = update.effective_user.id
        safe_name = message.document.file_name.replace("/", "_").replace("\\", "_")
        ext = os.path.splitext(safe_name)[1].lower()
        if ext not in SUPPORTED_EXTENSIONS:
            await message.reply_text(
                f"Sorry, {ext or 'that'} files are not supported.\n"
                "Supported formats: PDF (.pdf), Word (.doc, .docx), Excel (.xls, .xlsx, .xlsm), CSV (.csv)"
            )
            return
        file_path = os.path.join(tempfile.gettempdir(), f"{user_id}_{safe_name}")
        tg_file = await message.document.get_file()
        await tg_file.download_to_drive(file_path)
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

    # 3. Nothing useful — prompt the user
    if not files and not instruction:
        await message.reply_text("Send me a file or tell me what you need!")
        return

    # 4. Have instruction — process everything
    await message.reply_text("On it...")

    output_paths = []
    try:
        documents = []
        has_excel = False
        excel_path = None
        has_csv = False
        csv_path = None

        for f in files:
            if f["name"].lower().endswith(EXCEL_EXTENSIONS):
                has_excel = True
                excel_path = f["path"]
                documents.append({"name": f["name"], "content": excel_to_text(f["path"])})
            elif f["name"].lower().endswith(CSV_EXTENSIONS):
                has_csv = True
                csv_path = f["path"]
                documents.append({"name": f["name"], "content": csv_to_text(f["path"])})
            else:
                documents.append({"name": f["name"], "content": extract_text(f["path"])})

        result = await process_with_claude(instruction, documents)

        # 5. Route output: Excel update, CSV update, .docx, or plain text
        if has_excel:
            json_data = _try_parse_json(result)
            if json_data:
                col_name = [k for k in json_data[0].keys() if k != "row_index" and k != "note"][0]
                values = [r.get(col_name) for r in sorted(json_data, key=lambda x: x["row_index"])]
                out_path = os.path.join(tempfile.gettempdir(), f"{update.effective_user.id}_output.xlsx")
                write_column_to_excel(excel_path, out_path, col_name, values)
                output_paths.append(out_path)
                with open(out_path, "rb") as f:
                    await message.reply_document(document=f, filename="output.xlsx")
                clear_session(context)
                return

        if has_csv:
            json_data = _try_parse_json(result)
            if json_data:
                col_name = [k for k in json_data[0].keys() if k != "row_index" and k != "note"][0]
                values = [r.get(col_name) for r in sorted(json_data, key=lambda x: x["row_index"])]
                out_path = os.path.join(tempfile.gettempdir(), f"{update.effective_user.id}_output.csv")
                write_column_to_csv(csv_path, out_path, col_name, values)
                output_paths.append(out_path)
                with open(out_path, "rb") as f:
                    await message.reply_document(document=f, filename="output.csv")
                clear_session(context)
                return

        if len(result) > 1500:
            out_path = os.path.join(tempfile.gettempdir(), f"{update.effective_user.id}_output.docx")
            title = instruction[:60] if instruction else "Document"
            write_docx(result, out_path, title=title)
            output_paths.append(out_path)
            with open(out_path, "rb") as f:
                await message.reply_document(document=f, filename="output.docx")
        else:
            await message.reply_text(result)

    except Exception as e:
        logger.error("Error processing message: %s", e, exc_info=True)
        await message.reply_text(
            "Something went wrong while processing your request. Please try again."
        )
    finally:
        _cleanup(files, output_paths)
        clear_session(context)


async def clear(update, context):
    files = get_files(context)
    _cleanup(files, [])
    clear_session(context)
    await update.message.reply_text("Session cleared. Ready for a new task.")


def _try_parse_json(text: str):
    """Return a parsed JSON list if the response looks like structured data, else None."""
    stripped = text.strip()
    # Claude may wrap JSON in a code fence despite the prompt; strip it
    if stripped.startswith("```"):
        lines = stripped.splitlines()
        stripped = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:]).strip()
    if not stripped.startswith("["):
        return None
    try:
        data = json.loads(stripped)
        if isinstance(data, list) and data and "row_index" in data[0]:
            return data
    except json.JSONDecodeError:
        pass
    return None


def _cleanup(files: list, output_paths: list):
    for f in files:
        try:
            os.unlink(f["path"])
        except OSError:
            pass
    for path in output_paths:
        try:
            os.unlink(path)
        except OSError:
            pass
