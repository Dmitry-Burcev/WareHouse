"""Складские операции, корректировки остатков и отмена операций (только проверка)."""

# Зависимости модуля: подключаем стандартные инструменты, компоненты Qt и используемые части
# проекта.
from datetime import datetime

from .domain import (
    ValidationError,
    movement_delta,
    optional,
    quantity_text,
    scaled,
)
from .storage import Database


class InventoryService:
    # Подготовка службы: сохраняем зависимости и настраиваем ресурсы для дальнейших операций.
    def __init__(self, database: Database):
        self.db = database

    # Дата операции: приводим значение к единому формату и проверяем допустимость даты.
    @staticmethod
    def timestamp(value=None) -> str:
        if value is None:
            return datetime.now().isoformat(sep=" ", timespec="seconds")
        try:
            result = datetime.fromisoformat(str(value))
        except ValueError as error:
            raise ValidationError("Некорректная дата операции.") from error
        if result > datetime.now():
            raise ValidationError("Дата операции не может быть в будущем.")
        return result.isoformat(sep=" ", timespec="seconds")

    # Проверяем доступность товара и остаток, затем добавляем движение в базу.
    def _insert(
        self,
        connection,
        product_id,
        kind,
        delta,
        document,
        note,
        date,
        reverses=None,
        price_cents=None,
    ):
        product = connection.execute(
            "SELECT * FROM catalog WHERE id=?", (product_id,)
        ).fetchone()
        if product is None or not product["active"]:
            raise ValidationError("Товар не найден или находится в архиве.")
        if product["stock_milli"] + delta < 0:
            available = quantity_text(product["stock_milli"])
            raise ValidationError(
                f"Недостаточно товара «{product['name']}». "
                f"Остаток: {available}."
            )
        cursor = connection.execute(
            "INSERT INTO movements(product_id,kind,delta_milli,price_cents,"
            "document,note,occurred_at,reverses_id) VALUES (?,?,?,?,?,?,?,?)",
            (
                product_id,
                kind,
                delta,
                product["price_cents"] if price_cents is None else price_cents,
                document,
                note,
                date,
                reverses,
            ),
        )
        self.db.log(
            connection,
            "Движение товара",
            "movements",
            cursor.lastrowid,
            f"{product['sku']}: {quantity_text(delta)} {product['unit']}",
        )
        return int(cursor.lastrowid)

    # Проверяем данные и проводим одну складскую операцию в транзакции.
    def post(
        self,
        product_id,
        kind,
        amount,
        document="",
        note="",
        date=None,
        price=None,
    ):
        cents = None if price is None else scaled(price, 100, "Цена")
        delta = movement_delta(kind, amount)
        document = optional(document, 160)
        note = optional(note)
        date = self.timestamp(date)
        with self.db.transaction() as connection:
            return self._insert(
                connection,
                product_id,
                kind,
                delta,
                document,
                note,
                date,
                price_cents=cents,
            )

    # Проверяем и проводим строки накладной в одной транзакции.
    def post_document(
        self, lines, kind, document, note="", date=None, prices=None
    ):
        if not lines:
            raise ValidationError("Добавьте хотя бы одну позицию в документ.")
        date = self.timestamp(date)
        document = optional(document, 160)
        note = optional(note)
        deltas = [(pid, movement_delta(kind, qty)) for pid, qty in lines]
        prices = prices or {}
        cents = {
            pid: scaled(value, 100, "Цена") for pid, value in prices.items()
        }
        ids = []
        with self.db.transaction() as connection:
            for product_id, delta in deltas:
                ids.append(
                    self._insert(
                        connection,
                        product_id,
                        kind,
                        delta,
                        document,
                        note,
                        date,
                        price_cents=cents.get(product_id),
                    )
                )
        return ids

    # Отменяем выбранную операцию с проверками повторной отмены и доступного остатка.
    def reverse(self, movement_id: int, reason: str) -> int:
        reason = optional(reason)
        if not reason:
            raise ValidationError("Укажите причину отмены.")
        with self.db.transaction() as connection:
            movement = connection.execute(
                "SELECT * FROM movements WHERE id=?", (movement_id,)
            ).fetchone()
            if movement is None:
                raise ValidationError("Операция не найдена.")
            if movement["kind"] == "REVERSAL":
                raise ValidationError(
                    "Повторная отмена компенсационной операции запрещена."
                )
            if connection.execute(
                "SELECT id FROM movements WHERE reverses_id=?", (movement_id,)
            ).fetchone():
                raise ValidationError("Эта операция уже отменена.")
            return self._insert(
                connection,
                movement["product_id"],
                "REVERSAL",
                -movement["delta_milli"],
                f"Отмена #{movement_id}",
                reason,
                self.timestamp(),
                movement_id,
                price_cents=movement["price_cents"],
            )

    # Сравниваем фактический остаток с учётным и записываем разницу.
    def reconcile(
        self, product_id: int, expected_milli: int, actual, reason: str
    ):
        actual_milli = scaled(actual, 1000, "Фактический остаток")
        reason = optional(reason)
        if not reason:
            raise ValidationError("Укажите основание инвентаризации.")
        with self.db.transaction() as connection:
            row = connection.execute(
                "SELECT stock_milli FROM catalog WHERE id=?", (product_id,)
            ).fetchone()
            if row is None:
                raise ValidationError("Товар не найден.")
            if row["stock_milli"] != expected_milli:
                raise ValidationError(
                    "Остаток изменился после открытия формы. Обновите данные."
                )
            delta = actual_milli - expected_milli
            if not delta:
                return None
            kind = "ADJUST_IN" if delta > 0 else "ADJUST_OUT"
            return self._insert(
                connection,
                product_id,
                kind,
                delta,
                "Инвентаризация",
                reason,
                self.timestamp(),
            )

    # Выбираем журнал движений по товару и диапазону дат.
    def movements(self, product_id=None, start=None, finish=None):
        return self.db.query(
            "SELECT m.*, p.sku, p.name, p.unit, "
            "EXISTS(SELECT 1 FROM movements r WHERE r.reverses_id=m.id) AS "
            "reversed "
            "FROM movements m JOIN products p ON p.id=m.product_id "
            "WHERE (? IS NULL OR m.product_id=?) "
            "AND (? IS NULL OR date(m.occurred_at)>=?) "
            "AND (? IS NULL OR date(m.occurred_at)<=?) "
            "ORDER BY m.id DESC",
            (product_id, product_id, start, start, finish, finish),
        )

    # Считаем положительные и отрицательные движения по календарным дням.
    def daily_totals(self, start, finish):
        return self.db.query(
            "SELECT date(occurred_at) AS day, "
            "SUM(CASE WHEN delta_milli>0 THEN 1 ELSE 0 END) AS incoming, "
            "SUM(CASE WHEN delta_milli<0 THEN 1 ELSE 0 END) AS outgoing "
            "FROM movements WHERE date(occurred_at) BETWEEN ? AND ? "
            "GROUP BY date(occurred_at) ORDER BY day",
            (start, finish),
        )

    # История товара: восстанавливаем последовательные остатки по его движениям.
    def product_history(self, product_id):
        rows = self.movements(product_id)
        balance = 0
        for row in reversed(rows):
            balance += row["delta_milli"]
            row["balance_milli"] = balance
        return rows
