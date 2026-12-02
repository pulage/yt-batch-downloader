# YouTube Batch Downloader

Простой GUI-загрузчик видео с YouTube на базе `yt-dlp` и `ffmpeg`.

## Возможности
- Пакетная загрузка по списку ссылок (в 3 параллельных потока)
- Выбор качества: лучшее MP4, 1080p, 720p или только звук (MP3)
- Поддержка прокси (`http://`, `socks5://`, `ip:port:user:pass`) с проверкой работоспособности
- Поддержка cookies из браузера (`zen`, `chrome`, `edge`, `firefox`, `opera`, `brave`, `vivaldi`)
- Сохранение настроек в `config.json` и логов в `log.txt`

## Требования
- Python 3.10+
- `yt-dlp` (`pip install -U "yt-dlp[default]"`)
- `ffmpeg` в `PATH`

## Запуск
Дважды кликни `run.bat` или выполни:
```bash
python main.py
```
