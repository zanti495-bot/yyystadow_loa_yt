from telegram import Update
from telegram.ext import ContextTypes
from config import ADMIN_ID
from database import add_user
from downloader import download_and_send_short
from admin import admin_panel, handle_admin_message


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await add_user(update.effective_user.id)
    await update.message.reply_text(
        "Привет! 👋\n"
        "Я скачиваю YouTube Shorts быстро и без рекламы 🎥\n"
        "Просто пришли ссылку — я отправлю видео.\n"
        "Жду ссылку! 🚀"
    )


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Просто пришли ссылку на Shorts.")


async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    message = update.message

    # Пропускаем команды (их обрабатывают CommandHandler)
    if message.text and message.text.startswith('/'):
        return

    # Админ-режим — обрабатываем и ВЫХОДИМ
    if user_id == ADMIN_ID:
        handled = await handle_admin_message(update, context)
        if handled:
            return  # ← предотвращает дублирование

    # Обычное сообщение → скачивание
    await download_and_send_short(update, context)


async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    from admin import handle_admin_actions
    await handle_admin_actions(update, context)