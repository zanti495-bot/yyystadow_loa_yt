# downloader.py
import os
import tempfile
import asyncio
import yt_dlp
from config import YDL_OPTS, logger
from database import add_user, log_download

# Максимум 5 одновременных скачиваний, остальные ждут
DOWNLOAD_SEMAPHORE = asyncio.Semaphore(5)


async def download_and_send_short(update, context):
    url = update.message.text.strip()

    # Быстрая проверка по ссылке
    if "/shorts/" not in url.lower() and "shorts" not in url.lower():
        await update.message.reply_text(
            "Похоже, это не ссылка на YouTube Shorts.\n"
            "Пришли ссылку вида:\nhttps://youtube.com/shorts/..."
        )
        return

    await add_user(update.effective_user.id)

    status = await update.message.reply_text("Добавлено в очередь... ⏳")

    async with DOWNLOAD_SEMAPHORE:
        try:
            await status.edit_text("Проверяю видео... ⏳")

            with yt_dlp.YoutubeDL(YDL_OPTS) as ydl:
                info = ydl.extract_info(url, download=False)
                duration = info.get('duration', 0)

            # Проверка длительности — максимум 4 минуты
            if duration > 240:
                minutes = duration // 60
                seconds = duration % 60
                await status.edit_text(
                    f"Видео слишком длинное ({minutes} мин {seconds:02d} сек).\n"
                    "Бот скачивает только видео до 4 минут."
                )
                return

            await status.edit_text("Скачиваю... ⏳ (это может занять 5–40 сек)")

            with tempfile.TemporaryDirectory() as tmp:
                opts = YDL_OPTS.copy()
                opts["outtmpl"] = os.path.join(tmp, "%(id)s.%(ext)s")

                with yt_dlp.YoutubeDL(opts) as ydl2:
                    ydl2.download([url])

                video_path = None
                video_id = info.get("id", "video")
                for f in os.listdir(tmp):
                    if video_id in f and f.lower().endswith((".mp4", ".mkv", ".webm")):
                        video_path = os.path.join(tmp, f)
                        break

                if not video_path or not os.path.exists(video_path):
                    await status.edit_text("Не удалось найти скачанный файл 😢")
                    return

                size_mb = os.path.getsize(video_path) / (1024 * 1024)

                if size_mb > 50:
                    await status.edit_text(
                        f"Видео слишком большое ({size_mb:.1f} МБ).\n"
                        "Telegram-боты не могут отправлять файлы больше 50 МБ.\n"
                        f"Оригинал: {url}"
                    )
                    return

                await status.edit_text(f"Отправляю видео ({size_mb:.1f} МБ)... 📤")
                with open(video_path, "rb") as f:
                    await update.message.reply_video(
                        video=f,
                        caption=f"Скачано: {url.split('?')[0]}",
                        supports_streaming=True,
                        width=info.get("width"),
                        height=info.get("height"),
                        duration=duration,
                    )

                await status.delete()
                await log_download(update.effective_user.id, url)

        except yt_dlp.utils.DownloadError as de:
            # Обработка типичных ошибок YouTube: удалено, приватное, аккаунт забанен
            error_msg = str(de)
            if "Video unavailable" in error_msg or "account associated" in error_msg:
                await status.edit_text(
                    "Это видео недоступно.\n"
                    "Возможные причины:\n"
                    "• Удалено\n"
                    "• Сделано приватным\n"
                    "• Канал заблокирован YouTube\n\n"
                    "Попробуйте другую ссылку."
                )
            elif "HTTP Error 403" in error_msg or "429" in error_msg:
                await status.edit_text("YouTube временно блокирует запросы. Подождите 1–2 минуты и попробуйте снова.")
            else:
                logger.exception("Неизвестная ошибка yt-dlp")
                await status.edit_text("Не удалось скачать видео. Попробуйте позже.")

        except Exception as e:
            logger.exception("Неожиданная ошибка при скачивании")
            try:
                await status.edit_text("Произошла ошибка. Попробуйте другую ссылку или позже.")
            except:
                pass  # статус мог быть уже удалён