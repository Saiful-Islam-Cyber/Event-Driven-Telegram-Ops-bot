import os
import sys
import asyncio
import platform
import logging
import psutil
from dotenv import load_dotenv
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.error import TimedOut, NetworkError, BadRequest
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

from bot.auth import admin_only, get_whitelisted_admins
from bot.pipeline import pipeline_lock, get_pipeline_status, execute_pipeline

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logging.getLogger("httpx").setLevel(logging.WARNING)
logger = logging.getLogger(__name__)


def build_main_menu() -> InlineKeyboardMarkup:
    keyboard = [
        [
            InlineKeyboardButton("System Info", callback_data="cmd_sysinfo"),
            InlineKeyboardButton("Run Pipeline", callback_data="cmd_run_pipeline"),
        ]
    ]
    return InlineKeyboardMarkup(keyboard)


def format_sysinfo() -> str:
    os_name = f"{platform.system()} {platform.release()}"
    arch = platform.machine()
    py_ver = platform.python_version()
    mem = psutil.virtual_memory()
    disk = psutil.disk_usage("/")
    state = get_pipeline_status()

    return (
        "Host System Telemetry\n"
        "-------------------------\n"
        f"OS: {os_name}\n"
        f"Architecture: {arch}\n"
        f"Python: {py_ver}\n"
        f"Memory Usage: {mem.percent}% ({round(mem.used / (1024**3), 2)} / {round(mem.total / (1024**3), 2)} GB)\n"
        f"Disk Usage: {disk.percent}% ({round(disk.used / (1024**3), 2)} / {round(disk.total / (1024**3), 2)} GB)\n"
        f"Pipeline State: {state}"
    )


@admin_only
async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    text = f"Welcome, {user.first_name}. Select an operation below:"
    await update.message.reply_text(text, reply_markup=build_main_menu())


@admin_only
async def sysinfo_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    report = format_sysinfo()
    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.message.reply_text(report)
    else:
        await update.message.reply_text(report)


async def _background_pipeline_job(chat_id: int, status_msg_id: int, context: ContextTypes.DEFAULT_TYPE):
    async def update_progress(stage_text: str):
        try:
            await context.bot.edit_message_text(
                chat_id=chat_id,
                message_id=status_msg_id,
                text=stage_text,
            )
        except BadRequest:
            pass
        except (TimedOut, NetworkError) as e:
            logger.warning(f"Telegram network issue during progress edit: {e}")

    async with pipeline_lock:
        try:
            result = await execute_pipeline(status_callback=update_progress)

            await update_progress("Pipeline Status: Complete. Sending report...")

            caption = (
                "Pipeline Execution Receipt\n"
                "-----------------------------\n"
                f"Total Records: {result['total_records']}\n"
                f"Execution Duration: {result['duration']}s\n"
                f"Quarantined Files: {result['quarantined']}\n"
                f"SHA-256: {result['sha256']}"
            )

            with open(result["csv_path"], "rb") as doc_file:
                await context.bot.send_document(
                    chat_id=chat_id,
                    document=doc_file,
                    filename=os.path.basename(result["csv_path"]),
                    caption=caption,
                    read_timeout=30.0,
                    write_timeout=30.0,
                    connect_timeout=30.0,
                )
        except Exception as e:
            logger.error(f"Pipeline execution error: {e}")
            await context.bot.send_message(
                chat_id=chat_id,
                text=f"Pipeline failed with error: {e}",
            )


@admin_only
async def run_pipeline_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if pipeline_lock.locked():
        msg = "409 Conflict: Pipeline already running"
        if update.callback_query:
            await update.callback_query.answer(msg, show_alert=True)
        else:
            await update.message.reply_text(msg)
        return

    chat_id = update.effective_chat.id
    if update.callback_query:
        await update.callback_query.answer()
        sent_msg = await update.callback_query.message.reply_text(
            "Pipeline triggered in background..."
        )
    else:
        sent_msg = await update.message.reply_text(
            "Pipeline triggered in background..."
        )

    asyncio.create_task(_background_pipeline_job(chat_id, sent_msg.message_id, context))


@admin_only
async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    if query.data == "cmd_sysinfo":
        await sysinfo_command(update, context)
    elif query.data == "cmd_run_pipeline":
        await run_pipeline_command(update, context)
    else:
        await query.answer("Unknown action")


@admin_only
async def unknown_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Invalid command. Use /start, /sysinfo, or /run_pipeline."
    )


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    logger.error(f"Exception while handling an update: {context.error}")


def main():
    load_dotenv()

    token = os.getenv("BOT_TOKEN")
    admins = get_whitelisted_admins()

    if not token:
        print("Error: BOT_TOKEN is missing in .env file.")
        sys.exit(1)

    if not admins:
        print("Error: WHITELISTED_ADMINS is missing or invalid in .env file.")
        sys.exit(1)

    app = (
        ApplicationBuilder()
        .token(token)
        .connect_timeout(30.0)
        .read_timeout(30.0)
        .write_timeout(30.0)
        .pool_timeout(30.0)
        .get_updates_connect_timeout(30.0)
        .get_updates_read_timeout(30.0)
        .build()
    )

    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("sysinfo", sysinfo_command))
    app.add_handler(CommandHandler("run_pipeline", run_pipeline_command))
    app.add_handler(CallbackQueryHandler(button_handler))
    app.add_handler(MessageHandler(filters.COMMAND, unknown_command))
    app.add_error_handler(error_handler)

    print("Bot is running...")
    app.run_polling(bootstrap_retries=5, drop_pending_updates=True)


if __name__ == "__main__":
    main()
