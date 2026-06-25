from aiogram.types import ReplyKeyboardMarkup, KeyboardButton

def get_staff_main_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="☕️ Нарахувати зерна")],
            [KeyboardButton(text="🔍 Пошук за номером телефону")],
            [KeyboardButton(text="👤 Режим клієнта")]
        ],
        resize_keyboard=True
    )

def get_cancel_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="❌ Скасувати операцію")]
        ],
        resize_keyboard=True
    )