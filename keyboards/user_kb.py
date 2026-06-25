from aiogram.types import ReplyKeyboardMarkup, KeyboardButton

def get_phone_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📱 Поділитися номером телефону", request_contact=True)]
        ],
        resize_keyboard=True,
        one_time_keyboard=True
    )

def get_main_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="✨ Мій QR-код")],
            [KeyboardButton(text="🎁 Лавка нагород"), KeyboardButton(text="📜 Історія бонусів")]
        ],
        resize_keyboard=True
    )