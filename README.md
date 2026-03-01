# 💅 Nail Beauty Bot

Telegram-бот для записи в маникюрный салон.

## 🚀 Быстрый старт

### Через Docker (рекомендуется)

```bash
cp .env.example .env
# Заполните .env своими данными
docker-compose up -d
```

### Вручную

```bash
# 1. Установка зависимостей
pip install -r requirements.txt

# 2. Настройка окружения
cp .env.example .env
# Заполните .env

# 3. Запуск PostgreSQL и Redis (должны быть запущены)

# 4. Миграции БД
alembic upgrade head

# 5. Запуск бота
python main.py
```

## ⚙️ Переменные окружения (.env)

| Переменная | Описание |
|---|---|
| `BOT_TOKEN` | Токен от @BotFather |
| `ADMIN_IDS` | ID администраторов через запятую |
| `DB_HOST` | Хост PostgreSQL |
| `DB_NAME` | Имя базы данных |
| `DB_USER` | Пользователь БД |
| `DB_PASS` | Пароль БД |
| `REDIS_HOST` | Хост Redis |

## 📋 Команды бота

| Команда | Описание |
|---|---|
| `/start` | Главное меню |
| `/admin` | Панель администратора |
| `/ban <tg_id>` | Заблокировать пользователя |
| `/unban <tg_id>` | Разблокировать пользователя |

## 🏗 Архитектура

```
nail_beauty_bot/
├── data/           # Конфиги и FSM-состояния
├── database/       # ORM-модели и запросы
├── handlers/       # Обработчики сообщений
├── keyboards/      # Клавиатуры
├── middlewares/    # Троттлинг, бан, логирование
├── migrations/     # Alembic миграции
├── utils/          # Планировщик, уведомления, валидаторы
└── main.py         # Точка входа
```
