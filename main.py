import asyncio
import aiosqlite
import os

from datetime import datetime, timedelta

from aiogram import Bot, Dispatcher, F
from aiogram.types import (
    Message,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    CallbackQuery
)
from aiogram.filters import Command

TOKEN = os.getenv("TOKEN")

bot = Bot(token=TOKEN)
dp = Dispatcher()


# =========================
# Клавиатура
# =========================

menu = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(
                text="➕ Добавить задачу",
                callback_data="help_add"
            ),

            InlineKeyboardButton(
                text="📚 Список задач",
                callback_data="help_tasks"
            )
        ],

        [
            InlineKeyboardButton(
                text="⏰ Напоминание",
                callback_data="help_remind"
            ),

            InlineKeyboardButton(
                text="🕒 Напоминание по времени",
                callback_data="help_remindat"
            )
        ],

        [
            InlineKeyboardButton(
                text="🗑 Удаление задачи",
                callback_data="help_delete"
            )
        ]
    ]
)


# =========================
# База данных
# =========================

async def create_db():

    async with aiosqlite.connect("tasks.db") as db:

        await db.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                task TEXT
            )
        """)

        await db.commit()


# =========================
# START
# =========================
@dp.message(Command("start"))
async def start(message: Message):

    await message.answer(
        "👋 Добро пожаловать в Task Bot!\n\n"
        "🚀 Нажми кнопку чтобы увидеть пример команды",
        reply_markup=menu
    )


# =========================
# CALLBACK КНОПКИ
# =========================

HELP_MESSAGES = {
    "help_add": "✏️ Пример:\n\n/add Сделать уроки",
    "help_tasks": "📚 Показать задачи:\n\n/tasks",
    "help_remind": "⏰ Напоминание через время:\n\n/remind 10 Проверить чай",
    "help_remindat": "🕒 Напоминание на время:\n\n/remindat 18:30 Сделать уроки",
    "help_delete": "🗑 Удаление задачи:\n\n/delete ID"
}

@dp.callback_query(F.data.in_(HELP_MESSAGES.keys()))
async def help_callback(callback: CallbackQuery):
    await callback.message.answer(HELP_MESSAGES[callback.data])
    await callback.answer()


# =========================
# Добавление задач
# =========================

@dp.message(Command("add"))
async def add_task(message: Message):

    args = message.text.split(maxsplit=1)

    if len(args) < 2:

        await message.answer(
            "❌ Использование:\n/add Сделать уроки"
        )

        return

    task = args[1].strip()

    if not task:

        await message.answer(
            "❌ Задача не может быть пустой"
        )

        return

    async with aiosqlite.connect("tasks.db") as db:

        await db.execute(
            "INSERT INTO tasks (user_id, task) VALUES (?, ?)",
            (message.from_user.id, task)
        )

        await db.commit()

    await message.answer(
        f"✅ Задача добавлена:\n\n📌 {task}"
    )


# =========================
# Просмотр задач
# =========================

@dp.message(Command("tasks"))
async def get_tasks(message: Message):

    async with aiosqlite.connect("tasks.db") as db:

        cursor = await db.execute(
            "SELECT id, task FROM tasks WHERE user_id = ?",
            (message.from_user.id,)
        )

        tasks = await cursor.fetchall()

    if not tasks:

        await message.answer(
            "📭 У тебя пока нет задач"
        )

        return

    text = "📚 Твои задачи:\n\n"

    for task_id, task in tasks:

        text += f"🆔 {task_id} — {task}\n"

    text += "\n🗑 Удаление:\n/delete ID"

    await message.answer(text)


# =========================
# Удаление задач
# =========================

@dp.message(Command("delete"))
async def delete_task(message: Message):

    args = message.text.split(maxsplit=1)

    if len(args) < 2:

        await message.answer(
            "❌ Использование:\n/delete ID"
        )

        return

    try:
        task_id = int(args[1])

    except ValueError:

        await message.answer(
            "❌ ID должен быть числом"
        )

        return

    async with aiosqlite.connect("tasks.db") as db:

        cursor = await db.execute(
            "SELECT id FROM tasks WHERE id = ? AND user_id = ?",
            (task_id, message.from_user.id)
        )

        task = await cursor.fetchone()

        if not task:

            await message.answer(
                "❌ Задача не найдена"
            )

            return

        await db.execute(
            "DELETE FROM tasks WHERE id = ?",
            (task_id,)
        )

        await db.commit()

    await message.answer(
        f"🗑 Задача {task_id} удалена"
    )


# =========================
# Таймер напоминаний
# =========================

async def reminder_timer(seconds, text, chat_id):

    await asyncio.sleep(seconds)

    await bot.send_message(
        chat_id,
        f"⏰ Напоминание!\n\n📌 {text}"
    )


# =========================
# Напоминание через секунды
# =========================

@dp.message(Command("remind"))
async def remind(message: Message):

    args = message.text.split(maxsplit=2)

    if len(args) < 3:

        await message.answer(
            "❌ Использование:\n/remind 10 Текст"
        )

        return

    try:
        seconds = int(args[1])

    except ValueError:

        await message.answer(
            "❌ Время должно быть числом"
        )

        return

    text = args[2].strip()

    asyncio.create_task(
        reminder_timer(
            seconds,
            text,
            message.chat.id
        )
    )

    await message.answer(
        f"✅ Напоминание установлено на {seconds} сек."
    )


# =========================
# Напоминание на время
# =========================

@dp.message(Command("remindat"))
async def remind_at(message: Message):

    args = message.text.split(maxsplit=2)

    if len(args) < 3:

        await message.answer(
            "❌ Использование:\n/remindat 18:30 Текст"
        )

        return

    time_str = args[1]
    text = args[2].strip()

    try:

        reminder_time = datetime.strptime(
            time_str,
            "%H:%M"
        ).time()

    except ValueError:

        await message.answer(
            "❌ Неправильный формат времени"
        )

        return

    now = datetime.now()

    target_datetime = datetime.combine(
        now.date(),
        reminder_time
    )

    if target_datetime < now:

        target_datetime += timedelta(days=1)

    delay = (
        target_datetime - now
    ).total_seconds()

    asyncio.create_task(
        reminder_timer(
            delay,
            text,
            message.chat.id
        )
    )

    await message.answer(
        f"⏰ Напоминание установлено на {time_str}"
    )


# =========================
# Запуск
# =========================

async def main():

    await create_db()

    print("🚀 Bot running...")

    await bot.delete_webhook(
        drop_pending_updates=True
    )

    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())