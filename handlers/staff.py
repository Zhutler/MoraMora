from aiogram import Router, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, ReplyKeyboardRemove
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from config_data.config import config
from database import requests as db_req
from database.db import async_session_maker
from database.models import User
from keyboards import staff_kb, user_kb
from sqlalchemy import select

staff_router = Router()

class StaffStates(StatesGroup):
    waiting_for_client = State()
    waiting_for_amount = State()
    waiting_for_search = State()

CASHBACK_PERCENT = 10

async def is_staff(tg_id: int) -> bool:
    if tg_id == config.admin_id:
        return True
    user = await db_req.get_user(tg_id)
    return user is not None and user.role.value in ["staff", "admin"]

@staff_router.message(CommandStart(deep_link=True))
async def cmd_start_deep_link(message: Message, state: FSMContext, bot):
    if not await is_staff(message.from_user.id):
        return

    args = message.text.split()[1]
    
    if args.startswith("earn_"):
        client_id = args.replace("earn_", "")
        if not client_id.isdigit():
            await message.answer("Помилка зчитування QR-коду профілю.")
            return
            
        client = await db_req.get_user(int(client_id))
        if not client:
            await message.answer("Клієнта не знайдено в базі.")
            return

        await state.update_data(client_tg_id=client.telegram_id)
        await state.set_state(StaffStates.waiting_for_amount)
        await message.answer(
            f"📱 QR-код профілю відскановано!\n\nКлієнт: {client.full_name}\nБаланс: {client.balance} зерен.\n\nВведіть суму чеку (грн):",
            reply_markup=staff_kb.get_cancel_keyboard()
        )
        
    elif args.startswith("use_"):
        tx_id = args.replace("use_", "")
        if not tx_id.isdigit():
            await message.answer("Помилка зчитування QR-коду купона.")
            return
            
        tx = await db_req.get_transaction_by_id(int(tx_id))
        if not tx:
            await message.answer("Критична помилка: купон не знайдено.")
            return
            
        if tx.staff_id is not None:
            await message.answer("⚠️ Увага! Цей купон вже був використаний. Відмова у видачі.")
            return
            
        await db_req.mark_coupon_as_used(tx.id, message.from_user.id)
        client = await db_req.get_user(tx.user_id)
        
        await message.answer(
            f"✅ Купон успішно погашено!\n\n🎁 Подарунок: *{tx.description.replace('Купон: ', '')}*\n👤 Отримувач: {client.full_name}\n\nВидайте нагороду клієнту.",
            parse_mode="Markdown"
        )
        
        try:
            await bot.send_message(
                chat_id=tx.user_id,
                text=f"🎁 На касі успішно видано вашу нагороду: *{tx.description.replace('Купон: ', '')}*.\nДякуємо, що ви з нами!",
                parse_mode="Markdown"
            )
        except Exception:
            pass

@staff_router.message(F.text == "👤 Режим клієнта")
async def back_to_user_mode(message: Message, state: FSMContext):
    await state.clear()
    user = await db_req.get_user(message.from_user.id)
    from handlers.user import generate_profile_text
    await message.answer("Ви повернулися в режим клієнта. Меню лояльності активовано.", reply_markup=user_kb.get_main_menu())
    await message.answer(text=generate_profile_text(user.full_name, user.level, user.exp, user.balance), parse_mode="Markdown")

@staff_router.message(F.text == "❌ Скасувати операцію")
async def cancel_action(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Операцію скасовано.", reply_markup=staff_kb.get_staff_main_menu())

@staff_router.message(F.text == "☕️ Нарахувати зерна")
async def start_earn_points(message: Message, state: FSMContext):
    if not await is_staff(message.from_user.id):
        return
    await state.set_state(StaffStates.waiting_for_client)
    await message.answer(
        "Введіть Telegram ID клієнта або його номер телефону (у форматі +380...):",
        reply_markup=staff_kb.get_cancel_keyboard()
    )

@staff_router.message(StaffStates.waiting_for_client)
async def process_client_identity(message: Message, state: FSMContext):
    input_data = message.text.strip()
    client = None
    async with async_session_maker() as session:
        if input_data.isdigit():
            result = await session.execute(select(User).where(User.telegram_id == int(input_data)))
            client = result.scalar_one_or_none()
        else:
            result = await session.execute(select(User).where(User.phone_number == input_data))
            client = result.scalar_one_or_none()

    if not client:
        await message.answer("Клієнта не знайдено в базі даних. Спробуйте ще раз або скасуйте операцію.")
        return

    await state.update_data(client_tg_id=client.telegram_id)
    await state.set_state(StaffStates.waiting_for_amount)
    await message.answer(
        f"Клієнт: {client.full_name}\nПоточний баланс: {client.balance} зерен.\n\nВведіть суму чеку (тільки ціле число в грн):",
        reply_markup=staff_kb.get_cancel_keyboard()
    )

@staff_router.message(StaffStates.waiting_for_amount)
async def process_amount_and_finish(message: Message, state: FSMContext, bot):
    if not message.text.isdigit():
        await message.answer("Будь ласка, введіть коректну суму чеку цифрами.")
        return

    cash_amount = int(message.text)
    data = await state.get_data()
    client_tg_id = data.get("client_tg_id")

    points_added, new_balance = await db_req.add_points(
        tg_id=client_tg_id,
        cash_amount=cash_amount,
        cashback_percent=CASHBACK_PERCENT,
        staff_id=message.from_user.id
    )

    await state.clear()
    await message.answer(
        f"Успішно! Нараховано {points_added} зерен. Новий баланс клієнта: {new_balance} зерен.",
        reply_markup=staff_kb.get_staff_main_menu()
    )

    try:
        client_updated = await db_req.get_user(client_tg_id)
        from handlers.user import generate_profile_text
        await bot.send_message(
            chat_id=client_tg_id,
            text=f"🎉 Баланс оновлено!\n\n" + generate_profile_text(client_updated.full_name, client_updated.level, client_updated.exp, client_updated.balance),
            reply_markup=user_kb.get_main_menu(),
            parse_mode="Markdown"
        )
    except Exception:
        pass

@staff_router.message(F.text == "🔍 Пошук за номером телефону")
async def start_client_search(message: Message, state: FSMContext):
    if not await is_staff(message.from_user.id):
        return
    await state.set_state(StaffStates.waiting_for_search)
    await message.answer(
        "Введіть Telegram ID клієнта або його номер телефону (наприклад, +380...):",
        reply_markup=staff_kb.get_cancel_keyboard()
    )

@staff_router.message(StaffStates.waiting_for_search)
async def process_pure_search(message: Message, state: FSMContext):
    input_data = message.text.strip()
    client = None
    async with async_session_maker() as session:
        if input_data.isdigit():
            result = await session.execute(select(User).where(User.telegram_id == int(input_data)))
            client = result.scalar_one_or_none()
        else:
            result = await session.execute(select(User).where(User.phone_number == input_data))
            client = result.scalar_one_or_none()

    if not client:
        await message.answer("Клієнта не знайдено.")
        return

    await state.clear()
    await message.answer(
        f"📋 *Інформація про клієнта:*\n\n"
        f"👤 Клієнт: *{client.full_name}*\n"
        f"📱 Телефон: `{client.phone_number or 'Не вказано'}`\n"
        f"🆔 Telegram ID: `{client.telegram_id}`\n\n"
        f"📊 Поточний рівень: *{client.level}*\n"
        f"💰 Бонусний баланс: *{client.balance} зерен*\n"
        f"📈 Загальний досвід (EXP): *{client.exp}*",
        reply_markup=staff_kb.get_staff_main_menu(),
        parse_mode="Markdown"
    )

@staff_router.message(Command("staff"))
async def cmd_staff_panel(message: Message):
    if message.from_user.id == config.admin_id:
        await message.answer("Перемикання на робочий інтерфейс бариста:", reply_markup=staff_kb.get_staff_main_menu())