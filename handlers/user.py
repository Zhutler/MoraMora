import qrcode
from io import BytesIO
from aiogram import Router, F
from aiogram.filters import CommandStart
from aiogram.types import Message, CallbackQuery, BufferedInputFile, InlineKeyboardMarkup, InlineKeyboardButton
from database import requests as db_req
from database.models import TransactionType
from keyboards import user_kb

user_router = Router()

def generate_profile_text(name: str, level: int, exp: int, balance: int) -> str:
    if level < 3:
        status = "Кофейний турист ☕️"
    elif level < 7:
        status = "Капучинний Лорд 👑"
    else:
        status = "Амбассадор Флэт Уайта 🔥"
        
    exp_in_current_level = exp % 100
    filled_blocks = int(exp_in_current_level / 10)
    progress_bar = "▓" * filled_blocks + "░" * (10 - filled_blocks)
    
    return (
        f"Вітаємо у системі лояльності!\n\n"
        f"Клієнт: *{name}*\n"
        f"Ваш статус: *{status}*\n"
        f"Рівень: *{level}*\n"
        f"Прогрес до наступного: [{progress_bar}] {exp_in_current_level}/100\n\n"
        f"💰 Ваш баланс: *{balance} зерен*"
    )

@user_router.message(CommandStart(deep_link=False))
async def cmd_start(message: Message):
    user = await db_req.register_user(
        tg_id=message.from_user.id,
        username=message.from_user.username,
        full_name=message.from_user.full_name
    )
    
    if not user.phone_number:
        await message.answer(
            text="Для активації цифрової картки лояльності та накопичення бонусів, будь ласка, поділіться своїм номером телефону за допомогою кнопки ниже.",
            reply_markup=user_kb.get_phone_keyboard()
        )
        return

    await message.answer(
        text=generate_profile_text(user.full_name, user.level, user.exp, user.balance),
        reply_markup=user_kb.get_main_menu(),
        parse_mode="Markdown"
    )

@user_router.message(F.contact)
async def handle_contact(message: Message):
    if message.contact.user_id != message.from_user.id:
        await message.answer("Будь ласка, надішліть саме свій номер телефону через кнопку.")
        return
        
    await db_req.update_phone(message.from_user.id, message.contact.phone_number)
    user = await db_req.get_user(message.from_user.id)
    
    await message.answer(
        text="🎉 Картку лояльності успішно активовано! Ваш телефон збережено в системі закладу.",
        reply_markup=user_kb.get_main_menu()
    )
    await message.answer(
        text=generate_profile_text(user.full_name, user.level, user.exp, user.balance),
        parse_mode="Markdown"
    )

@user_router.message(F.text == "✨ Мій QR-код")
async def process_show_qr(message: Message):
    user_id = str(message.from_user.id)
    bot_link = f"https://t.me/MoraMoraMG_bot?start=earn_{user_id}"
    
    qr = qrcode.QRCode(version=1, box_size=10, border=4)
    qr.add_data(bot_link)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    
    img_buffer = BytesIO()
    img.save(img_buffer, format="PNG")
    img_buffer.seek(0)
    photo = BufferedInputFile(img_buffer.getvalue(), filename=f"qr_{user_id}.png")
    
    await message.answer_photo(
        photo=photo,
        caption=f"📱 *Ваша цифрова картка лояльності*\n\nБариста може відсканувати цей код камерою телефону для миттєвого нарахування зерен.",
        parse_mode="Markdown"
    )

@user_router.message(F.text == "🎁 Лавка нагород")
async def process_open_shop(message: Message):
    rewards = await db_req.get_available_rewards()
    user = await db_req.get_user(message.from_user.id)
    
    text = f"🎁 *Лавка нагород кофейні*\n\nТвій баланс: *{user.balance} зерен*.\nВибирай доступний приз із списку:\n"
    keyboard_buttons = []
    
    for r in rewards:
        text += f"\n🔹 *{r.title}* ({r.price} з.)\n└ {r.description}\n"
        keyboard_buttons.append([InlineKeyboardButton(
            text=f"Забрати {r.title} ➔ {r.price} з.", 
            callback_data=f"buy_reward_{r.id}"
        )])
        
    reply_markup = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)
    await message.answer(text=text, reply_markup=reply_markup, parse_mode="Markdown")

@user_router.callback_query(F.data.startswith("buy_reward_"))
async def process_buy_reward(callback: CallbackQuery):
    reward_id = int(callback.data.replace("buy_reward_", ""))
    reward = await db_req.get_reward_by_id(reward_id)
    
    tx = await db_req.create_spending_coupon(callback.from_user.id, reward_id)
    
    if not tx:
        await callback.message.answer("❌ Недостатньо зерен на балансі для купівлі цієї нагороди.")
        await callback.answer()
        return
        
    coupon_link = f"https://t.me/MoraMoraMG_bot?start=use_{tx.id}"
    
    qr = qrcode.QRCode(version=1, box_size=10, border=4)
    qr.add_data(coupon_link)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    
    img_buffer = BytesIO()
    img.save(img_buffer, format="PNG")
    img_buffer.seek(0)
    photo = BufferedInputFile(img_buffer.getvalue(), filename=f"coupon_{tx.id}.png")
    
    await callback.message.answer_photo(
        photo=photo,
        caption=f"🎉 *Купон успішно придбано!*\n\nНагорода: *{reward.title}*\n\nПокажи цей QR-код баристі на касі. Бали вже списано.",
        parse_mode="Markdown"
    )
    await callback.answer()

@user_router.message(F.text == "📜 Изитория бонусов" or F.text == "📜 Історія бонусів")
async def process_tx_history(message: Message):
    history = await db_req.get_transactions_history(message.from_user.id)
    
    if not history:
        await message.answer("📜 Ваша історія операцій поки що порожня.")
        return
        
    text = "📜 *Останні операції вашої карти:*\n\n"
    for tx in history:
        date_str = tx.timestamp.strftime("%d.%m.%Y %H:%M")
        if tx.tx_type == TransactionType.EARN:
            text += f"🟢 *+{tx.amount} з.* | {date_str}\n└ {tx.description}\n\n"
        else:
            status = "Використано" if tx.staff_id else "Активний купон"
            text += f"🔴 *-{tx.amount} з.* | {date_str} (*{status}*)\n└ {tx.description}\n\n"
            
    await message.answer(text=text, parse_mode="Markdown")