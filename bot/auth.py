import os
import logging
from functools import wraps
from datetime import datetime, timezone
from telegram import Update
from telegram.ext import ContextTypes

os.makedirs("logs", exist_ok=True)

audit_logger = logging.getLogger("security_audit")
audit_logger.setLevel(logging.WARNING)
file_handler = logging.FileHandler("logs/security_audit.log")
file_handler.setFormatter(logging.Formatter("%(message)s"))
audit_logger.addHandler(file_handler)


def get_whitelisted_admins() -> set[int]:
    raw_ids = os.getenv("WHITELISTED_ADMINS", "")
    admins = set()
    for item in raw_ids.split(","):
        item = item.strip()
        if item.isdigit():
            admins.add(int(item))
    return admins


def log_unauthorized(user_id: int, username: str, action: str):
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    entry = f"[{timestamp}] UNAUTHORIZED | UserID: {user_id} | Username: @{username} | Action: {action}"
    audit_logger.warning(entry)


def admin_only(func):
    @wraps(func)
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE, *args, **kwargs):
        user = update.effective_user
        if not user:
            return

        allowed_admins = get_whitelisted_admins()
        if user.id not in allowed_admins:
            username = user.username or "N/A"
            if update.message and update.message.text:
                attempted = update.message.text
            elif update.callback_query:
                attempted = f"button:{update.callback_query.data}"
            else:
                attempted = "unknown"

            log_unauthorized(user.id, username, attempted)

            if update.callback_query:
                await update.callback_query.answer("403 Forbidden: Access Denied", show_alert=True)
            elif update.message:
                await update.message.reply_text("403 Forbidden: Access Denied")
            return

        return await func(update, context, *args, **kwargs)

    return wrapper
