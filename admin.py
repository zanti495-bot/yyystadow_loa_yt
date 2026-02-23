import aiosqlite
import asyncio
from datetime import datetime

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes

from config import ADMIN_ID, logger, DB_FILE
from database import get_user_count, get_download_count, get_all_user_ids


async def admin_panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return

    keyboard = [
        [InlineKeyboardButton("Рассылка всем", callback_data="broadcast")],
        [InlineKeyboardButton("Запланированная рассылка", callback_data="schedule")],
        [InlineKeyboardButton("Список запланированных", callback_data="list_scheduled")],
        [InlineKeyboardButton("Статистика", callback_data="stats")],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text("Админ-панель", reply_markup=reply_markup)


async def handle_admin_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return False

    mode = context.user_data.get("mode")

    if mode == "broadcast":
        context.user_data.pop("mode", None)
        await do_broadcast(update, context)
        return True

    if mode == "schedule_prepare":
        text = update.message.text or update.message.caption or "[медиа]"
        context.user_data["schedule_text"] = text
        context.user_data["schedule_chat_id"] = update.effective_chat.id
        context.user_data["schedule_message_id"] = update.message.message_id
        await update.message.reply_text(
            "Теперь укажи расписание в формате:\n"
            "интервал_дней время_HH:MM\n\n"
            "Примеры:\n"
            "1 09:00     → каждый день в 09:00\n"
            "7 20:30     → раз в неделю в 20:30"
        )
        context.user_data["mode"] = "schedule_time"
        return True

    if mode == "schedule_time":
        try:
            parts = update.message.text.strip().split(maxsplit=1)
            if len(parts) != 2:
                raise ValueError("Неверный формат")

            interval_days = int(parts[0])
            time_of_day = parts[1]

            datetime.strptime(time_of_day, "%H:%M")

            text = context.user_data.pop("schedule_text", "")
            chat_id = context.user_data.pop("schedule_chat_id", 0)
            message_id = context.user_data.pop("schedule_message_id", 0)

            if not text or not chat_id or not message_id:
                raise ValueError("Данные сообщения потеряны")

            async with aiosqlite.connect(DB_FILE) as db:
                await db.execute(
                    "INSERT INTO scheduled_broadcasts "
                    "(message_text, from_chat_id, message_id, interval_days, time_of_day, last_sent) "
                    "VALUES (?, ?, ?, ?, ?, NULL)",
                    (text, chat_id, message_id, interval_days, time_of_day)
                )
                await db.commit()

            await update.message.reply_text(
                f"Запланировано: каждые {interval_days} дней в {time_of_day}\n"
                f"Содержимое: {text[:100]}{'...' if len(text) > 100 else ''}"
            )

        except Exception as e:
            await update.message.reply_text(f"Ошибка: {str(e)}\nПопробуйте снова.")

        finally:
            context.user_data.pop("mode", None)

        return True

    return False


async def do_broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    users = await get_all_user_ids()
    sent = failed = 0
    msg = update.message

    for uid in users:
        try:
            await msg.copy(chat_id=uid)
            sent += 1
            await asyncio.sleep(0.08)
        except Exception:
            failed += 1

    await update.message.reply_text(f"Рассылка завершена\nОтправлено: {sent}\nНе удалось: {failed}")


async def handle_admin_actions(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.from_user.id != ADMIN_ID:
        return

    data = query.data

    if data == "broadcast":
        await query.message.edit_text("Отправь сообщение для мгновенной рассылки всем пользователям")
        context.user_data["mode"] = "broadcast"

    elif data == "schedule":
        await query.message.edit_text("Отправь сообщение для запланированной рассылки (текст, фото, видео и т.д.)")
        context.user_data["mode"] = "schedule_prepare"

    elif data == "list_scheduled":
        async with aiosqlite.connect(DB_FILE) as db:
            cursor = await db.execute(
                "SELECT id, message_text, interval_days, time_of_day, last_sent "
                "FROM scheduled_broadcasts ORDER BY id DESC"
            )
            rows = await cursor.fetchall()

        if not rows:
            await query.message.edit_text("Нет запланированных рассылок.")
            return

        text = "Запланированные рассылки:\n\n"
        buttons = []
        for row in rows:
            sid, msg, days, tod, last = row
            preview = (msg or "[медиа]")[:60] + ("..." if len(msg or "") > 60 else "")
            text += f"ID {sid} | Каждые {days} дн. в {tod} | Послед: {last or '—'}\n{preview}\n\n"
            buttons.append([InlineKeyboardButton(f"Удалить #{sid}", callback_data=f"del_{sid}")])

        await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup(buttons))

    elif data.startswith("del_"):
        try:
            sid = int(data.split("_")[1])
            async with aiosqlite.connect(DB_FILE) as db:
                await db.execute("DELETE FROM scheduled_broadcasts WHERE id = ?", (sid,))
                await db.commit()
            await query.message.edit_text(f"Рассылка #{sid} удалена.")
        except Exception as e:
            await query.message.edit_text(f"Ошибка удаления: {e}")

    elif data == "stats":
        text = (
            f"📊 Статистика\n\n"
            f"Пользователи:\n"
            f"  Всего: {await get_user_count('all')}\n"
            f"  День:  {await get_user_count('day')}\n"
            f"  Неделя: {await get_user_count('week')}\n"
            f"  Месяц: {await get_user_count('month')}\n\n"
            f"Скачивания:\n"
            f"  Всего: {await get_download_count('all')}\n"
            f"  День:  {await get_download_count('day')}\n"
            f"  Неделя: {await get_download_count('week')}\n"
            f"  Месяц: {await get_download_count('month')}"
        )
        await query.message.edit_text(text)