youtube_shorts_bot/
├── main.py                 # точка входа, сборка приложения, запуск
├── config.py               # токен, константы, настройки yt-dlp
├── database.py             # всё, что связано с БД (init, add_user, log_download, get_..., scheduled jobs)
├── handlers.py             # обработчики сообщений, команд, callback_query
├── admin.py                # админ-панель, кнопки, рассылки, запланированные сообщения
├── downloader.py           # логика скачивания Shorts (yt-dlp + отправка видео)
├── utils.py                # вспомогательные функции (если появятся)
└── requirements.txt        # зависимости