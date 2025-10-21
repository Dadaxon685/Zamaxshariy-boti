from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery


admin_panel = ReplyKeyboardMarkup(
    keyboard=[
        [
            KeyboardButton(text="➕ Kitob qo‘shish"),
            KeyboardButton(text="❌ Kitob o‘chirish")
        ],
        [
            KeyboardButton(text="📦 Buyurtmalar"),
            KeyboardButton(text="👥 Foydalanuvchilar")
        ],
        [KeyboardButton(text="📢 E’lon yuborish")]
    ],
    resize_keyboard=True
)


user_panel = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="📖 Kitoblar"), KeyboardButton(text="📦 Mening buyurtmalarim")],
        [KeyboardButton(text="🔍 Kitob qidirish"), KeyboardButton(text="ℹ️ Kutubxona haqida")]
    ],
    resize_keyboard=True
)

# 📱 Telefon raqam so‘rash tugmasi
phone_btn = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text="📞 Telefon raqamni yuborish", request_contact=True)]],
    resize_keyboard=True
)