"""Обмен данными CSV с предварительным просмотром, проверкой и импортом всех записей в одной транзакции."""

# Зависимости модуля: подключаем стандартные инструменты, компоненты Qt и используемые части
# проекта.
import csv
from dataclasses import dataclass
from pathlib import Path

from .domain import ProductInput, ValidationError, quantity_text, scaled
from .operations import InventoryService
from .storage import Database

# Формат обмена: задаём поля CSV, используемые при чтении, проверке и выгрузке каталога.
CSV_FIELDS = (
    "sku",
    "name",
    "category",
    "supplier",
    "unit",
    "price",
    "quantity",
    "minimum",
    "location",
    "notes",
)


@dataclass
class ImportRow:
    number: int
    source: dict
    product: ProductInput | None
    quantity_milli: int
    error: str = ""
    duplicate: bool = False

    # Готовность строки импорта: проверяем наличие данных товара и отсутствие ошибки.
    @property
    def ready(self):
        return (
            self.product is not None and not self.error and not self.duplicate
        )


class CsvService:
    # Подготовка службы: сохраняем зависимости и настраиваем ресурсы для дальнейших операций.
    def __init__(self, database: Database):
        self.db = database
        self.inventory = InventoryService(database)

    # Читаем CSV и готовим результаты проверки строк до записи в базу.
    def preview(self, path: Path) -> list[ImportRow]:
        if path.stat().st_size > 10_000_000:
            raise ValidationError("Файл слишком большой. Предел — 10 МБ.")
        # Открываем контекст `path.open(encoding='utf-8-sig', newline='') → `stream``; завершение и
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream, delimiter=";")
            fields = reader.fieldnames or []
            if not {"sku", "name"}.issubset(fields):
                raise ValidationError(
                    "Нужен CSV UTF-8 с разделителем ; и столбцами sku, name."
                )
            source_rows = []
            for row in reader:
                source_rows.append(row)
                if len(source_rows) > 10000:
                    raise ValidationError(
                        "За один импорт допускается до 10 000 строк."
                    )
        known = {row["sku"].casefold() for row in self.db.products(True)}
        seen = set()
        result = []
        for number, source in enumerate(source_rows, start=2):
            entry = ImportRow(number, source, None, 0)
            try:
                values = dict(source)
                values["price"] = values.get("price") or "0"
                values["minimum"] = values.get("minimum") or "0"
                values["unit"] = values.get("unit") or "шт."
                entry.product = ProductInput.parse(values)
                entry.quantity_milli = scaled(
                    source.get("quantity") or 0, 1000, "Начальный остаток"
                )
                sku = entry.product.sku.casefold()
                entry.duplicate = sku in known or sku in seen
                if not entry.duplicate:
                    seen.add(sku)
            except (ValidationError, TypeError) as error:
                entry.error = str(error)
            result.append(entry)
        return result

    # Связи при импорте: находим запись справочника по имени или создаём недостающую.
    @staticmethod
    def _resolve_reference(connection, table, name):
        name = (name or "").strip()
        if not name or name in ("Без категории", "Не указан"):
            return None
        if len(name) > 160:
            raise ValidationError(
                "Слишком длинное название справочника в CSV."
            )
        row = connection.execute(
            f"SELECT id FROM {table} WHERE name=?", (name,)
        ).fetchone()
        if row:
            return row["id"]
        cursor = connection.execute(
            f"INSERT INTO {table}(name) VALUES (?)", (name,)
        )
        return cursor.lastrowid

    # Сохранение импорта: записываем подготовленные товары и справочники в одной транзакции.
    def commit(self, rows: list[ImportRow]) -> int:
        ready = [row for row in rows if row.ready]
        if not ready:
            raise ValidationError("Нет новых корректных строк для импорта.")
        with self.db.transaction() as connection:
            for entry in ready:
                product = entry.product
                category_id = self._resolve_reference(
                    connection, "categories", entry.source.get("category")
                )
                supplier_id = self._resolve_reference(
                    connection, "suppliers", entry.source.get("supplier")
                )
                values = list(product.sql_values())
                values[2:4] = [category_id, supplier_id]
                cursor = connection.execute(
                    "INSERT INTO "
                    "products(sku,name,category_id,supplier_id,unit,"
                    "price_cents,minimum_milli,location,notes) "
                    "VALUES (?,?,?,?,?,?,?,?,?)",
                    values,
                )
                product_id = cursor.lastrowid
                if entry.quantity_milli:
                    self.inventory._insert(
                        connection,
                        product_id,
                        "IN",
                        entry.quantity_milli,
                        "Импорт CSV",
                        "Начальный остаток",
                        self.inventory.timestamp(),
                    )
                self.db.log(
                    connection,
                    "Импорт CSV",
                    "products",
                    product_id,
                    product.sku,
                )
        return len(ready)

    # Записываем выбранные карточки товаров в CSV.
    @staticmethod
    def export_catalog(path: Path, rows: list[dict]) -> int:
        # Открываем контекст `path.open('w', encoding='utf-8-sig', newline='') → `stream``;
        with path.open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(
                stream, fieldnames=CSV_FIELDS, delimiter=";"
            )
            writer.writeheader()
            for row in rows:
                writer.writerow(
                    {
                        "sku": row["sku"],
                        "name": row["name"],
                        "category": row["category"],
                        "supplier": row["supplier"],
                        "unit": row["unit"],
                        "price": f"{row['price_cents'] / 100:.2f}",
                        "quantity": quantity_text(row["stock_milli"]),
                        "minimum": quantity_text(row["minimum_milli"]),
                        "location": row["location"],
                        "notes": row["notes"],
                    }
                )
        return len(rows)

    # Создаём CSV с заголовками и примерами полей для импорта.
    @staticmethod
    def write_template(path: Path):
        # Открываем контекст `path.open('w', encoding='utf-8-sig', newline='') → `stream``;
        with path.open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(
                stream, fieldnames=CSV_FIELDS, delimiter=";"
            )
            writer.writeheader()
            writer.writerow(
                {
                    "sku": "BOX-001",
                    "name": "Коробка картонная",
                    "category": "Упаковка",
                    "supplier": "Поставщик",
                    "unit": "шт.",
                    "price": "45.00",
                    "quantity": "100",
                    "minimum": "20",
                    "location": "A-01",
                    "notes": "Пример",
                }
            )


# Читаем текстовый файл с обработкой поддерживаемых кодировок.
def read_text(path: Path) -> str:
    if path.stat().st_size > 5_000_000:
        raise ValidationError("Текстовый файл больше 5 МБ.")
    try:
        return path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        return path.read_text(encoding="cp1251")


# Сохраняем переданный текст в файл.
def write_text(path: Path, text: str):
    path.write_text(text, encoding="utf-8")
