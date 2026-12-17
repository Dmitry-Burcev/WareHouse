"""Фильтрация каталога, редактирование товаров, архив и обмен данными CSV."""

# Зависимости модуля: подключаем стандартные инструменты, компоненты Qt и используемые части
# проекта.
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QCompleter,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QMessageBox,
    QPlainTextEdit,
    QProgressDialog,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .dialogs import ImportDialog, ProductDialog
from .domain import KINDS, ValidationError, price_text, quantity_text
from .files import CsvService
from .operations import InventoryService
from .ui_common import Page, ui_action
from .widgets import RecordTable, button, label, search_field

# Столбцы каталога: связываем поля записей с заголовками таблицы и форматированием значений.
PRODUCT_COLUMNS = [
    ("sku", "Артикул", None),
    ("name", "Товар", None),
    ("category", "Категория", None),
    ("stock_milli", "Остаток", quantity_text),
    ("unit", "Ед.", None),
    ("price_cents", "Цена", price_text),
    ("location", "Ячейка", None),
    ("state", "Статус", None),
]


class ProductDetails(QDialog):
    # Подготовка объекта: сохраняем зависимости и создаём необходимые данные и элементы
    # интерфейса.
    def __init__(self, database, product, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Карточка · {product['sku']}")
        self.resize(800, 540)
        layout = QVBoxLayout(self)
        layout.addWidget(label(product["name"], "Subheading"))
        tabs = QTabWidget()
        overview = QWidget()
        form = QFormLayout(overview)
        for title, value in (
            ("Артикул", product["sku"]),
            ("Категория", product["category"]),
            ("Поставщик", product["supplier"]),
            ("Место хранения", product["location"]),
            (
                "Остаток",
                quantity_text(product["stock_milli"]) + " " + product["unit"],
            ),
            ("Минимум", quantity_text(product["minimum_milli"])),
            ("Цена", price_text(product["price_cents"])),
        ):
            text = label(str(value or "—"))
            text.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse
            )
            form.addRow(title, text)
        notes = QPlainTextEdit(product["notes"])
        notes.setReadOnly(True)
        form.addRow("Примечание", notes)
        tabs.addTab(overview, "Карточка")
        history = RecordTable(
            [
                ("occurred_at", "Дата", None),
                ("kind", "Вид", lambda k: KINDS[k]),
                ("delta_milli", "Изменение", quantity_text),
                ("balance_milli", "После операции", quantity_text),
                ("document", "Документ", None),
            ]
        )
        history.set_rows(
            InventoryService(database).product_history(product["id"])
        )
        tabs.addTab(history, "История остатка")
        layout.addWidget(tabs)
        controls = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        controls.rejected.connect(self.reject)
        layout.addWidget(controls)


class CatalogPage(Page):
    # Подготовка объекта: сохраняем зависимости и создаём необходимые данные и элементы
    # интерфейса.
    def __init__(self, database, parent=None):
        super().__init__(
            database,
            "Товары",
            "Каталог, остатки и места хранения в одном списке.",
            parent,
        )
        self.csv = CsvService(database)
        self.heading_actions.addWidget(
            button("+ Новый товар", self.add_product)
        )
        filters = QHBoxLayout()
        self.search = search_field()
        self.search.textChanged.connect(self.filter_rows)
        self.category = QComboBox()
        self.category.currentIndexChanged.connect(self.filter_rows)
        self.low = QCheckBox("Ниже минимума")
        self.low.toggled.connect(self.filter_rows)
        self.archive = QCheckBox("Показать архив")
        self.archive.toggled.connect(self.filter_rows)
        filters.addWidget(self.search, 1)
        filters.addWidget(self.category)
        filters.addWidget(self.low)
        filters.addWidget(self.archive)
        self.layout.addLayout(filters)
        actions = QHBoxLayout()
        actions.addWidget(button("Изменить", self.edit_product, True))
        actions.addWidget(button("Карточка", self.details, True))
        actions.addWidget(button("Архив / вернуть", self.toggle_archive, True))
        actions.addWidget(button("Удалить", self.delete_product, True))
        actions.addStretch()
        actions.addWidget(button("Импорт CSV", self.import_csv, True))
        actions.addWidget(button("Экспорт CSV", self.export_csv, True))
        self.layout.addLayout(actions)
        self.table = RecordTable(PRODUCT_COLUMNS)
        header = self.table.horizontalHeader()
        for column in (0, 3, 4, 5, 6, 7):
            header.setSectionResizeMode(
                column, QHeaderView.ResizeMode.ResizeToContents
            )
        self.table.sortByColumn(1, Qt.SortOrder.AscendingOrder)
        self.table.doubleClicked.connect(self.details)
        self.layout.addWidget(self.table, 1)
        self.count = label("", "Muted")
        self.layout.addWidget(self.count)
        self.all_rows = []
        self.visible_rows = []
        self.refresh()

    # Заново получаем данные и заполняем элементы этой страницы.
    def refresh(self):
        self.all_rows = self.db.products(True)
        selected = self.category.currentData()
        self.category.blockSignals(True)
        self.category.clear()
        self.category.addItem("Все категории", None)
        for item in self.db.references("categories"):
            self.category.addItem(item["name"], item["id"])
        self.category.setCurrentIndex(max(0, self.category.findData(selected)))
        self.category.blockSignals(False)
        completer = QCompleter([p["name"] for p in self.all_rows], self.search)
        completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        completer.setFilterMode(Qt.MatchFlag.MatchContains)
        self.search.setCompleter(completer)
        self.filter_rows()

    # Отбираем строки по текущему поиску и фильтрам, затем обновляем таблицу.
    def filter_rows(self):
        if not hasattr(self, "table"):
            return
        needle = self.search.text().strip().casefold()
        category_id = self.category.currentData()
        rows = []
        for product in self.all_rows:
            if not self.archive.isChecked() and not product["active"]:
                continue
            if (
                category_id is not None
                and product["category_id"] != category_id
            ):
                continue
            if (
                needle
                and needle
                not in (
                    product["sku"]
                    + " "
                    + product["name"]
                    + " "
                    + product["location"]
                ).casefold()
            ):
                continue
            if (
                self.low.isChecked()
                and product["stock_milli"] > product["minimum_milli"]
            ):
                continue
            row = dict(product)
            row["state"] = (
                "Архив"
                if not row["active"]
                else "Пополнить"
                if row["stock_milli"] <= row["minimum_milli"]
                else "В наличии"
            )
            rows.append(row)
        self.visible_rows = rows
        self.table.set_rows(rows)
        self.count.setText(
            f"Показано: {len(rows)} · Всего в каталоге: {len(self.all_rows)}"
        )

    # Открываем форму нового товара и сохраняем данные после подтверждения.
    @ui_action
    def add_product(self):
        dialog = ProductDialog(self.db, parent=self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.db.save_product(dialog.product_input)
            self.completed(
                "Товар добавлен. Начальный остаток можно внести приходом."
            )

    # Открываем выбранный товар для изменения и сохраняем подтверждённые поля.
    @ui_action
    def edit_product(self):
        selected = self.require_selection(self.table)
        dialog = ProductDialog(self.db, self.db.product(selected["id"]), self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.db.save_product(dialog.product_input, selected["id"])
            self.completed("Карточка товара сохранена.")

    # Карточка товара: показываем подробные сведения и историю выбранной позиции.
    @ui_action
    def details(self):
        row = self.require_selection(self.table)
        ProductDetails(self.db, self.db.product(row["id"]), self).exec()

    # Архив каталога: меняем состояние выбранного товара и обновляем страницы.
    @ui_action
    def toggle_archive(self):
        row = self.require_selection(self.table)
        self.db.archive_product(row["id"], bool(row["active"]))
        self.completed("Статус товара изменён.")

    # Проверяем возможность удаления выбранного товара и удаляем его после подтверждения.
    @ui_action
    def delete_product(self):
        row = self.require_selection(self.table)
        if (
            QMessageBox.question(
                self, "Удалить карточку?", f"Удалить «{row['name']}»?"
            )
            != QMessageBox.StandardButton.Yes
        ):
            return
        self.db.delete_product(row["id"])
        self.completed("Карточка удалена.")

    # Импорт каталога: выбираем CSV, показываем проверенные строки и подтверждаем загрузку.
    @ui_action
    def import_csv(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Импорт каталога", "", "CSV (*.csv)"
        )
        if not path:
            return
        rows = self.csv.preview(Path(path))
        dialog = ImportDialog(rows, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        progress = QProgressDialog("Импорт товаров…", "", 0, 0, self)
        progress.setCancelButton(None)
        progress.setWindowModality(Qt.WindowModality.WindowModal)
        progress.setMinimumDuration(0)
        progress.show()
        try:
            count = self.csv.commit(rows)
        finally:
            progress.close()
        self.completed(f"Импортировано товаров: {count}.")

    # Экспорт каталога: выбираем файл и записываем текущие строки в CSV.
    @ui_action
    def export_csv(self):
        if not self.visible_rows:
            raise ValidationError("Нет товаров для экспорта.")
        path, _ = QFileDialog.getSaveFileName(
            self, "Экспорт текущего списка", "catalog.csv", "CSV (*.csv)"
        )
        if path:
            self.csv.export_catalog(Path(path), self.visible_rows)
            self.notice.emit(
                f"Экспортировано позиций: {len(self.visible_rows)}."
            )
