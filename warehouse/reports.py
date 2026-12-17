"""Формирование отчётов для обзора склада и выгрузки в TXT, HTML и CSV."""

# Зависимости модуля: подключаем стандартные инструменты, компоненты Qt и используемые части
# проекта.
import csv
import html
from datetime import date, datetime, timedelta
from pathlib import Path

from .domain import KINDS, price_text, quantity_text, stock_value
from .operations import InventoryService


class ReportService:
    # Подготовка службы: сохраняем зависимости и настраиваем ресурсы для дальнейших операций.
    def __init__(self, database):
        self.db = database
        self.inventory = InventoryService(database)

    # Считаем число товаров, стоимость запасов, низкие остатки и сегодняшние операции.
    def summary(self):
        products = self.db.products()
        low = [p for p in products if p["stock_milli"] <= p["minimum_milli"]]
        today = date.today().isoformat()
        movements = self.inventory.movements(start=today, finish=today)
        return {
            "products": len(products),
            "value_cents": sum(
                stock_value(p["price_cents"], p["stock_milli"])
                for p in products
            ),
            "low": len(low),
            "zero": sum(p["stock_milli"] == 0 for p in products),
            "today": len(movements),
            "low_products": low,
        }

    # Суммируем стоимость запасов по категориям и сортируем по убыванию.
    def category_values(self):
        categories = {}
        for product in self.db.products():
            key = product["category"]
            categories[key] = categories.get(key, 0) + stock_value(
                product["price_cents"], product["stock_milli"]
            )
        return sorted(
            categories.items(), key=lambda pair: pair[1], reverse=True
        )

    # Собираем ежедневное количество приходов и расходов для графика.
    def activity(self, days=14):
        end = date.today()
        start = end - timedelta(days=days - 1)
        rows = self.inventory.daily_totals(start.isoformat(), end.isoformat())
        by_date = {row["day"]: row for row in rows}
        result = []
        for offset in range(days):
            day = start + timedelta(days=offset)
            row = by_date.get(day.isoformat(), {})
            result.append(
                (
                    day.strftime("%d.%m"),
                    row.get("incoming", 0),
                    row.get("outgoing", 0),
                )
            )
        return result

    # Отчёт по остаткам: собираем строки товаров, стоимость и итоговые суммы.
    def stock_text(self, only_low=False):
        title = self.db.setting("warehouse_name", "Основной склад")
        rows = self.db.products()
        if only_low:
            rows = [p for p in rows if p["stock_milli"] <= p["minimum_milli"]]
        lines = [
            f"ОТЧЁТ ПО ОСТАТКАМ — {title}",
            f"Сформирован: {datetime.now():%d.%m.%Y %H:%M}",
            "Стоимость рассчитана по текущей закупочной цене.",
            "=" * 78,
        ]
        total = 0
        for product in rows:
            value = stock_value(product["price_cents"], product["stock_milli"])
            total += value
            lines.extend(
                [
                    f"{product['sku']} | {product['name']}",
                    f"  Категория: {product['category']}; "
                    f"ячейка: {product['location'] or '—'}",
                    f"  Остаток: {quantity_text(product['stock_milli'])} "
                    f"{product['unit']}; "
                    f"минимум: {quantity_text(product['minimum_milli'])}",
                    f"  Цена: {price_text(product['price_cents'])}; "
                    f"стоимость: {price_text(value)}",
                ]
            )
        lines.extend(
            [
                "=" * 78,
                f"Позиций: {len(rows)}",
                f"Общая стоимость: {price_text(total)}",
            ]
        )
        return "\n".join(lines)

    # Печатное представление: экранируем текст отчёта и помещаем его в HTML-шаблон.
    def stock_html(self, only_low=False):
        text = html.escape(self.stock_text(only_low))
        return (
            "<html><body style='font-family:Segoe UI;color:#183246'>"
            "<h1>Warehouse Desk</h1><pre style='white-space:pre-wrap'>"
            f"{text}</pre></body></html>"
        )

    # Журнал за период: формируем текст операций с датами и отметками отмены.
    def movements_text(self, start, finish):
        rows = self.inventory.movements(start=start, finish=finish)
        lines = [f"ЖУРНАЛ ДВИЖЕНИЯ: {start} — {finish}", "=" * 78]
        for row in reversed(rows):
            status = " [ОТМЕНЕНА]" if row["reversed"] else ""
            lines.append(
                f"#{row['id']} | {row['occurred_at']} | "
                f"{KINDS[row['kind']]}{status}"
            )
            lines.append(
                f"  {row['sku']} {row['name']} | "
                f"{quantity_text(row['delta_milli'])} "
                f"{row['unit']} | {row['document'] or 'Без документа'}"
            )
        lines.append(f"Всего записей: {len(rows)}")
        return "\n".join(lines)

    # Выгрузка движений: записываем операции выбранного периода в CSV с заголовками.
    def export_movements(self, path: Path, start, finish):
        rows = self.inventory.movements(start=start, finish=finish)
        # Открываем контекст `path.open('w', encoding='utf-8-sig', newline='') → `stream``;
        with path.open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.writer(stream, delimiter=";")
            writer.writerow(
                [
                    "id",
                    "date",
                    "kind",
                    "sku",
                    "name",
                    "delta",
                    "unit",
                    "document",
                    "note",
                    "reversed",
                ]
            )
            for row in rows:
                writer.writerow(
                    [
                        row["id"],
                        row["occurred_at"],
                        KINDS[row["kind"]],
                        row["sku"],
                        row["name"],
                        quantity_text(row["delta_milli"]),
                        row["unit"],
                        row["document"],
                        row["note"],
                        bool(row["reversed"]),
                    ]
                )
        return len(rows)
