"""Журнал движения товаров, обработка документов и сверка остатков при инвентаризации."""

# Зависимости модуля: подключаем стандартные инструменты, компоненты Qt и используемые части
# проекта.
from PyQt6.QtCore import QDate
from PyQt6.QtWidgets import (
    QCheckBox,
    QDateEdit,
    QDialog,
    QHBoxLayout,
    QInputDialog,
)

from .dialogs import CountDialog, MovementDialog
from .domain import KINDS, ValidationError, price_text, quantity_text
from .labels import print_expense_label
from .operations import InventoryService
from .ui_common import Page, ui_action
from .widgets import RecordTable, button, label, search_field
from .wizard import DocumentWizard


class MovementPage(Page):
    # Подготовка объекта: сохраняем зависимости и создаём необходимые данные и элементы
    # интерфейса.
    def __init__(self, database, parent=None):
        super().__init__(
            database,
            "Движение товаров",
            "Приход, расход и отмены с полной историей документов.",
            parent,
        )
        self.inventory = InventoryService(database)
        self.heading_actions.addWidget(
            button("Накладная…", self.add_document, True)
        )
        self.heading_actions.addWidget(
            button("+ Операция", self.add_operation)
        )
        filters = QHBoxLayout()
        self.search = search_field("Товар, артикул, документ…")
        self.search.textChanged.connect(self.filter_rows)
        self.start = QDateEdit(QDate.currentDate().addDays(-30))
        self.finish = QDateEdit(QDate.currentDate())
        for widget in (self.start, self.finish):
            widget.setCalendarPopup(True)
            widget.setDisplayFormat("dd.MM.yyyy")
            widget.dateChanged.connect(self.refresh)
        self.all_dates = QCheckBox("За всё время")
        self.all_dates.setChecked(True)
        self.all_dates.toggled.connect(self.refresh)
        filters.addWidget(self.search, 1)
        filters.addWidget(self.start)
        filters.addWidget(label("—"))
        filters.addWidget(self.finish)
        filters.addWidget(self.all_dates)
        self.layout.addLayout(filters)
        self.table = RecordTable(
            [
                ("id", "№", str),
                ("occurred_at", "Дата", None),
                ("kind", "Вид", lambda k: KINDS[k]),
                ("name", "Товар", None),
                ("delta_milli", "Изменение", quantity_text),
                ("price_cents", "Цена, ₽", price_text),
                ("document", "Документ", None),
                ("status", "Статус", None),
            ]
        )
        self.layout.addWidget(self.table, 1)
        footer = QHBoxLayout()
        self.counter = label("", "Muted")
        footer.addWidget(self.counter, 1)
        footer.addWidget(button("Этикетка расхода…", self.print_label))
        footer.addWidget(
            button("Отменить выбранную операцию", self.reverse, True)
        )
        self.layout.addLayout(footer)
        self.rows = []
        self.refresh()

    # Заново получаем данные и заполняем элементы этой страницы.
    def refresh(self):
        if not hasattr(self, "table"):
            return
        all_dates = self.all_dates.isChecked()
        self.start.setEnabled(not all_dates)
        self.finish.setEnabled(not all_dates)
        start = None if all_dates else self.start.date().toString("yyyy-MM-dd")
        finish = (
            None if all_dates else self.finish.date().toString("yyyy-MM-dd")
        )
        self.rows = self.inventory.movements(start=start, finish=finish)
        for row in self.rows:
            row["status"] = "Отменена" if row["reversed"] else "Проведена"
        self.filter_rows()

    # Отбираем строки по текущему поиску и фильтрам, затем обновляем таблицу.
    def filter_rows(self):
        if not hasattr(self, "rows"):
            return
        needle = self.search.text().strip().casefold()
        rows = [
            row
            for row in self.rows
            if needle
            in (
                row["name"] + " " + row["sku"] + " " + row["document"]
            ).casefold()
        ]
        self.table.set_rows(rows)
        self.counter.setText(
            f"Операций: {len(rows)}. Отмена создаёт обратную запись."
        )

    # Проверка каталога: запрещаем создание операции, если нет доступных товаров.
    def ensure_products(self):
        if not self.db.products():
            raise ValidationError("Сначала добавьте хотя бы один товар.")

    # Открываем форму прихода или расхода и проводим подтверждённую операцию.
    @ui_action
    def add_operation(self):
        self.ensure_products()
        dialog = MovementDialog(self.db, parent=self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            operation_id = self.inventory.post(**dialog.values())
            self.completed(f"Операция №{operation_id} проведена.")

    # Открываем мастер накладной и проводим все её строки вместе.
    @ui_action
    def add_document(self):
        self.ensure_products()
        wizard = DocumentWizard(self.db, self)
        if wizard.exec() == QDialog.DialogCode.Accepted:
            ids = self.inventory.post_document(**wizard.values())
            self.completed(f"Накладная проведена. Позиций: {len(ids)}.")

    # Этикетка расхода: передаём выбранную операцию в обработчик печати.
    @ui_action
    def print_label(self):
        selected = self.require_selection(self.table)
        rows = self.inventory.movements()
        row = next((r for r in rows if r["id"] == selected["id"]), None)
        if row is None or row["kind"] != "OUT" or row["reversed"]:
            raise ValidationError("Выберите проведённую расходную операцию.")
        print_expense_label(row, self)

    # Отменяем выбранную операцию с проверками повторной отмены и доступного остатка.
    @ui_action
    def reverse(self):
        row = self.require_selection(self.table)
        reason, accepted = QInputDialog.getText(
            self, "Отмена операции", "Причина отмены:"
        )
        if accepted:
            self.inventory.reverse(row["id"], reason)
            self.completed("Операция отменена обратной записью.")


class InventoryPage(Page):
    # Подготовка объекта: сохраняем зависимости и создаём необходимые данные и элементы
    # интерфейса.
    def __init__(self, database, parent=None):
        super().__init__(
            database,
            "Инвентаризация",
            "Сравните фактическое количество с учётом и зафиксируйте "
            "расхождения.",
            parent,
        )
        self.inventory = InventoryService(database)
        self.heading_actions.addWidget(
            button("Пересчитать товар", self.count_product)
        )
        self.search = search_field()
        self.search.textChanged.connect(self.filter_rows)
        self.layout.addWidget(self.search)
        self.table = RecordTable(
            [
                ("sku", "Артикул", None),
                ("name", "Товар", None),
                ("location", "Ячейка", None),
                ("stock_milli", "По учёту", quantity_text),
                ("unit", "Единица", None),
            ]
        )
        self.table.doubleClicked.connect(self.count_product)
        self.layout.addWidget(self.table, 1)
        self.layout.addWidget(
            label(
                "Излишки и недостачи попадут в журнал движения с вашим "
                "основанием.",
                "Muted",
                True,
            )
        )
        self.rows = []
        self.refresh()

    # Заново получаем данные и заполняем элементы этой страницы.
    def refresh(self):
        self.rows = self.db.products()
        self.filter_rows()

    # Отбираем строки по текущему поиску и фильтрам, затем обновляем таблицу.
    def filter_rows(self):
        if not hasattr(self, "rows"):
            return
        needle = self.search.text().casefold().strip()
        self.table.set_rows(
            [
                p
                for p in self.rows
                if needle in (p["sku"] + " " + p["name"]).casefold()
            ]
        )

    # Принимаем результат фактического пересчёта выбранного товара.
    @ui_action
    def count_product(self):
        selected = self.require_selection(self.table)
        product = self.db.product(selected["id"])
        dialog = CountDialog(product, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        result = self.inventory.reconcile(
            product["id"],
            product["stock_milli"],
            dialog.actual.value(),
            dialog.reason.toPlainText(),
        )
        self.completed(
            "Расхождение отражено в журнале."
            if result
            else "Количество совпало: корректировка не нужна."
        )
