from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from config import TOKEN
from database import Database
from handlers.user import register_user_handlers
from handlers.admin import register_admin_handlers
import asyncio
import logging
logging.basicConfig(level=logging.INFO)

# BotFatherdan olgan tokenni bu yerga yozing

# Bot va Dispatcher obyektlarini yaratish
bot = Bot(token=TOKEN)

# bot = Bot(token=TOKEN, connector=connector)
# Lokal ishlashda proxy shart emas
dp = Dispatcher(storage=MemoryStorage())

# Database obyekt
db = Database()

# main.py
# ...
from handlers.user import register_user_handlers
from handlers.admin import register_admin_handlers
# ...
async def main():
    print("🤖 Bot ishga tushdi...")
    # Handlerlarni ro'yxatdan o'tkazish
    register_user_handlers(dp, db, bot)
    register_admin_handlers(dp, db,bot)
    await dp.start_polling(bot)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except:
        print("broo bot stop boldi")