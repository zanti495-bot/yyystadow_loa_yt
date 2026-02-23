import aiosqlite
import asyncio
from datetime import datetime, timedelta
from config import DB_FILE, logger

async def init_db():
    async with aiosqlite.connect(DB_FILE) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                joined_at TEXT NOT NULL
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS downloads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                downloaded_at TEXT NOT NULL,
                video_url TEXT
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS scheduled_broadcasts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                message_text TEXT,
                from_chat_id INTEGER NOT NULL,
                message_id INTEGER NOT NULL,
                interval_days INTEGER NOT NULL,
                time_of_day TEXT NOT NULL,
                last_sent TEXT
            )
        """)
        await db.commit()


async def add_user(user_id: int):
    async with aiosqlite.connect(DB_FILE) as db:
        await db.execute(
            "INSERT OR IGNORE INTO users (user_id, joined_at) VALUES (?, ?)",
            (user_id, datetime.now().isoformat())
        )
        await db.commit()


async def log_download(user_id: int, video_url: str):
    async with aiosqlite.connect(DB_FILE) as db:
        await db.execute(
            "INSERT INTO downloads (user_id, downloaded_at, video_url) VALUES (?, ?, ?)",
            (user_id, datetime.now().isoformat(), video_url)
        )
        await db.commit()


async def get_user_count(period: str = "all") -> int:
    async with aiosqlite.connect(DB_FILE) as db:
        query = "SELECT COUNT(*) FROM users"
        params = ()
        if period != "all":
            days = {"day": 1, "week": 7, "month": 30}.get(period, 0)
            if days:
                start = (datetime.now() - timedelta(days=days)).isoformat()
                query += " WHERE joined_at >= ?"
                params = (start,)
        cursor = await db.execute(query, params)
        return (await cursor.fetchone())[0]


async def get_download_count(period: str = "all") -> int:
    async with aiosqlite.connect(DB_FILE) as db:
        query = "SELECT COUNT(*) FROM downloads"
        params = ()
        if period != "all":
            days = {"day": 1, "week": 7, "month": 30}.get(period, 0)
            if days:
                start = (datetime.now() - timedelta(days=days)).isoformat()
                query += " WHERE downloaded_at >= ?"
                params = (start,)
        cursor = await db.execute(query, params)
        return (await cursor.fetchone())[0]


async def get_all_user_ids() -> list[int]:
    async with aiosqlite.connect(DB_FILE) as db:
        cursor = await db.execute("SELECT user_id FROM users")
        rows = await cursor.fetchall()
        return [row[0] for row in rows]


async def load_scheduled_jobs(job_queue):
    async with aiosqlite.connect(DB_FILE) as db:
        cursor = await db.execute(
            "SELECT id, from_chat_id, message_id, interval_days, time_of_day "
            "FROM scheduled_broadcasts"
        )
        rows = await cursor.fetchall()

    for row in rows:
        sid, chat_id, msg_id, days, tod = row

        hour, minute = map(int, tod.split(':'))
        now = datetime.now()
        next_run = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if next_run <= now:
            next_run += timedelta(days=1)

        async def callback(ctx):
            users = await get_all_user_ids()
            for uid in users:
                try:
                    await ctx.bot.copy_message(
                        chat_id=uid,
                        from_chat_id=chat_id,
                        message_id=msg_id
                    )
                    await asyncio.sleep(0.05)
                except Exception as e:
                    logger.warning(f"Не удалось отправить запланированное сообщение пользователю {uid}: {e}")

            async with aiosqlite.connect(DB_FILE) as db_upd:
                await db_upd.execute(
                    "UPDATE scheduled_broadcasts SET last_sent = ? WHERE id = ?",
                    (datetime.now().isoformat(), sid)
                )
                await db_upd.commit()

        job_queue.run_repeating(
            callback,
            interval=timedelta(days=days),
            first=(next_run - now).total_seconds(),
            name=f"scheduled_{sid}"
        )