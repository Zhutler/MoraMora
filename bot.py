import asyncio
import logging
import sys
from aiogram import Bot, Dispatcher
from config_data.config import config
from database.db import init_db
from handlers.user import user_router
from handlers.staff import staff_router

async def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(name)s - %(message)s",
        stream=sys.stdout
    )

    await init_db()

    bot = Bot(token=config.bot_token.get_secret_value())
    dp = Dispatcher()

    dp.include_router(staff_router)
    dp.include_router(user_router)

    logging.info("Система лояльності успішно запущена!")
    
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logging.info("Бот зупинений!")