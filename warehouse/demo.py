"""Необязательные учебные данные склада, добавляемые только в пустой каталог товаров."""

# Зависимости модуля: подключаем стандартные инструменты, компоненты Qt и используемые части
# проекта.
from datetime import datetime, timedelta

from .domain import ValidationError
from .operations import InventoryService

# Общие параметры модуля: задаём данные и обозначения для последующих операций.
DEMO_PRODUCTS = [
    (
        "PK-001",
        "Коробка 40 × 30 × 20",
        "Упаковка",
        "шт.",
        4500,
        30000,
        180000,
        158000,
        "A / 01",
    ),
    (
        "PK-002",
        "Стрейч-плёнка 500 мм",
        "Упаковка",
        "шт.",
        36000,
        10000,
        48000,
        13000,
        "A / 02",
    ),
    (
        "PK-003",
        "Скотч прозрачный 48 мм",
        "Упаковка",
        "шт.",
        9500,
        20000,
        120000,
        105000,
        "A / 03",
    ),
    (
        "PK-004",
        "Бумага крафт",
        "Упаковка",
        "кг",
        12500,
        15000,
        60000,
        18000,
        "A / 04",
    ),
    (
        "IN-001",
        "Нож упаковочный",
        "Инструменты",
        "шт.",
        28000,
        5000,
        24000,
        16000,
        "B / 01",
    ),
    (
        "IN-002",
        "Рулетка 5 м",
        "Инструменты",
        "шт.",
        42000,
        3000,
        16000,
        14000,
        "B / 02",
    ),
    (
        "IN-003",
        "Диспенсер для скотча",
        "Инструменты",
        "шт.",
        85000,
        2000,
        10000,
        3000,
        "B / 03",
    ),
    (
        "SZ-001",
        "Перчатки рабочие",
        "Снабжение",
        "упак.",
        65000,
        8000,
        30000,
        11000,
        "C / 01",
    ),
    (
        "SZ-002",
        "Этикетки 58 × 40",
        "Снабжение",
        "упак.",
        21000,
        5000,
        28000,
        25000,
        "C / 02",
    ),
    (
        "SZ-003",
        "Маркер перманентный",
        "Снабжение",
        "шт.",
        7500,
        10000,
        50000,
        12000,
        "C / 03",
    ),
    (
        "OB-001",
        "Контейнер пластиковый 45 л",
        "Оборудование",
        "шт.",
        125000,
        4000,
        20000,
        6000,
        "D / 01",
    ),
    (
        "OB-002",
        "Весы складские",
        "Оборудование",
        "шт.",
        580000,
        1000,
        4000,
        2000,
        "D / 02",
    ),
]


# Учебный склад: добавляем примерные товары и историю движений только в пустой каталог.
def seed_demo(database):
    inventory = InventoryService(database)
    with database.transaction() as connection:
        if connection.execute("SELECT COUNT(*) FROM products").fetchone()[0]:
            raise ValidationError(
                "Пример можно загрузить только в пустой каталог."
            )
        categories = {}
        for category in (
            "Упаковка",
            "Инструменты",
            "Снабжение",
            "Оборудование",
        ):
            connection.execute(
                "INSERT OR IGNORE INTO categories(name) VALUES (?)",
                (category,),
            )
            categories[category] = connection.execute(
                "SELECT id FROM categories WHERE name=?", (category,)
            ).fetchone()[0]
        for name, phone in (
            ("УпакПоставка (пример)", "+7 000 000-00-01"),
            ("СкладСервис (пример)", "+7 000 000-00-02"),
        ):
            connection.execute(
                "INSERT OR IGNORE INTO suppliers(name,phone,notes) VALUES "
                "(?,?,?)",
                (name, phone, "Учебные демонстрационные данные"),
            )
        suppliers = [
            row[0]
            for row in connection.execute(
                "SELECT id FROM suppliers ORDER BY id LIMIT 2"
            )
        ]
        now = datetime.now()
        for index, item in enumerate(DEMO_PRODUCTS):
            (
                sku,
                name,
                category,
                unit,
                price,
                minimum,
                incoming,
                outgoing,
                location,
            ) = item
            cursor = connection.execute(
                "INSERT INTO products(sku,name,category_id,supplier_id,unit,"
                "price_cents,minimum_milli,location,notes) VALUES "
                "(?,?,?,?,?,?,?,?,?)",
                (
                    sku,
                    name,
                    categories[category],
                    suppliers[index % len(suppliers)],
                    unit,
                    price,
                    minimum,
                    location,
                    "Учебный пример. Можно изменить или удалить после "
                    "очистки истории.",
                ),
            )
            product_id = cursor.lastrowid
            first_date = (now - timedelta(days=13 - index)).isoformat(
                sep=" ", timespec="seconds"
            )
            second_date = (now - timedelta(days=(11 - index) // 2)).isoformat(
                sep=" ", timespec="seconds"
            )
            inventory._insert(
                connection,
                product_id,
                "IN",
                incoming,
                f"ПР-{index + 1:03d}",
                "Демонстрационный приход",
                first_date,
            )
            inventory._insert(
                connection,
                product_id,
                "OUT",
                -outgoing,
                f"РС-{index + 1:03d}",
                "Демонстрационный расход",
                second_date,
            )
        database.log(
            connection,
            "Демонстрационные данные",
            "catalog",
            None,
            "12 товаров",
        )
    return len(DEMO_PRODUCTS)
