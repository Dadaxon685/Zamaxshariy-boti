from aiogram import Router, F, types, Bot
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    ReplyKeyboardMarkup, KeyboardButton,
    InlineKeyboardMarkup, InlineKeyboardButton
)
from config import ADMINS
from buttons import user_panel
from database import Database

router = Router()

# 🔘 Admin panel
admin_panel = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="➕ Kitob qo‘shish"), KeyboardButton(text="❌ Kitob o‘chirish")],
        [KeyboardButton(text="📦 Buyurtmalar"), KeyboardButton(text="👤 Foydalanuvchilar")],
    ],
    resize_keyboard=True
)

# ✅ Admin holatlari
class AdminState(StatesGroup):
    title = State()
    author = State()
    image = State()
    confirm = State()
    delete = State()

#  🔹 Holatlar
class AnnouncementState(StatesGroup):
    waiting_for_content = State()
user_pages = {}

def register_admin_handlers(dp, db, bot: Bot):
    # Faqat adminlar uchun
    router.message.filter(F.from_user.id.in_(ADMINS))
    dp.include_router(router)

    # 🚀 /admin komandasi
    @router.message(Command("admin"))
    async def admin_start(message: types.Message, state: FSMContext):
        await state.clear()
        await message.answer("🛠 Siz maʼmur panelidasiz.", reply_markup=admin_panel)

    # ➕ Kitob qo‘shish
    @router.message(F.text == "➕ Kitob qo‘shish")
    async def add_book_start(message: types.Message, state: FSMContext):
        await message.answer("📘 Kitob nomini kiriting:")
        await state.set_state(AdminState.title)

    @router.message(AdminState.title)
    async def add_book_title(message: types.Message, state: FSMContext):
        await state.update_data(title=message.text)
        await message.answer("✍️ Muallifni kiriting:")
        await state.set_state(AdminState.author)

    @router.message(AdminState.author)
    async def add_book_author(message: types.Message, state: FSMContext):
        await state.update_data(author=message.text)
        await message.answer("🖼 Rasm yuboring (yoki URL manzil):")
        await state.set_state(AdminState.image)

    # 🖼 Rasm yoki URL qabul qilish
    @router.message(AdminState.image, F.photo | F.text)
    async def add_book_image(message: types.Message, state: FSMContext):
        data = await state.get_data()
        title = data.get("title")
        author = data.get("author")

        if message.photo:
            image_path = message.photo[-1].file_id
        else:
            image_path = message.text

        await state.update_data(image=image_path)

        # 🔘 Tasdiqlash tugmalari
        confirm_buttons = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(text="✅ Tasdiqlayman", callback_data="confirm_yes"),
                    InlineKeyboardButton(text="❌ Bekor qilaman", callback_data="confirm_no")
                ]
            ]
        )

        # 📩 Ma’lumotni ko‘rsatish
        text = (
            f"📘 <b>Kitob nomi:</b> {title}\n"
            f"👤 <b>Muallif:</b> {author}\n"
            f"🖼 <b>Rasm:</b> {'Yuborilgan rasm' if message.photo else image_path}\n\n"
            "Kitob maʼlumotlarini tasdiqlaysizmi?"
        )

        await message.answer(text, reply_markup=confirm_buttons)
        await state.set_state(AdminState.confirm)

    # ✅ Tasdiqlash callback
    @router.callback_query(F.data == "confirm_yes", AdminState.confirm)
    async def confirm_add_book(callback: types.CallbackQuery, state: FSMContext):
        data = await state.get_data()
        title = data.get("title")
        author = data.get("author")
        image = data.get("image")

        db.add_book(title, author, image)

        await callback.message.edit_text(
            f"✅ Kitob saqlandi:\n📘 {title}\n👤 {author}"
        )
        await state.clear()

    # ❌ Bekor qilish callback
    @router.callback_query(F.data == "confirm_no", AdminState.confirm)
    async def cancel_add_book(callback: types.CallbackQuery, state: FSMContext):
        await callback.message.edit_text("❌ Kitob qo‘shish bekor qilindi.")
        await state.clear()

    # ❌ Kitob o‘chirish bosilganda
    @router.message(F.text == "❌ Kitob o‘chirish")
    async def delete_book_start(message: types.Message):
        books = db.get_all_books()
        if not books:
            await message.answer("📚 Hozircha kitoblar mavjud emas.")
            return

        # Inline tugmalarni yaratamiz
        buttons = [
            [InlineKeyboardButton(text=f"📘 {book[1]}", callback_data=f"del_{book[0]}")]
            for book in books
        ]
        markup = InlineKeyboardMarkup(inline_keyboard=buttons)

        await message.answer("🗑 O‘chirmoqchi bo‘lgan kitobni tanlang:", reply_markup=markup)

    # 🔘 Inline tugma bosilganda (kitobni o‘chirish)
    @router.callback_query(F.data.startswith("del_"))
    async def confirm_delete_book(callback: types.CallbackQuery):
        book_id = int(callback.data.split("_")[1])

        # Kitobni bazadan olish
        books = db.get_all_books()
        book = next((b for b in books if b[0] == book_id), None)

        if not book:
            await callback.answer("❌ Kitob topilmadi!", show_alert=True)
            return

        # Tasdiqlash tugmalari
        confirm_markup = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(text="✅ Ha, o‘chir", callback_data=f"yesdel_{book_id}"),
                    InlineKeyboardButton(text="❌ Yo‘q", callback_data="cancel_delete")
                ]
            ]
        )

        await callback.message.edit_text(
            f"📘 {book[1]}\n👤 {book[2]}\n\nO‘chirishni tasdiqlaysizmi?",
            reply_markup=confirm_markup
        )

    # ✅ Ha bosilganda
    @router.callback_query(F.data.startswith("yesdel_"))
    async def delete_confirmed(callback: types.CallbackQuery):
        book_id = int(callback.data.split("_")[1])
        books = db.get_all_books()
        book = next((b for b in books if b[0] == book_id), None)

        if not book:
            await callback.answer("❌ Kitob topilmadi!", show_alert=True)
            return

        db.delete_book(book_id)
        await callback.message.edit_text(f"✅ \"{book[1]}\" nomli kitob o‘chirildi.")
        await callback.answer("Kitob o‘chirildi ✅")

    # ❌ Bekor qilish
    @router.callback_query(F.data == "cancel_delete")
    async def cancel_delete(callback: types.CallbackQuery):
        await callback.message.edit_text("❌ O‘chirish bekor qilindi.")
        await callback.answer("Bekor qilindi.")
    
        
# 📦 Buyurtmalar (faqat kutilmoqdalar)
    @router.message(F.text == "📦 Buyurtmalar")
    async def show_orders(message: types.Message, state: FSMContext):
        await state.clear()
        orders = db.get_all_orders()
        
        if not orders:
            await message.answer("📦 Hozircha buyurtmalar yo‘q.")
            return
        
        # Faqat “Kutilmoqda” holatdagi buyurtmalarni olish
        pending_orders = [o for o in orders if o[3].lower() == "kutilmoqda"]

        if not pending_orders:
            await message.answer("✅ Sizda hali yangi buyurtma kelib tushmagan.")
            return

        # 🔢 Buyurtmalar sonini chiqaramiz
        await message.answer(f"📦 Jami kutilayotgan buyurtmalar soni: <b>{len(pending_orders)}</b>", parse_mode="HTML")

        for order in pending_orders:
            order_id, user_id, book_id, status, date = order

            user = db.get_user_by_id(user_id)
            book = db.get_book_by_id(book_id)

            if not book:
                await message.answer(f"⚠️ Buyurtma #{order_id} bilan bog‘liq kitob topilmadi.")
                continue
            if not user:
                await message.answer(f"⚠️ Buyurtma #{order_id} bilan bog‘liq foydalanuvchi topilmadi.")
                continue

            caption = (
                f"📦 <b>Buyurtma №{order_id}</b>\n"
                f"📘 <b>{book[1]}</b>\n"
                f"👤 <b>{book[2]}</b>\n"
                f"📱 Foydalanuvchi: {user[2] or 'Ism yo‘q'}\n"
                f"☎️ Tel: {user[3] or 'Telefon yo‘q'}\n"
                f"📅 Sana: {date}\n"
                f"📦 Holat: <i>{status}</i>"
            )

            markup = InlineKeyboardMarkup(
                inline_keyboard=[
                    [
                        InlineKeyboardButton(text="✅ Tasdiqlash", callback_data=f"confirm_{order_id}"),
                        InlineKeyboardButton(text="❌ Rad etish", callback_data=f"reject_{order_id}")
                    ]
                ]
            )

            await message.answer(caption, reply_markup=markup, parse_mode="HTML")


    # ✅ Tasdiqlash
    @router.callback_query(F.data.startswith("confirm_"))
    async def approve_order(callback: types.CallbackQuery, bot: Bot):
        order_id = int(callback.data.split("_")[1])

        order = db.get_order_by_id(order_id)
        if not order:
            await callback.answer("Buyurtma topilmadi!", show_alert=True)
            return

        user_id = order[1]
        book_id = order[2]
        user = db.get_user_by_id(user_id)
        book = db.get_book_by_id(book_id)

        db.update_order_status(order_id, "Tasdiqlandi")

        await callback.message.edit_text("✅ Buyurtma tasdiqlandi.")
        await callback.answer("Tasdiqlandi ✅")

        # 👤 Userga xabar — kitob nomi bilan
        if user and book:
            try:
                await bot.send_message(
                    chat_id=user[1],
                    text=(
                        f"🎉 *Tabriklaymiz!*\n\n"
                        f"📘 Siz bron qilgan kitob *'{book[1]}'* bazadan topildi ✅\n"
                        f"Endi bemalol buyurtma berishingiz mumkin 😍\n\n"
                        f"➡️ '📚 Mening buyurtmalarim' bo‘limiga o‘ting va davom eting."
                    ),
                    parse_mode="Markdown"
                )
            except Exception as e:
                print(f"⚠️ Userga xabar yuborilmadi: {e}")


    # ❌ Rad etish
    @router.callback_query(F.data.startswith("reject_"))
    async def reject_order(callback: types.CallbackQuery, bot: Bot):
        order_id = int(callback.data.split("_")[1])

        order = db.get_order_by_id(order_id)
        if not order:
            await callback.answer("Buyurtma topilmadi!", show_alert=True)
            return

        user_id = order[1]
        book_id = order[2]
        user = db.get_user_by_id(user_id)
        book = db.get_book_by_id(book_id)

        db.delete_order(order_id)

        await callback.message.edit_text("❌ Buyurtma rad etildi va bazadan o‘chirildi.")
        await callback.answer("Buyurtma o‘chirildi ❌")

        # 👤 Userga xabar — kitob nomi bilan
        if user and book:
            try:
                await bot.send_message(
                    chat_id=user[1],
                    text=(
                        f"😔 *Uzr!* Siz bron qilgan *'{book[1]}'* kitobdan qolmabdi.\n\n"
                        f"📚 Iltimos, boshqa kitobni tanlab buyurtma qilib ko‘ring.\n"
                        f"Yangi kitoblar doim qo‘shilib turadi 😉"
                    ),
                    parse_mode="Markdown"
                )
            except Exception as e:
                print(f"⚠️ Userga xabar yuborilmadi: {e}")


    # 🔹 E’lon yuborish tugmasi bosilganda
    @router.message(F.from_user.id.in_(ADMINS) & (F.text == "📢 E’lon yuborish"))
    async def start_announcement(message: types.Message, state: FSMContext):
        await message.answer(
            "✍️ E’lon yubormoqchi bo‘lgan **matn** yoki **rasm bilan caption** ni yuboring:",
            parse_mode="Markdown"
        )
        await state.set_state(AnnouncementState.waiting_for_content)


    # 🔹 E’lon (matn yoki rasm)ni qabul qilish va tarqatish
    @router.message(AnnouncementState.waiting_for_content)
    async def send_announcement(message: types.Message, bot, state: FSMContext):
        db = Database()
        users = db.get_all_users()

        success = 0
        failed = 0

        # Foydalanuvchilarga yuborish
        for user in users:
            telegram_id = user[1]  # id emas, telegram_id ustuni
            try:
                # Agar foydalanuvchi rasm yuborgan bo‘lsa
                if message.photo:
                    await bot.send_photo(
                        telegram_id,
                        photo=message.photo[-1].file_id,
                        caption=message.caption or "",
                        parse_mode="HTML"
                    )
                # Agar matn yuborgan bo‘lsa
                elif message.text:
                    await bot.send_message(
                        telegram_id,
                        f"📢 <b>E’lon:</b>\n\n{message.text}",
                        parse_mode="HTML"
                    )
                success += 1
            except Exception:
                failed += 1
                continue

        await message.answer(
            f"✅ E’lon {success} ta foydalanuvchiga yuborildi.\n"
            f"❌ {failed} ta foydalanuvchiga yuborilmadi (bloklagan yoki o‘chirilgan).",
            reply_markup=admin_panel
        )

        await state.clear()


    @router.message(F.from_user.id.in_(ADMINS) & (F.text == "👥 Foydalanuvchilar"))
    async def show_users(message: types.Message):
        users = db.get_all_users()

        if not users:
            await message.answer("👥 Hozircha foydalanuvchilar mavjud emas.")
            return

        user_pages[message.from_user.id] = 0  # 0-sahifadan boshlaymiz
        await send_user_page(message, users, 0)


    # 🔹 Sahifani yuborish funksiyasi
    async def send_user_page(message, users, page: int):
        start = page * 10
        end = start + 10
        total_pages = (len(users) - 1) // 10 + 1

        # 💬 Matn tayyorlash
        text = f"👥 <b>Foydalanuvchilar ro‘yxati</b>\n\n"
        for u in users[start:end]:
            text += (
                f"🆔 <b>{u[1]}</b>\n"
                f"👤 {u[2] or 'Noma’lum'}\n"
                f"📱 +{u[3] or 'Telefon yo‘q'}\n"
                f"──────────────\n"
            )

        text += f"\n📄 Sahifa: {page + 1}/{total_pages}"

        # 🔘 Tugmalar
        buttons = []
        if page > 0:
            buttons.append(InlineKeyboardButton("⬅️ Oldingi", callback_data=f"prev_users"))
        if end < len(users):
            buttons.append(InlineKeyboardButton("➡️ Keyingi", callback_data=f"next_users"))

        markup = InlineKeyboardMarkup(inline_keyboard=[buttons] if buttons else [])

        await message.answer(text, parse_mode="HTML", reply_markup=markup)


    # 🔹 Callbacklar (pagination)
    @router.callback_query(F.data.in_(["next_users", "prev_users"]))
    async def paginate_users(callback: types.CallbackQuery):
        user_id = callback.from_user.id
        users = db.get_all_users()

        if not users:
            await callback.answer("Foydalanuvchilar topilmadi.")
            return

        current_page = user_pages.get(user_id, 0)

        if callback.data == "next_users":
            current_page += 1
        elif callback.data == "prev_users":
            current_page -= 1

        current_page = max(0, min(current_page, (len(users) - 1) // 10))
        user_pages[user_id] = current_page

        # Matnni yangilaymiz
        start = current_page * 10
        end = start + 10
        total_pages = (len(users) - 1) // 10 + 1

        text = f"👥 <b>Foydalanuvchilar ro‘yxati</b>\n\n"
        for u in users[start:end]:
            text += (
                f"🆔 <b>{u[1]}</b>\n"
                f"👤 {u[2] or 'Noma’lum'}\n"
                f"📱 {u[3] or 'Telefon yo‘q'}\n"
                f"──────────────\n"
            )

        text += f"\n📄 Sahifa: {current_page + 1}/{total_pages}"

        # 🔘 Tugmalar
        buttons = []
        if current_page > 0:
            buttons.append(InlineKeyboardButton("⬅️ Oldingi", callback_data=f"prev_users"))
        if end < len(users):
            buttons.append(InlineKeyboardButton("➡️ Keyingi", callback_data=f"next_users"))

        markup = InlineKeyboardMarkup(inline_keyboard=[buttons] if buttons else [])

        # 🔄 Xabarni yangilash
        await callback.message.edit_text(text, parse_mode="HTML", reply_markup=markup)
        await callback.answer()

