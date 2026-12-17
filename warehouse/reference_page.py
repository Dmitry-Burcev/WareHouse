"""Категории и поставщики: создание, редактирование, удаление, поиск и просмотр."""

# Зависимости модуля: подключаем стандартные инструменты, компоненты Qt и используемые части
# проекта.
from PyQt6.QtWidgets import QDialog, QHBoxLayout, QMessageBox, QTabWidget

from .dialogs import ReferenceDialog
from .ui_common import Page, ui_action
from .widgets import RecordTable, button, label, search_field


class ReferencePage(Page):
    # Подготовка объекта: сохраняем зависимости и создаём необходимые данные и элементы
    # интерфейса.
    def __init__(self, database, parent=None):
        super().__init__(
            database,
            "Справочники",
            "Категории помогают искать товары, поставщики — планировать "
            "закупку.",
            parent,
        )
        self.heading_actions.addWidget(button("+ Добавить", self.add_record))
        toolbar = QHBoxLayout()
        self.search = search_field("Поиск по названию, телефону или почте…")
        self.search.textChanged.connect(self.filter_rows)
        toolbar.addWidget(self.search, 1)
        toolbar.addWidget(button("Изменить", self.edit_record, True))
        toolbar.addWidget(button("Удалить", self.delete_record, True))
        self.layout.addLayout(toolbar)
        self.tabs = QTabWidget()
        self.category_table = RecordTable(
            [
                ("name", "Категория", None),
                ("notes", "Описание", None),
                ("product_count", "Товаров", str),
            ]
        )
        self.supplier_table = RecordTable(
            [
                ("name", "Поставщик", None),
                ("phone", "Телефон", None),
                ("email", "Почта", None),
                ("notes", "Примечание", None),
                ("product_count", "Товаров", str),
            ]
        )
        self.category_table.doubleClicked.connect(self.edit_record)
        self.supplier_table.doubleClicked.connect(self.edit_record)
        self.tabs.addTab(self.category_table, "Категории")
        self.tabs.addTab(self.supplier_table, "Поставщики")
        self.layout.addWidget(self.tabs, 1)
        self.layout.addWidget(
            label("Связанные с товарами записи защищены от удаления.", "Muted")
        )
        self.cache = {}
        self.refresh()

    # Вид справочника: определяем, выбраны категории или поставщики.
    @property
    def kind(self):
        return "categories" if self.tabs.currentIndex() == 0 else "suppliers"

    # Текущая таблица: возвращаем представление активного справочника.
    @property
    def table(self):
        return (
            self.category_table
            if self.kind == "categories"
            else self.supplier_table
        )

    # Заново получаем данные и заполняем элементы этой страницы.
    def refresh(self):
        self.cache = {
            kind: self.db.references(kind)
            for kind in ("categories", "suppliers")
        }
        self.filter_rows()

    # Отбираем строки по текущему поиску и фильтрам, затем обновляем таблицу.
    def filter_rows(self):
        if not hasattr(self, "cache"):
            return
        needle = self.search.text().strip().casefold()
        for kind, table in (
            ("categories", self.category_table),
            ("suppliers", self.supplier_table),
        ):
            rows = self.cache.get(kind, [])
            if needle:
                rows = [
                    row
                    for row in rows
                    if needle
                    in " ".join(str(v) for v in row.values()).casefold()
                ]
            table.set_rows(rows)

    # Новая запись справочника: открываем форму и сохраняем подтверждённые поля.
    @ui_action
    def add_record(self):
        dialog = ReferenceDialog(self.kind, parent=self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.db.save_reference(self.kind, dialog.values())
            self.completed("Запись добавлена.")

    # Изменение справочника: загружаем выбранную запись и сохраняем изменения формы.
    @ui_action
    def edit_record(self):
        row = self.require_selection(self.table)
        dialog = ReferenceDialog(self.kind, row, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.db.save_reference(self.kind, dialog.values(), row["id"])
            self.completed("Справочник обновлён.")

    # Удаление из справочника: проверяем выбранную запись и запрашиваем подтверждение.
    @ui_action
    def delete_record(self):
        row = self.require_selection(self.table)
        if (
            QMessageBox.question(
                self, "Удаление записи", f"Удалить «{row['name']}»?"
            )
            != QMessageBox.StandardButton.Yes
        ):
            return
        self.db.delete_reference(self.kind, row["id"])
        self.completed("Запись удалена.")
