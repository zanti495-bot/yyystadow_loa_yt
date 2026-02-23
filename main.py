from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters,
    CallbackQueryHandler,
)

from config import TOKEN
from database import init_db, load_scheduled_jobs
from handlers import start, help_cmd, message_handler, callback_handler
from admin import admin_panel


def main():
    app = Application.builder()\
        .token(TOKEN)\
        .read_timeout(30.0)\
        .write_timeout(120.0)\
        .connect_timeout(10.0)\
        .pool_timeout(10.0)\
        .build()

    # Один общий обработчик сообщений (группа -10 — высокий приоритет)
    app.add_handler(
        MessageHandler(filters.ALL & filters.ChatType.PRIVATE, message_handler),
        group=-10
    )

    # Команды
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("admin", admin_panel))

    # Кнопки
    app.add_handler(CallbackQueryHandler(callback_handler))

    async def startup(context):
        await init_db()
        await load_scheduled_jobs(app.job_queue)

    app.job_queue.run_once(startup, when=0)

    print("Бот запущен...")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()