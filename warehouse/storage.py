"""Работа с SQLite с явными транзакциями и внешними ключами."""

# Зависимости модуля: подключаем стандартные инструменты, компоненты Qt и используемые части
# проекта.
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from .domain import ProductInput, ValidationError, reference_values, required

# Структура SQLite: создаём справочники, товары, движения, аудит и настройки.
# Представление catalog соединяет записи и рассчитывает остатки как сумму движений товара.
SCHEMA = """
CREATE TABLE IF NOT EXISTS categories (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE,
    notes TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS suppliers (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE,
    phone TEXT NOT NULL DEFAULT '', email TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY, sku TEXT NOT NULL UNIQUE COLLATE NOCASE,
    name TEXT NOT NULL, category_id INTEGER REFERENCES categories(id),
    supplier_id INTEGER REFERENCES suppliers(id), unit TEXT NOT NULL,
    price_cents INTEGER NOT NULL CHECK(price_cents>=0),
    minimum_milli INTEGER NOT NULL DEFAULT 0 CHECK(minimum_milli>=0),
    location TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT '',
    active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)),
    created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE TABLE IF NOT EXISTS movements (
    id INTEGER PRIMARY KEY,
    product_id INTEGER NOT NULL REFERENCES products(id),
    kind TEXT NOT NULL CHECK(kind IN
        ('IN','OUT','ADJUST_IN','ADJUST_OUT','REVERSAL')),
    delta_milli INTEGER NOT NULL CHECK(delta_milli<>0),
    price_cents INTEGER NOT NULL CHECK(price_cents>=0),
    document TEXT NOT NULL DEFAULT '', note TEXT NOT NULL DEFAULT '',
    occurred_at TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    reverses_id INTEGER UNIQUE REFERENCES movements(id)
);
CREATE TABLE IF NOT EXISTS audits (
    id INTEGER PRIMARY KEY,
    occurred_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    action TEXT NOT NULL, entity TEXT NOT NULL, entity_id INTEGER,
    details TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY, value TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_movement_product ON movements(product_id);
CREATE INDEX IF NOT EXISTS idx_movement_date ON movements(occurred_at);
CREATE VIEW IF NOT EXISTS catalog AS
SELECT p.*, COALESCE(c.name,'Без категории') AS category,
    COALESCE(s.name,'Не указан') AS supplier,
    COALESCE(SUM(m.delta_milli),0) AS stock_milli
FROM products p
LEFT JOIN categories c ON c.id=p.category_id
LEFT JOIN suppliers s ON s.id=p.supplier_id
LEFT JOIN movements m ON m.product_id=p.id
GROUP BY p.id;
"""


class Database:
    """Connections are short-lived so files can be backed up safely."""

    # Инициализация базы: создаём папку и недостающие таблицы SQLite, сохраняя существующие
    # данные.
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as connection:
            connection.executescript(SCHEMA)
            connection.commit()

    # Открываем соединение SQLite с доступом к полям по именам и контролем внешних ключей.
    @contextmanager
    def connect(self):
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        try:
            yield connection
        finally:
            connection.close()

    # Подтверждаем все изменения при успехе и откатываем их при ошибке.
    @contextmanager
    def transaction(self):
        with self.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                yield connection
                connection.commit()
            except sqlite3.IntegrityError as error:
                connection.rollback()
                message = str(error)
                if "UNIQUE" in message:
                    message = "Такой артикул или название уже существует."
                elif "FOREIGN KEY" in message:
                    message = (
                        "Запись связана с другими данными. "
                        "Сначала измените связи."
                    )
                else:
                    message = "Данные не соответствуют ограничениям базы."
                raise ValidationError(message) from error
            except Exception:
                connection.rollback()
                raise

    # Чтение списка: выполняем SQL с параметрами и возвращаем записи как словари.
    def query(self, sql: str, parameters: tuple = ()) -> list[dict]:
        with self.connect() as connection:
            return [dict(row) for row in connection.execute(sql, parameters)]

    # Чтение одной записи: получаем первый результат запроса или отсутствие записи.
    def one(self, sql: str, parameters: tuple = ()) -> dict | None:
        rows = self.query(sql, parameters)
        return rows[0] if rows else None

    # Аудит: добавляем запись о выполненном действии в текущей транзакции.
    @staticmethod
    def log(connection, action, entity, entity_id, details=""):
        connection.execute(
            "INSERT INTO audits(action,entity,entity_id,details) VALUES "
            "(?,?,?,?)",
            (action, entity, entity_id, details),
        )

    # Чтение настройки: извлекаем JSON-значение из базы или возвращаем значение по умолчанию.
    def setting(self, key: str, default=None):
        row = self.one("SELECT value FROM settings WHERE key=?", (key,))
        if row is None:
            return default
        try:
            return json.loads(row["value"])
        except (TypeError, ValueError):
            return default

    # Запись настройки: преобразуем значение в JSON и сохраняем по ключу.
    def save_setting(self, key: str, value) -> None:
        with self.transaction() as connection:
            connection.execute(
                "INSERT INTO settings(key,value) VALUES (?,?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, json.dumps(value, ensure_ascii=False)),
            )

    # Список справочника: получаем записи категорий или поставщиков.
    def references(self, kind: str) -> list[dict]:
        if kind not in ("categories", "suppliers"):
            raise ValidationError("Неизвестный справочник.")
        field = "category_id" if kind == "categories" else "supplier_id"
        return self.query(
            f"SELECT r.*, (SELECT COUNT(*) FROM products p "
            f"WHERE p.{field}=r.id) AS product_count FROM {kind} r "
            "ORDER BY r.name COLLATE NOCASE"
        )

    # Сохранение справочника: проверяем поля и создаём или обновляем запись.
    def save_reference(self, kind: str, values: dict, record_id=None) -> int:
        parameters = reference_values(kind, values)
        columns = (
            ("name", "notes")
            if kind == "categories"
            else ("name", "phone", "email", "notes")
        )
        with self.transaction() as connection:
            if record_id is None:
                placeholders = ",".join("?" for _ in columns)
                cursor = connection.execute(
                    f"INSERT INTO {kind} ({','.join(columns)}) "
                    f"VALUES ({placeholders})",
                    parameters,
                )
                record_id = cursor.lastrowid
            else:
                assignments = ",".join(f"{column}=?" for column in columns)
                connection.execute(
                    f"UPDATE {kind} SET {assignments} WHERE id=?",
                    parameters + (record_id,),
                )
            self.log(connection, "Сохранение", kind, record_id, parameters[0])
        return int(record_id)

    # Удаление справочника: проверяем ссылки товаров и удаляем свободную запись.
    def delete_reference(self, kind: str, record_id: int) -> None:
        if kind not in ("categories", "suppliers"):
            raise ValidationError("Неизвестный справочник.")
        with self.transaction() as connection:
            connection.execute(f"DELETE FROM {kind} WHERE id=?", (record_id,))
            self.log(connection, "Удаление", kind, record_id)

    # Читаем каталог с остатками; архивные товары включаем только по запросу.
    def products(self, include_archived=False) -> list[dict]:
        suffix = "" if include_archived else "WHERE active=1"
        return self.query(f"SELECT * FROM catalog {suffix} ORDER BY name")

    # Получаем карточку одного товара по идентификатору.
    def product(self, product_id: int) -> dict:
        row = self.one("SELECT * FROM catalog WHERE id=?", (product_id,))
        if row is None:
            raise ValidationError("Товар больше не существует.")
        return row

    # Проверяем поля и создаём новую карточку товара или изменяем существующую.
    def save_product(self, product: ProductInput, product_id=None) -> int:
        with self.transaction() as connection:
            if product_id is None:
                cursor = connection.execute(
                    "INSERT INTO "
                    "products(sku,name,category_id,supplier_id,unit,"
                    "price_cents,minimum_milli,location,notes) "
                    "VALUES (?,?,?,?,?,?,?,?,?)",
                    product.sql_values(),
                )
                product_id = cursor.lastrowid
            else:
                old = connection.execute(
                    "SELECT unit FROM products WHERE id=?", (product_id,)
                ).fetchone()
                if old is None:
                    raise ValidationError("Товар не найден.")
                has_history = connection.execute(
                    "SELECT 1 FROM movements WHERE product_id=? LIMIT 1",
                    (product_id,),
                ).fetchone()
                if has_history and old["unit"] != product.unit:
                    raise ValidationError(
                        "Нельзя менять единицу у товара с историей операций."
                    )
                connection.execute(
                    "UPDATE products SET "
                    "sku=?,name=?,category_id=?,supplier_id=?,"
                    "unit=?,price_cents=?,minimum_milli=?,location=?,notes=? "
                    "WHERE id=?",
                    product.sql_values() + (product_id,),
                )
            self.log(
                connection,
                "Карточка товара",
                "products",
                product_id,
                product.sku,
            )
        return int(product_id)

    # Архив товара: проверяем допустимость и меняем признак активности карточки.
    def archive_product(self, product_id: int, archive=True) -> None:
        with self.transaction() as connection:
            row = connection.execute(
                "SELECT stock_milli FROM catalog WHERE id=?", (product_id,)
            ).fetchone()
            if row is None:
                raise ValidationError("Товар не найден.")
            if archive and row["stock_milli"] != 0:
                raise ValidationError(
                    "В архив можно отправить товар с нулевым остатком."
                )
            connection.execute(
                "UPDATE products SET active=? WHERE id=?",
                (0 if archive else 1, product_id),
            )
            self.log(
                connection,
                "Архив" if archive else "Восстановление",
                "products",
                product_id,
            )

    # Проверяем возможность удаления выбранного товара и удаляем его после подтверждения.
    def delete_product(self, product_id: int) -> None:
        with self.transaction() as connection:
            if connection.execute(
                "SELECT 1 FROM movements WHERE product_id=? LIMIT 1",
                (product_id,),
            ).fetchone():
                raise ValidationError(
                    "У товара есть история. Используйте архив, чтобы "
                    "сохранить учёт."
                )
            connection.execute(
                "DELETE FROM products WHERE id=?", (product_id,)
            )
            self.log(connection, "Удаление", "products", product_id)

    # Последние действия: читаем ограниченное число записей журнала.
    def audits(self, limit=1000) -> list[dict]:
        return self.query(
            "SELECT * FROM audits ORDER BY id DESC LIMIT ?", (limit,)
        )

    # Резервная копия: сохраняем содержимое базы в отдельный файл SQLite.
    def backup(self, destination: Path) -> None:
        if destination.resolve() == self.path.resolve():
            raise ValidationError("Выберите другой файл для резервной копии.")
        with self.connect() as source:
            target = sqlite3.connect(destination)
            try:
                source.backup(target)
            finally:
                target.close()

    # Диагностика SQLite: проверяем целостность, связи таблиц и отрицательные остатки.
    def health(self) -> dict:
        with self.connect() as connection:
            integrity = connection.execute(
                "PRAGMA integrity_check"
            ).fetchone()[0]
            foreign_keys = connection.execute(
                "PRAGMA foreign_key_check"
            ).fetchall()
            negatives = connection.execute(
                "SELECT COUNT(*) FROM catalog WHERE stock_milli<0"
            ).fetchone()[0]
        return {
            "integrity": integrity,
            "foreign_key_errors": len(foreign_keys),
            "negative_balances": negatives,
        }

    # Название склада: проверяем и сохраняем новое название в настройках.
    def rename_warehouse(self, name: str) -> None:
        self.save_setting(
            "warehouse_name", required(name, "Название склада", 100)
        )
