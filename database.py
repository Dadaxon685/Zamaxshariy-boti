import sqlite3
import os

class Database:
    def __init__(self, path_to_db="database.db"):
        base_dir = os.path.dirname(os.path.abspath(__file__))
        self.path_to_db = os.path.join(base_dir, path_to_db)
        self.create_tables()
        self.ensure_columns()

    def connect(self):
        return sqlite3.connect(self.path_to_db)

    def create_tables(self):
        with self.connect() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    telegram_id INTEGER UNIQUE,
                    full_name TEXT,
                    phone TEXT,
                    is_admin INTEGER DEFAULT 0
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS books (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT,
                    author TEXT,
                    image_path TEXT
                )
            """)
            conn.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                book_id INTEGER,
                status TEXT,
                created_at TEXT DEFAULT (datetime('now', 'localtime')),
                FOREIGN KEY(user_id) REFERENCES users(id),
                FOREIGN KEY(book_id) REFERENCES books(id)
            )
            """)


    def ensure_columns(self):
        with self.connect() as conn:
            columns = conn.execute("PRAGMA table_info(books)").fetchall()
            if "image_path" not in [col[1] for col in columns]:
                conn.execute("ALTER TABLE books ADD COLUMN image_path TEXT;")

    # 👤 Foydalanuvchilar
    def add_user(self, telegram_id):
        with self.connect() as conn:
            conn.execute("INSERT OR IGNORE INTO users (telegram_id) VALUES (?)", (telegram_id,))

    def update_full_name(self, telegram_id, full_name):
        with self.connect() as conn:
            conn.execute("UPDATE users SET full_name = ? WHERE telegram_id = ?", (full_name, telegram_id))

    def update_phone(self, telegram_id, phone):
        with self.connect() as conn:
            conn.execute("UPDATE users SET phone = ? WHERE telegram_id = ?", (phone, telegram_id))

    def get_user(self, telegram_id):
        with self.connect() as conn:
            return conn.execute("SELECT * FROM users WHERE telegram_id = ?", (telegram_id,)).fetchone()

    def get_user_by_id(self, user_id):
        with self.connect() as conn:
            return conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()

    def get_all_users(self):
        with self.connect() as conn:
            return conn.execute("SELECT * FROM users").fetchall()

    def make_admin(self, telegram_id):
        with self.connect() as conn:
            conn.execute("UPDATE users SET is_admin = 1 WHERE telegram_id = ?", (telegram_id,))

    # 📚 Kitoblar
    def add_book(self, title, author, image_path):
        with self.connect() as conn:
            conn.execute("INSERT INTO books (title, author, image_path) VALUES (?, ?, ?)", (title, author, image_path))

    def delete_book(self, book_id):
        with self.connect() as conn:
            conn.execute("DELETE FROM books WHERE id = ?", (book_id,))

    def search_book(self, title):
        with self.connect() as conn:
            return conn.execute("SELECT * FROM books WHERE title LIKE ?", (f"%{title}%",)).fetchall()

    def get_all_books(self):
        with self.connect() as conn:
            cursor = conn.execute("SELECT id, title, author, image_path FROM books")
            return cursor.fetchall()

    def get_book_by_id(self, book_id):
        with self.connect() as conn:
            return conn.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()

    # 🧾 Buyurtmalar
    def add_order(self, user_id, book_id):
        with self.connect() as conn:
            cursor = conn.cursor()

            # 🔎 Foydalanuvchi shu kitobni allaqachon bron qilganmi?
            cursor.execute(
                "SELECT id FROM orders WHERE user_id = ? AND book_id = ?",
                (user_id, book_id)
            )
            exists = cursor.fetchone()
            if exists:
                return False  # allaqachon mavjud

            # 🕒 Vaqtni avtomatik yozish uchun datetime qo‘shamiz
            cursor.execute("""
                INSERT INTO orders (user_id, book_id, status, created_at)
                VALUES (?, ?, 'Kutilmoqda', datetime('now', 'localtime'))
            """, (user_id, book_id))

            conn.commit()
            return True



    def get_user_orders(self, user_id):
        with self.connect() as conn:
            return conn.execute("""
                SELECT o.id, b.title, o.status
                FROM orders o
                JOIN books b ON o.book_id = b.id
                WHERE o.user_id = ?
            """, (user_id,)).fetchall()

    def get_all_orders(self):
        with self.connect() as conn:
            return conn.execute("SELECT * FROM orders").fetchall()
    def update_order_status(self, order_id, new_status):
        with self.connect() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE orders SET status = ? WHERE id = ?",
                (new_status, order_id)
            )
            conn.commit()
    def update_order_status1(self, order_id: int, new_status: str):
        with self.connect() as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE orders SET status = ? WHERE id = ?", (new_status, order_id))
            conn.commit()

    def delete_order(self, order_id: int):
        with self.connect() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM orders WHERE id = ?", (order_id,))
            conn.commit()

        # ✅ Foydalanuvchining barcha buyurtmalarini olish
    def get_user_orderss(self, telegram_id):
        with self.connect() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT 
                    o.id,
                    b.title,
                    o.status
                FROM orders o
                JOIN users u ON o.user_id = u.id
                JOIN books b ON o.book_id = b.id
                WHERE u.telegram_id = ?
                ORDER BY o.id DESC
            """, (telegram_id,))
            return cursor.fetchall()

    def delete_user_orders(self, telegram_id):
        query = """
        DELETE FROM orders
        WHERE user_id = (SELECT id FROM users WHERE telegram_id = ?)
        """
        with self.connect() as conn:
            conn.execute(query, (telegram_id,))
            conn.commit()
    # Database klassiga qo'shish
    def get_order_by_id(self, order_id: int):
        with self.connect() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM orders WHERE id = ?", (order_id,))
            return cursor.fetchone()
    def delete_all_orders(self, telegram_id: int):
        with self.connect() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                DELETE FROM orders
                WHERE user_id = (
                    SELECT id FROM users WHERE telegram_id = ?
                )
            """, (telegram_id,))
            conn.commit()
            print("🗑", cursor.rowcount, "ta buyurtma o‘chirildi")
    def remove_from_cart(self, telegram_id, book_id):
        with self.connect() as conn:
            conn.execute("""
                DELETE FROM orders
                WHERE user_id = (SELECT id FROM users WHERE telegram_id = ?)
                AND book_id = ?
            """, (telegram_id, book_id))

def get_orders_by_user(user_id):
    conn = sqlite3.connect("database.db")
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, book_name, status, created_at FROM orders WHERE user_id = ?
    """, (user_id,))
    orders = cursor.fetchall()
    conn.close()
    return orders

# def ensure_columns(self):
#     with self.connect() as conn:
#         # 📚 books jadvalidagi image_path ustuni bor-yo‘qligini tekshirish
#         columns = conn.execute("PRAGMA table_info(books)").fetchall()
#         if "image_path" not in [col[1] for col in columns]:
#             conn.execute("ALTER TABLE books ADD COLUMN image_path TEXT;")

#         # 🧾 orders jadvalidagi date ustuni bor-yo‘qligini tekshirish
#         order_columns = conn.execute("PRAGMA table_info(orders)").fetchall()
#         if "date" not in [col[1] for col in order_columns]:
#             conn.execute("ALTER TABLE orders ADD COLUMN date TIMESTAMP DEFAULT CURRENT_TIMESTAMP;")


# import sqlite3

# conn = sqlite3.connect("database.db")
# cursor = conn.cursor()

# cursor.execute("ALTER TABLE orders ADD COLUMN created_at TEXT;")
# cursor.execute("UPDATE orders SET created_at = datetime('now', 'localtime') WHERE created_at IS NULL;")

# conn.commit()
# conn.close()

# print("✅ created_at ustuni muvaffaqiyatli qo‘shildi.")
