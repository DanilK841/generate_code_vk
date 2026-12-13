# Генератор этикеток — VK-бот

Бот принимает Excel (.xlsx) в формате dowland и возвращает PDF с этикетками.

## Запуск локально

```bash
cd vk_bot
pip install -r requirements.txt
cp .env.example .env
# Вставьте VK_TOKEN в .env
python vk_bot.py
```

## Как получить токен VK

1. Создайте сообщество ВКонтакте.
2. Настройки сообщества → Работа с API → создайте ключ доступа.
3. Права: сообщения сообщества, документы.
4. Включите Long Poll API.
5. Скопируйте токен в `.env`.

## Запуск на PaaS

- Start Command: `python vk_bot.py`
- Переменная окружения: `VK_TOKEN`
