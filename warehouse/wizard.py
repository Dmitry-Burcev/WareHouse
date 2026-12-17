"""Мастер из трёх шагов для проведения складских документов с несколькими товарами в одной транзакции."""

# Зависимости модуля: подключаем стандартные инструменты, компоненты Qt и используемые части
# проекта.
from PyQt6.QtCore import QDateTime
from PyQt6.QtWidgets import (
    QComboBox,
    QDateTimeEdit,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QTableWidget,
    QTableWidgetItem,
    QTextBrowser,
    QVBoxLayout,
    QWizard,
    QWizardPage,
)

from .dialogs import decimal_box
from .widgets import button, label


class DocumentWizard(QWizard):
    # Подготовка объекта: сохраняем зависимости и создаём необходимые данные и элементы
    # интерфейса.
    def __init__(self, database, parent=None):
        super().__init__(parent)
        self.database = database
        self.products = database.products()
        self.setWindowTitle("Накладная")
        self.setWizardStyle(QWizard.WizardStyle.ModernStyle)
        self.setButtonText(QWizard.WizardButton.NextButton, "Далее →")
        self.setButtonText(QWizard.WizardButton.BackButton, "← Назад")
        self.setButtonText(
            QWizard.WizardButton.FinishButton, "Провести документ"
        )
        self.setButtonText(QWizard.WizardButton.CancelButton, "Отмена")
        self.resize(780, 550)
        self.build_header_page()
        self.build_lines_page()
        self.build_summary_page()
        self.currentIdChanged.connect(self.update_summary)
        self.kind.currentIndexChanged.connect(self.update_prices)

    # Шаг 1: создаём поля типа операции, номера документа, даты и комментария.
    def build_header_page(self):
        page = QWizardPage()
        page.setTitle("1. Реквизиты документа")
        page.setSubTitle("Выберите направление движения и укажите основание.")
        form = QFormLayout(page)
        self.kind = QComboBox()
        self.kind.addItem("Приход", "IN")
        self.kind.addItem("Расход", "OUT")
        self.number = QLineEdit()
        self.number.setPlaceholderText("НК-001")
        page.registerField("document*", self.number)
        self.date = QDateTimeEdit(QDateTime.currentDateTime())
        self.date.setCalendarPopup(True)
        self.date.setDisplayFormat("dd.MM.yyyy HH:mm:ss")
        self.note = QPlainTextEdit()
        form.addRow("Тип", self.kind)
        form.addRow("Номер *", self.number)
        form.addRow("Дата", self.date)
        form.addRow("Комментарий", self.note)
        self.addPage(page)

    # Шаг 2: создаём выбор товаров, таблицу строк и кнопки изменения накладной.
    def build_lines_page(self):
        page = QWizardPage()
        page.setTitle("2. Состав накладной")
        page.setSubTitle("Добавьте товары и количество для каждого из них.")
        layout = QVBoxLayout(page)
        tools = QHBoxLayout()
        self.product = QComboBox()
        for row in self.products:
            self.product.addItem(f"{row['sku']} · {row['name']}", row["id"])
        tools.addWidget(self.product, 1)
        tools.addWidget(button("Добавить строку", self.add_line))
        tools.addWidget(button("Убрать", self.remove_line, True))
        layout.addLayout(tools)
        self.lines = QTableWidget(0, 4)
        self.lines.setHorizontalHeaderLabels(
            ["Артикул", "Название", "Количество", "Цена расхода, ₽"]
        )
        self.lines.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        layout.addWidget(self.lines)
        layout.addWidget(
            label(
                "Если товара недостаточно, весь документ останется "
                "непроведённым.",
                "Muted",
                True,
            )
        )
        self.addPage(page)

    # Шаг 3: создаём итоговый просмотр документа перед проведением.
    def build_summary_page(self):
        page = QWizardPage()
        page.setTitle("3. Проверка")
        page.setSubTitle(
            "После проведения позиции появятся в журнале движения."
        )
        layout = QVBoxLayout(page)
        self.summary = QTextBrowser()
        layout.addWidget(self.summary)
        self.addPage(page)

    # Строка накладной: добавляем выбранный товар с полями количества и цены.
    def add_line(self):
        product_id = self.product.currentData()
        if product_id is None:
            return
        for row in range(self.lines.rowCount()):
            if self.lines.item(row, 0).data(256) == product_id:
                self.lines.cellWidget(row, 2).setFocus()
                return
        product = next(p for p in self.products if p["id"] == product_id)
        row = self.lines.rowCount()
        self.lines.insertRow(row)
        sku = QTableWidgetItem(product["sku"])
        sku.setData(256, product_id)
        from PyQt6.QtCore import Qt

        sku.setFlags(sku.flags() & ~Qt.ItemFlag.ItemIsEditable)
        name = QTableWidgetItem(product["name"])
        name.setFlags(name.flags() & ~Qt.ItemFlag.ItemIsEditable)
        self.lines.setItem(row, 0, sku)
        self.lines.setItem(row, 1, name)
        amount = decimal_box()
        amount.setValue(1)
        amount.setSuffix(" " + product["unit"])
        self.lines.setCellWidget(row, 2, amount)
        price = decimal_box(2)
        price.setValue(product["price_cents"] / 100)
        self.lines.setCellWidget(row, 3, price)
        self.update_prices()

    # Удаление строки: убираем выбранную позицию из создаваемой накладной.
    def remove_line(self):
        row = self.lines.currentRow()
        if row >= 0:
            self.lines.removeRow(row)

    # Состав документа: собираем и проверяем товары, количества и цены из таблицы.
    def line_values(self):
        return [
            (
                self.lines.item(row, 0).data(256),
                self.lines.cellWidget(row, 2).value(),
            )
            for row in range(self.lines.rowCount())
        ]

    # Переход между шагами: проверяем заполнение текущего этапа мастера.
    def validateCurrentPage(self):  # noqa: N802
        if self.currentId() == 1:
            rows = self.line_values()
            if not rows or any(amount <= 0 for _, amount in rows):
                QMessageBox.warning(
                    self,
                    "Состав документа",
                    "Добавьте позиции с положительным количеством.",
                )
                return False
        return super().validateCurrentPage()

    # Проверка накладной: обновляем итоговый текст по текущим полям документа.
    def update_summary(self, page_id):
        if page_id != 2:
            return
        lines = [
            self.kind.currentText() + " · " + self.number.text(),
            self.date.dateTime().toString("dd.MM.yyyy HH:mm"),
            "",
        ]
        names = {p["id"]: p for p in self.products}
        for product_id, amount in self.line_values():
            product = names[product_id]
            lines.append(
                f"{product['sku']} | {product['name']} | "
                f"{amount:g} {product['unit']}"
            )
        lines.extend(["", self.note.toPlainText()])
        self.summary.setPlainText("\n".join(lines))

    # Цена в накладной: обновляем доступность и значения цен при смене вида операции.
    def update_prices(self):
        for row in range(self.lines.rowCount()):
            self.lines.cellWidget(row, 3).setEnabled(
                self.kind.currentData() == "OUT"
            )

    # Результат формы: собираем выбранные и введённые значения для дальнейшего сохранения.
    def values(self):
        return {
            "lines": self.line_values(),
            "prices": {
                self.lines.item(row, 0).data(256): self.lines.cellWidget(
                    row, 3
                ).value()
                for row in range(self.lines.rowCount())
            }
            if self.kind.currentData() == "OUT"
            else {},
            "kind": self.kind.currentData(),
            "document": self.number.text(),
            "note": self.note.toPlainText(),
            "date": self.date.dateTime().toString("yyyy-MM-dd HH:mm:ss"),
        }
