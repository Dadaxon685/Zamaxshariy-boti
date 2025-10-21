from aiogram import Router, F, types, Bot
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.types import Message
from config import ADMINS
from buttons import admin_panel, user_panel, phone_btn
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.types import InputFile
import os 
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton

# from database import *
router = Router()

# 🧠 FSM Holatlar
class RegisterState(StatesGroup):
    full_name = State()
    phone = State()

class SearchBook(StatesGroup):
    waiting_for_title = State()


user_page = {}
def register_user_handlers(dp, db, bot: Bot):
    dp.include_router(router)

    # 🚀 /start komandasi
    @router.message(CommandStart())
    async def start(message: Message, state: FSMContext):
        telegram_id = message.from_user.id

        # 👑 Admin panel
        if telegram_id in ADMINS:
            await message.answer("👋 Xush kelibsiz, Admin!", reply_markup=admin_panel)
            return

        # 📋 Foydalanuvchi bazada bormi?
        user = db.get_user(telegram_id)
        if not user:
            db.add_user(telegram_id)  # faqat id bilan
            await message.answer("👋 Xush kelibsiz!\nKutubxona botidan foydalanish uchun ismingizni va familyangizni kiriting:")
            await state.set_state(RegisterState.full_name)
            return

        full_name = user[2] if len(user) > 2 else None
        phone = user[3] if len(user) > 3 else None

        if not full_name:
            await message.answer("📛 Iltimos, ismingizni va familyangizni kiriting:")
            await state.set_state(RegisterState.full_name)
            return

        if not phone:
            await message.answer("📞 Endi telefon raqamingizni yuboring:", reply_markup=phone_btn)
            await state.set_state(RegisterState.phone)
            return

        await message.answer(f"👋 Xush kelibsiz, {full_name}!", reply_markup=user_panel)

    # 📛 Ism olish
    @router.message(RegisterState.full_name)
    async def get_full_name(message: Message, state: FSMContext):
        full_name = message.text.strip()
        telegram_id = message.from_user.id

        db.update_full_name(telegram_id, full_name)
        await state.update_data(full_name=full_name)

        await message.answer("📞 Endi telefon raqamingizni yuboring:", reply_markup=phone_btn)
        await state.set_state(RegisterState.phone)

    # ☎️ Telefon raqam olish
    @router.message(RegisterState.phone, F.contact)
    async def get_phone(message: Message, state: FSMContext):
        telegram_id = message.from_user.id
        phone = message.contact.phone_number

        db.update_phone(telegram_id, phone)

        await message.answer("✅ Ro‘yxatdan o‘tish yakunlandi!", reply_markup=user_panel)
        await state.clear()

    # 🧾 Kitoblar bo‘limi

    # 📖 Kitoblar ro‘yxatini ko‘rsatish
    @router.message(F.text == "📖 Kitoblar")
    async def show_books(message: Message):
        telegram_id = message.from_user.id
        books = db.get_all_books()

        if not books:
            await message.answer("📚 Hozircha kitoblar mavjud emas.")
            return

        user_page[telegram_id] = 0  # 1-kitobdan boshlanadi
        await send_book_page(message, telegram_id, db, edit=False)


    # 📘 Tugmalar orqali sahifalarni almashtirish
    @router.callback_query(F.data.startswith("page_"))
    async def switch_page(callback: types.CallbackQuery):
        telegram_id = callback.from_user.id
        direction = callback.data.split("_")[1]
        books = db.get_all_books()

        if not books:
            await callback.answer("📚 Hozircha kitoblar yo‘q.", show_alert=True)
            return

        page = user_page.get(telegram_id, 0)

        if direction == "next" and page < len(books) - 1:
            page += 1
        elif direction == "prev" and page > 0:
            page -= 1

        user_page[telegram_id] = page
        await send_book_page(callback.message, telegram_id, db, edit=True)
        await callback.answer()


    # 📘 Kitob bron qilish
    @router.callback_query(F.data.startswith("bron_"))
    async def handle_bron(call: types.CallbackQuery):
        telegram_id = call.from_user.id
        user = db.get_user(telegram_id)

        if not user:
            await call.message.answer("Iltimos, ro‘yxatdan o‘ting.")
            await call.answer()
            return

        book_id = int(call.data.split("_")[1])
        success = db.add_order(user_id=user[0], book_id=book_id)
        if not success:
            await call.message.answer("⚠️ Siz bu kitobni allaqachon bron qilgansiz!")
        else:
            await call.message.answer("✅ Kitob muvaffaqiyatli bron qilindi!")

        await call.answer()


    # 🔹 Yordamchi funksiya: kitob sahifasini yuborish
    async def send_book_page(message_or_callback, telegram_id, db, edit=False):
        books = db.get_all_books()
        if not books:
            await message_or_callback.answer("📚 Hozircha kitoblar mavjud emas.")
            return

        page = user_page.get(telegram_id, 0)
        total = len(books)

        # Agar indeks noto‘g‘ri bo‘lsa
        if page < 0 or page >= total:
            page = 0
            user_page[telegram_id] = 0

        book_id, title, author, photo_id = books[page]

        # Inline tugmalar
        buttons = [
            [
                InlineKeyboardButton(text="⬅️ Oldingi", callback_data="page_prev"),
                InlineKeyboardButton(text=f"{page + 1}/{total}", callback_data="none"),
                InlineKeyboardButton(text="➡️ Keyingi", callback_data="page_next"),
            ],
            [InlineKeyboardButton(text="📘 Bron qilish", callback_data=f"bron_{book_id}")]
        ]
        markup = InlineKeyboardMarkup(inline_keyboard=buttons)

        caption = f"📖 <b>{title}</b>\n👤 {author}"

        # --- 1️⃣ Rasmni tekshiramiz
        if not photo_id or photo_id.strip() == "":
            # Agar rasm yo‘q bo‘lsa — matn bilan yuboramiz
            if edit:
                try:
                    await message_or_callback.edit_text(
                        text=caption, reply_markup=markup, parse_mode="HTML"
                    )
                except:
                    await message_or_callback.answer(
                        caption, reply_markup=markup, parse_mode="HTML"
                    )
            else:
                await message_or_callback.answer(
                    caption, reply_markup=markup, parse_mode="HTML"
                )
            return

        # --- 2️⃣ Rasmli xabar yuborish
        try:
            if edit:
                media = types.InputMediaPhoto(media=photo_id, caption=caption, parse_mode="HTML")
                await message_or_callback.edit_media(media=media, reply_markup=markup)
            else:
                await message_or_callback.answer_photo(
                    photo=photo_id, caption=caption, reply_markup=markup, parse_mode="HTML"
                )

        # --- 3️⃣ Agar file_id yaroqsiz bo‘lsa — matnli yuborish
        except Exception as e:
            print(f"⚠️ Rasm yuborishda xato: {e}")
            try:
                if edit:
                    await message_or_callback.edit_text(
                        text=f"{caption}\n\n⚠️ Rasmni yuklashda xatolik bo‘ldi.",
                        reply_markup=markup,
                        parse_mode="HTML"
                    )
                else:
                    await message_or_callback.answer(
                        f"{caption}\n\n⚠️ Rasmni yuklashda xatolik bo‘ldi.",
                        reply_markup=markup,
                        parse_mode="HTML"
                    )
            except:
                await message_or_callback.answer(
                    f"{caption}\n⚠️ Rasm mavjud emas.",
                    reply_markup=markup,
                    parse_mode="HTML"
                )


    @router.message(F.text == "📦 Mening buyurtmalarim")
    async def show_my_orders(message: types.Message):
        telegram_id = message.from_user.id
        orders = db.get_user_orderss(telegram_id)

        if not orders:
            await message.answer("📭 Sizda hali buyurtmalar yo‘q.")
            return

        for order_id, title, status in orders:
            emoji = "🟢" if status == "Tasdiqlandi" else "🕓" if status == "Kutilmoqda" else "🔴"
            text = f"{emoji} <b>{title}</b> — {status}"
            

            # 🔹 Tugmalar
            if status == "Kutilmoqda":
                # faqat "Bekor qilish"
                keyboard = InlineKeyboardMarkup(
                    inline_keyboard=[
                        [
                            InlineKeyboardButton(
                                text="❌ Buyurtmani bekor qilish",
                                callback_data=f"delete_order:{order_id}"
                            )
                        ]
                    ]
                )
            else:  # Tasdiqlandi
                keyboard = InlineKeyboardMarkup(
                    inline_keyboard=[
                        [
                            InlineKeyboardButton(
                                text="❌ Barchasini o‘chirish",
                                callback_data=f"delete_all:{telegram_id}"
                            ),
                            InlineKeyboardButton(
                                text="✅ Buyurtma berish",
                                callback_data=f"order:{order_id}"
                            )
                        ]
                    ]
                )

            await message.answer(text, parse_mode="HTML", reply_markup=keyboard)
    @router.callback_query(lambda c: c.data and c.data.startswith("delete_order"))
    async def delete_single_order(callback: types.CallbackQuery):
        order_id = int(callback.data.split(":")[1])

        # Buyurtmani bazadan o‘chiramiz
        db.delete_order(order_id)

        # Foydalanuvchiga javob
        await callback.message.edit_text("❌ Ushbu buyurtma bekor qilindi.")
        await callback.answer()

    # Callbacklar
    @router.callback_query(lambda c: c.data and c.data.startswith("delete_all"))
    async def delete_all_orders(callback: types.CallbackQuery):
        telegram_id = int(callback.data.split(":")[1])  # Foydalanuvchi ID sini olish
        db.delete_all_orders(telegram_id)  # Barcha buyurtmalarni o‘chirish

        # O‘chirilganligini bildirish
        await callback.message.edit_text("🗑️ Barcha buyurtmalaringiz o‘chirildi.")
        await callback.answer()

    
    @router.callback_query(lambda c: c.data and c.data.startswith("order"))
    async def order_book(callback: types.CallbackQuery, state: FSMContext):
        order_id = int(callback.data.split(":")[1])
        # Userdan location so‘rash
        keyboard = ReplyKeyboardMarkup(
            keyboard=[[KeyboardButton(text="📍 Manzilni yuborish", request_location=True)]],
            resize_keyboard=True,
            one_time_keyboard=True
        )
        await callback.message.answer("📌 Iltimos, manzilingizni yuboring:", reply_markup=keyboard)
        await state.update_data(order_id=order_id)
        await callback.answer()

    # Location kelganda
    from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

    @router.message(F.content_type == "location")
    async def receive_location(message: types.Message, state: FSMContext):
        data = await state.get_data()
        order_id = data.get("order_id")
        user_location = message.location

        # Order, user, book ma’lumotlarini olish
        order = db.get_order_by_id(order_id) if order_id else None
        user = db.get_user_by_id(order[1]) if order else None
        book = db.get_book_by_id(order[2]) if order else None

        if not order or not user or not book:
            await message.answer("❌ Buyurtma, user yoki kitob topilmadi.")
            await state.clear()
            return

        # Google Maps link
        google_maps = f"https://www.google.com/maps?q={user_location.latitude},{user_location.longitude}"

        # Adminga yuboriladigan tugmalar
        admin_keyboard = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="✅ Qabul qilish", callback_data=f"accept_order:{order_id}:{user[1]}"),
            InlineKeyboardButton(text="❌ Bekor qilish", callback_data=f"reject_order:{order_id}:{user[1]}")
        ]])
        
        phone = user[3] if user[3] else "☎️ Telefon raqam kiritilmagan"
        time = order[4] if order and order[4] else "⏰ Vaqtni olishda xatolik"
        # Adminga yuborish
        for admin_id in ADMINS:
            try:
                await bot.send_message(
                    admin_id,
                    f"📦 <b>Yangi buyurtma!</b>\n\n"
                    f"👤 Foydalanuvchi: <b>{user[2]}</b>\n"
                    f"📱 <b>Telefon:</b> +{phone}\n"
                    f"📚 Kitob: <b>{book[1]}</b>\n"
                    f"🕧Vaqt:<b>{time}</b>\n"
                    f"📍 <a href='{google_maps}'>Manzil (Google Maps)</a>",
                    parse_mode="HTML",
                    reply_markup=admin_keyboard
                )
            except Exception as e:
                print(f"Xatolik {admin_id}: {e}")

        # Userga xabar
        await message.answer(
            "✅ Sizning buyurtmangiz qabul qilindi. Tez orada siz bilan bog‘lanamiz.",
            reply_markup=user_panel
        )
        await state.clear()


    # ✅ ADMIN QABUL QILSA
    @router.callback_query(lambda c: c.data and c.data.startswith("accept_order"))
    async def accept_order(callback: types.CallbackQuery):
        _, order_id, user_id = callback.data.split(":")
        order_id, user_id = int(order_id), int(user_id)

        # 🔹 Buyurtma va kitob ma'lumotlarini olish
        order = db.get_order_by_id(order_id)
        if not order:
            await callback.answer("Buyurtma topilmadi!", show_alert=True)
            return

        book = db.get_book_by_id(order[2])
        book_name = book[1] if book else "Noma’lum kitob"

        # 🔹 Buyurtma holatini yangilaymiz
        db.update_order_status(order_id, "Tasdiqlandi")

        # 🔹 Userning savatidan shu kitobni o‘chiramiz
        try:
            db.remove_from_cart(user_id, order[2])  # bu funksiya bo‘lishi kerak
        except Exception as e:
            print(f"⚠️ Savatdan o‘chirishda xatolik: {e}")

        # 🔹 Userga xabar
        try:
            await bot.send_message(
                user_id,
                f"✅ Sizning <b>{book_name}</b> kitobingiz qabul qilindi!\n"
                f"📦 Tez orada Siz bilan bog'lanamiz beriladi.",
                parse_mode="HTML"
            )
        except Exception as e:
            print(f"Userga xabar yuborishda xatolik: {e}")

        await callback.answer("Buyurtma qabul qilindi ✅")
        await callback.message.edit_reply_markup(reply_markup=None)


    # ❌ ADMIN BEKOR QILSA
    @router.callback_query(lambda c: c.data and c.data.startswith("reject_order"))
    async def reject_order(callback: types.CallbackQuery):
        _, order_id, user_id = callback.data.split(":")
        order_id, user_id = int(order_id), int(user_id)

        # Ma'lumotlarni olish
        order = db.get_order_by_id(order_id)
        book = db.get_book_by_id(order[2]) if order else None
        book_name = book[1] if book else "Noma’lum kitob"

        # Buyurtma holatini yangilaymiz
        db.update_order_status(order_id, "Bekor qilindi")

        # Userga xabar
        try:
            await bot.send_message(
                user_id,
                f"❌ Afsuski, <b>{book_name}</b> kitobidan bazada qolmagan.\n"
                f"📚 Iltimos, boshqa kitobni buyurtma qilib ko‘ring.",
                parse_mode="HTML"
            )
        except Exception as e:
            print(f"Userga xabar yuborishda xatolik: {e}")

        await callback.answer("Buyurtma bekor qilindi ❌")
        await callback.message.edit_reply_markup(reply_markup=None)

        # Buyurtma statusini yangilash
        db.update_order_status(order_id, "Kutilmoqda")

        # await state.clear()

        
    # 🔍 Kitob qidirishni boshlash
# 🔍 Kitob qidirish
    @router.message(F.text == "🔍 Kitob qidirish")
    async def start_search(message: types.Message, state: FSMContext):
        await message.answer("🔎 Qidirayotgan kitob nomini kiriting:")
        await state.set_state(SearchBook.waiting_for_title)

    @router.message(SearchBook.waiting_for_title)
    async def process_search(message: types.Message, state: FSMContext):
        title = message.text
        books = db.search_book(title)

        if not books:
            await message.answer("😕 Bunday nomdagi kitob topilmadi.")
            await state.clear()
            return

        user = db.get_user(message.from_user.id)
        if not user:
            await message.answer("❌ Iltimos, ro‘yxatdan o‘ting.")
            await state.clear()
            return

        for book in books:
            book_id, title, author, image_path = book
            caption = f"📘 <b>{title}</b>\n👤 <i>{author}</i>"

            # Inline tugma yaratamiz — bron qilish
            markup = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="📘 Bron qilish", callback_data=f"bron_{book_id}")]
            ])

            if image_path and os.path.exists(image_path):
                await message.answer_photo(
                    photo=InputFile(image_path),
                    caption=caption,
                    reply_markup=markup,
                    parse_mode="HTML"
                )
            else:
                await message.answer(
                    caption,
                    reply_markup=markup,
                    parse_mode="HTML"
                )

        await state.clear()
    @router.callback_query(F.data.startswith("bron_"))
    async def handle_bron(call: types.CallbackQuery):
        telegram_id = call.from_user.id
        user = db.get_user(telegram_id)

        if not user:
            await call.message.answer("Iltimos, ro‘yxatdan o‘ting.")
            await call.answer()
            return

        book_id = int(call.data.split("_")[1])
        db.add_order(user_id=user[0], book_id=book_id)
        await call.message.answer("✅ Kitob muvaffaqiyatli bron qilindi!")
        await call.answer()



    # --- Yordamchi funksiya
    async def send_book_page(message_or_callback, telegram_id, db, edit=False):
        books = db.get_all_books()
        if not books:
            await message_or_callback.answer("📚 Hozircha kitoblar mavjud emas.")
            return

        page = user_page.get(telegram_id, 0)
        total = len(books)

        if page < 0 or page >= total:
            page = 0
            user_page[telegram_id] = 0

        book_id, title, author, photo_id = books[page]

        buttons = [
            [
                InlineKeyboardButton(text="⬅️ Oldingi", callback_data="page_prev"),
                InlineKeyboardButton(text=f"{page + 1}/{total}", callback_data="none"),
                InlineKeyboardButton(text="➡️ Keyingi", callback_data="page_next"),
            ],
            [InlineKeyboardButton(text="📘 Bron qilish", callback_data=f"bron_{book_id}")]
        ]
        markup = InlineKeyboardMarkup(inline_keyboard=buttons)
        caption = f"📖 <b>{title}</b>\n👤 {author}"

        try:
            if edit:
                media = types.InputMediaPhoto(media=photo_id, caption=caption, parse_mode="HTML")
                await message_or_callback.edit_media(media=media, reply_markup=markup)
            else:
                await message_or_callback.answer_photo(
                    photo=photo_id, caption=caption, reply_markup=markup, parse_mode="HTML"
                )
        except:
            await message_or_callback.answer(caption, reply_markup=markup, parse_mode="HTML")



    @router.message(F.text == "ℹ️ Kutubxona haqida")
    async def about_library(message: types.Message):
        text = (
            "🏛 Mahmud Zamaxshariy nomidagi Xorazm viloyat axborot-kutubxona markazi\n\n"
            "📚 Biz haqimizda:\n"
            "Kutubxona foydalanuvchilarga zamonaviy bilim, madaniyat va texnologiyalarni taqdim etuvchi ochiq axborot markazidir.\n\n"
            "📍 Manzil:Xorazm viloyati, Urganch shahar, A.Qodiriy ko'chasi 2B\n"
            "☎️ Aloqa: +998 95 621 20 40 \n"
            "✉️ Email: info@xorazmakshariy.uz\n"
            "🌐 Veb-sayt: https://xorazm.natlib.uz/\n\n"
            "Quyidagi havolalar orqali bizni ijtimoiy tarmoqlarda kuzatishingiz mumkin 👇"
        )

        links = InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="🌐 Web-sayt", url="https://xorazm.natlib.uz/"),
                InlineKeyboardButton(text="📘 Facebook", url="https://www.facebook.com/khorezmilc")
            ],
            [
                InlineKeyboardButton(text="📸 Instagram", url="https://www.instagram.com/mzamaxshariyxorazmakm/"),
                InlineKeyboardButton(text="🐦 X (Twitter)", url="https://x.com/Xorazm_akm")
            ],
            [
                InlineKeyboardButton(text="▶️ YouTube", url="https://www.youtube.com/@mahmudzamaxshariynomidagix4602/videos?view=0&sort=dd&shelf_id=0"),
                InlineKeyboardButton(text="📱 Telegram", url="https://t.me/xorazmakm1")
            ],
            [
                InlineKeyboardButton(
                    text="📍 Manzilni xaritada ko‘rish",
                    url="https://www.google.com/maps/place/Mahmud+Zamaxshariy+nomidagi+Xorazm+viloyati+axborot+-+kutubxona+markazi/@41.5496395,60.6328224,17z"
                )
            ]
        ])

        await message.answer(text, reply_markup=links)

