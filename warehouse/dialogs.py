"""Формы редактирования с проверкой данных и стандартными элементами ввода Qt."""

# Зависимости модуля: подключаем стандартные инструменты, компоненты Qt и используемые части
# проекта.
from decimal import Decimal

from PyQt6.QtCore import QDateTime, Qt
from PyQt6.QtGui import QColor, QFont
from PyQt6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDateTimeEdit,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFontComboBox,
    QFontDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLCDNumber,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QRadioButton,
    QSlider,
    QSpinBox,
    QTabWidget,
    QTextBrowser,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .domain import (
    UNITS,
    ProductInput,
    ValidationError,
    quantity_text,
    required,
)
from .widgets import button, label


# Кнопки диалога: создаём подтверждение и отмену, подключаем их к завершению формы.
def dialog_buttons(dialog, save_text="Сохранить"):
    buttons = QDialogButtonBox(
        QDialogButtonBox.StandardButton.Save
        | QDialogButtonBox.StandardButton.Cancel
    )
    buttons.button(QDialogButtonBox.StandardButton.Save).setText(save_text)
    buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Отмена")
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    return buttons


# Числовое поле: настраиваем точность и допустимый диапазон для ввода количества или цены.
def decimal_box(decimals=3, maximum=999999999):
    widget = QDoubleSpinBox()
    widget.setRange(0, maximum)
    widget.setDecimals(decimals)
    widget.setGroupSeparatorShown(True)
    widget.setButtonSymbols(QDoubleSpinBox.ButtonSymbols.PlusMinus)
    return widget


# Справочное поле: заполняем список названиями и идентификаторами связанных записей.
def relation_combo(rows, current=None):
    combo = QComboBox()
    combo.addItem("Не выбран", None)
    for row in rows:
        combo.addItem(row["name"], row["id"])
    index = combo.findData(current)
    combo.setCurrentIndex(max(0, index))
    return combo


class ProductDialog(QDialog):
    # Подготовка объекта: сохраняем зависимости и создаём необходимые данные и элементы
    # интерфейса.
    def __init__(self, database, product=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Изменить товар" if product else "Новый товар")
        self.setMinimumWidth(560)
        self.product_input = None
        data = product or {}
        layout = QVBoxLayout(self)
        layout.addWidget(label(self.windowTitle(), "Subheading"))
        tabs = QTabWidget()
        layout.addWidget(tabs)
        main = QWidget()
        form = QFormLayout(main)
        form.setSpacing(12)
        self.sku = QLineEdit(data.get("sku", ""))
        self.sku.setPlaceholderText("Например, BOX-001")
        self.sku.setMaxLength(50)
        self.name = QLineEdit(data.get("name", ""))
        self.name.setMaxLength(200)
        self.category = relation_combo(
            database.references("categories"), data.get("category_id")
        )
        self.supplier = relation_combo(
            database.references("suppliers"), data.get("supplier_id")
        )
        self.unit = QComboBox()
        self.unit.setEditable(True)
        self.unit.addItems(UNITS)
        self.unit.setCurrentText(data.get("unit", "шт."))
        self.price = decimal_box(2)
        self.price.setSuffix(" ₽")
        self.price.setValue(data.get("price_cents", 0) / 100)
        self.minimum = decimal_box()
        self.minimum.setValue(data.get("minimum_milli", 0) / 1000)
        for title, widget in (
            ("Артикул *", self.sku),
            ("Название *", self.name),
            ("Категория", self.category),
            ("Поставщик", self.supplier),
            ("Единица учёта", self.unit),
            ("Цена закупки", self.price),
            ("Минимальный остаток", self.minimum),
        ):
            form.addRow(title, widget)
        tabs.addTab(main, "Основные данные")
        additional = QWidget()
        other_form = QFormLayout(additional)
        self.location = QLineEdit(data.get("location", ""))
        self.location.setPlaceholderText("Стеллаж A · полка 02")
        self.notes = QPlainTextEdit(data.get("notes", ""))
        other_form.addRow("Место хранения", self.location)
        other_form.addRow("Примечание", self.notes)
        tabs.addTab(additional, "Хранение и заметки")
        layout.addWidget(
            label(
                "Остаток меняется через приход, расход или инвентаризацию.",
                "Muted",
                True,
            )
        )
        layout.addWidget(dialog_buttons(self))

    # Подтверждение формы: проверяем введённые данные и закрываем диалог при успехе.
    def accept(self):
        try:
            self.product_input = ProductInput.parse(
                {
                    "sku": self.sku.text(),
                    "name": self.name.text(),
                    "category_id": self.category.currentData(),
                    "supplier_id": self.supplier.currentData(),
                    "unit": self.unit.currentText(),
                    "price": self.price.value(),
                    "minimum": self.minimum.value(),
                    "location": self.location.text(),
                    "notes": self.notes.toPlainText(),
                }
            )
        except ValidationError as error:
            QMessageBox.warning(self, "Проверьте поля", str(error))
            return
        super().accept()


class ReferenceDialog(QDialog):
    # Подготовка объекта: сохраняем зависимости и создаём необходимые данные и элементы
    # интерфейса.
    def __init__(self, kind, item=None, parent=None):
        super().__init__(parent)
        self.kind = kind
        data = item or {}
        self.setWindowTitle(
            "Категория" if kind == "categories" else "Поставщик"
        )
        self.setMinimumWidth(470)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.name = QLineEdit(data.get("name", ""))
        self.phone = QLineEdit(data.get("phone", ""))
        self.email = QLineEdit(data.get("email", ""))
        self.notes = QPlainTextEdit(data.get("notes", ""))
        self.notes.setMaximumHeight(130)
        form.addRow("Название *", self.name)
        if kind == "suppliers":
            self.phone.setPlaceholderText("+7 …")
            self.email.setPlaceholderText("mail@example.com")
            form.addRow("Телефон", self.phone)
            form.addRow("Электронная почта", self.email)
        form.addRow("Примечание", self.notes)
        layout.addLayout(form)
        layout.addWidget(dialog_buttons(self))

    # Результат формы: собираем выбранные и введённые значения для дальнейшего сохранения.
    def values(self):
        return {
            "name": self.name.text(),
            "phone": self.phone.text(),
            "email": self.email.text(),
            "notes": self.notes.toPlainText(),
        }

    # Подтверждение формы: проверяем введённые данные и закрываем диалог при успехе.
    def accept(self):
        from .domain import reference_values

        try:
            reference_values(self.kind, self.values())
        except ValidationError as error:
            QMessageBox.warning(self, "Проверьте поля", str(error))
            return
        super().accept()


class MovementDialog(QDialog):
    # Подготовка объекта: сохраняем зависимости и создаём необходимые данные и элементы
    # интерфейса.
    def __init__(self, database, product_id=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Приход / расход")
        self.setMinimumWidth(560)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.products = {p["id"]: p for p in database.products()}
        self.product = QComboBox()
        for item in self.products.values():
            self.product.addItem(f"{item['sku']} · {item['name']}", item["id"])
        index = self.product.findData(product_id)
        self.product.setCurrentIndex(max(0, index))
        self.product.currentIndexChanged.connect(self.update_balance)
        self.balance = label("", "Badge")
        self.kind = QComboBox()
        self.kind.addItem("Приход на склад", "IN")
        self.kind.addItem("Расход со склада", "OUT")
        self.amount = decimal_box()
        self.amount.setValue(1)
        self.price = decimal_box(2)
        self.price.setSuffix(" ₽")
        self.kind.currentIndexChanged.connect(
            lambda: self.price.setEnabled(self.kind.currentData() == "OUT")
        )
        self.price.setEnabled(False)
        self.document = QLineEdit()
        self.document.setPlaceholderText("Накладная № …")
        self.date = QDateTimeEdit(QDateTime.currentDateTime())
        self.date.setCalendarPopup(True)
        self.date.setDisplayFormat("dd.MM.yyyy HH:mm:ss")
        self.note = QPlainTextEdit()
        self.note.setMaximumHeight(100)
        form.addRow("Товар", self.product)
        form.addRow("Доступно", self.balance)
        form.addRow("Операция", self.kind)
        form.addRow("Количество", self.amount)
        form.addRow("Цена расхода за единицу", self.price)
        form.addRow("Документ", self.document)
        form.addRow("Дата", self.date)
        form.addRow("Комментарий", self.note)
        layout.addLayout(form)
        layout.addWidget(dialog_buttons(self, "Провести"))
        self.update_balance()

    # Сведения об остатке: обновляем подсказку по выбранному товару.
    def update_balance(self):
        product = self.products.get(self.product.currentData())
        if product:
            self.price.setValue(product["price_cents"] / 100)
            self.balance.setText(
                f"{quantity_text(product['stock_milli'])} {product['unit']}"
            )

    # Результат формы: собираем выбранные и введённые значения для дальнейшего сохранения.
    def values(self):
        return {
            "product_id": self.product.currentData(),
            "kind": self.kind.currentData(),
            "amount": self.amount.value(),
            "price": self.price.value()
            if self.kind.currentData() == "OUT"
            else None,
            "document": self.document.text(),
            "note": self.note.toPlainText(),
            "date": self.date.dateTime().toString("yyyy-MM-dd HH:mm:ss"),
        }

    # Подтверждение формы: проверяем введённые данные и закрываем диалог при успехе.
    def accept(self):
        if self.product.currentData() is None or self.amount.value() <= 0:
            QMessageBox.warning(
                self,
                "Проверьте операцию",
                "Выберите товар и положительное количество.",
            )
            return
        super().accept()


class CountDialog(QDialog):
    # Подготовка объекта: сохраняем зависимости и создаём необходимые данные и элементы
    # интерфейса.
    def __init__(self, product, parent=None):
        super().__init__(parent)
        self.product = product
        self.setWindowTitle("Инвентаризация")
        self.setMinimumWidth(500)
        layout = QVBoxLayout(self)
        layout.addWidget(label(product["name"], "Subheading"))
        layout.addWidget(
            label(
                f"{product['sku']} · "
                f"{product['location'] or 'Ячейка не указана'}",
                "Muted",
            )
        )
        layout.addWidget(label("Остаток по учёту"))
        lcd = QLCDNumber(12)
        lcd.setSegmentStyle(QLCDNumber.SegmentStyle.Flat)
        lcd.display(quantity_text(product["stock_milli"]))
        lcd.setMinimumHeight(65)
        layout.addWidget(lcd)
        form = QFormLayout()
        self.actual = decimal_box()
        self.actual.setValue(product["stock_milli"] / 1000)
        self.actual.valueChanged.connect(self.show_difference)
        self.difference = QLabel()
        self.reason = QPlainTextEdit()
        self.reason.setPlaceholderText(
            "Основание корректировки или результаты пересчёта"
        )
        self.reason.setMaximumHeight(90)
        form.addRow(f"Фактически, {product['unit']}", self.actual)
        form.addRow("Разница", self.difference)
        form.addRow("Основание *", self.reason)
        layout.addLayout(form)
        layout.addWidget(dialog_buttons(self, "Зафиксировать пересчёт"))
        self.show_difference()

    # Результат пересчёта: показываем разницу фактического и учётного количества.
    def show_difference(self):
        delta = (
            Decimal(str(self.actual.value()))
            - Decimal(self.product["stock_milli"]) / 1000
        )
        self.difference.setText(f"{delta:+.3f} {self.product['unit']}")

    # Подтверждение формы: проверяем введённые данные и закрываем диалог при успехе.
    def accept(self):
        try:
            required(self.reason.toPlainText(), "Основание", 2000)
        except ValidationError as error:
            QMessageBox.warning(self, "Не хватает данных", str(error))
            return
        super().accept()


class ImportDialog(QDialog):
    # Подготовка объекта: сохраняем зависимости и создаём необходимые данные и элементы
    # интерфейса.
    def __init__(self, rows, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Предпросмотр CSV")
        self.resize(800, 500)
        layout = QVBoxLayout(self)
        ready = sum(row.ready for row in rows)
        skipped = len(rows) - ready
        layout.addWidget(
            label(
                f"Готово к импорту: {ready} · Будут пропущены: {skipped}",
                "Subheading",
            )
        )
        layout.addWidget(
            label(
                "Существующие артикулы остаются без изменений. Ошибочные "
                "строки пропускаются.",
                "Muted",
                True,
            )
        )
        tree = QTreeWidget()
        tree.setHeaderLabels(["Строка", "Артикул", "Название", "Результат"])
        for entry in rows:
            state = entry.error or (
                "Артикул уже существует" if entry.duplicate else "Готово"
            )
            item = QTreeWidgetItem(
                [
                    str(entry.number),
                    entry.source.get("sku", ""),
                    entry.source.get("name", ""),
                    state,
                ]
            )
            tree.addTopLevelItem(item)
        tree.resizeColumnToContents(0)
        tree.resizeColumnToContents(1)
        tree.resizeColumnToContents(2)
        layout.addWidget(tree)
        controls = dialog_buttons(self, f"Импортировать {ready}")
        controls.button(QDialogButtonBox.StandardButton.Save).setEnabled(
            ready > 0
        )
        layout.addWidget(controls)


class SettingsDialog(QDialog):
    # Подготовка объекта: сохраняем зависимости и создаём необходимые данные и элементы
    # интерфейса.
    def __init__(self, database, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Настройки")
        self.setMinimumWidth(520)
        self.accent = database.setting("accent", "#c7613c")
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.name = QLineEdit(
            database.setting("warehouse_name", "Основной склад")
        )
        self.light = QRadioButton("Светлая")
        self.dark = QRadioButton("Тёмная")
        self.dark.setChecked(bool(database.setting("dark", False)))
        self.light.setChecked(not self.dark.isChecked())
        themes = QHBoxLayout()
        themes.addWidget(self.light)
        themes.addWidget(self.dark)
        self.color_button = button("Цвет акцента…", self.choose_color, True)
        self.font = QFontComboBox()
        self.font.setCurrentFont(
            QFont(database.setting("font_family", "Segoe UI"))
        )
        self.font_button = button("Выбрать шрифт…", self.choose_font, True)
        self.size = QSlider(Qt.Orientation.Horizontal)
        self.size.setRange(9, 14)
        self.size.setValue(database.setting("font_size", 10))
        self.size_label = label(str(self.size.value()))
        self.size.valueChanged.connect(
            lambda value: self.size_label.setText(str(value))
        )
        font_row = QHBoxLayout()
        font_row.addWidget(self.size)
        font_row.addWidget(self.size_label)
        self.refresh_seconds = QSpinBox()
        self.refresh_seconds.setRange(0, 600)
        self.refresh_seconds.setSpecialValueText("Выключено")
        self.refresh_seconds.setSuffix(" сек.")
        self.refresh_seconds.setValue(database.setting("refresh_seconds", 30))
        self.remember = QCheckBox("Запоминать размер окна")
        self.remember.setChecked(database.setting("remember_window", True))
        form.addRow("Название склада", self.name)
        form.addRow("Тема", themes)
        form.addRow("Акцент", self.color_button)
        form.addRow("Шрифт", self.font)
        form.addRow("", self.font_button)
        form.addRow("Размер текста", font_row)
        form.addRow("Обновление данных", self.refresh_seconds)
        form.addRow("", self.remember)
        layout.addLayout(form)
        layout.addWidget(dialog_buttons(self, "Применить"))

    # Настройка цвета: открываем выбор цвета и сохраняем подтверждённое значение в форме.
    def choose_color(self):
        color = QColorDialog.getColor(
            QColor(self.accent), self, "Цвет акцента"
        )
        if color.isValid():
            self.accent = color.name()

    # Настройка шрифта: открываем выбор шрифта и обновляем поля настроек.
    def choose_font(self):
        chosen, ok = QFontDialog.getFont(self.font.currentFont(), self)
        if ok:
            self.font.setCurrentFont(chosen)
            self.size.setValue(max(9, min(14, chosen.pointSize())))

    # Результат формы: собираем выбранные и введённые значения для дальнейшего сохранения.
    def values(self):
        return {
            "warehouse_name": self.name.text().strip(),
            "dark": self.dark.isChecked(),
            "accent": self.accent,
            "font_family": self.font.currentFont().family(),
            "font_size": self.size.value(),
            "refresh_seconds": self.refresh_seconds.value(),
            "remember_window": self.remember.isChecked(),
        }

    # Подтверждение формы: проверяем введённые данные и закрываем диалог при успехе.
    def accept(self):
        if not self.name.text().strip():
            QMessageBox.warning(
                self, "Название склада", "Введите название склада."
            )
            return
        super().accept()


class HelpDialog(QDialog):
    # Подготовка объекта: сохраняем зависимости и создаём необходимые данные и элементы
    # интерфейса.
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Как работать со складом")
        self.resize(650, 590)
        layout = QVBoxLayout(self)
        browser = QTextBrowser()
        browser.setHtml(
            "<h1>Warehouse Desk</h1><p>Складской учёт · версия 2.0</p>"
            "<h2>Начало работы</h2><ol><li>Добавьте категории и "
            "поставщиков.</li>"
            "<li>Создайте карточку товара: артикул, название, цену и "
            "минимум.</li>"
            "<li>Оформите приход для начального остатка.</li></ol>"
            "<h2>Движение</h2><p>Приход увеличивает остаток, расход "
            "уменьшает. "
            "Расход сверх остатка не проводится. Многострочный документ "
            "проводится целиком: ошибка в одной строке отменяет весь "
            "документ.</p>"
            "<h2>Исправление ошибок</h2><p>В журнале выберите операцию и "
            "нажмите "
            "«Отменить». В историю добавится обратная запись. Для пересчёта "
            "используйте инвентаризацию и укажите фактическое количество.</p>"
            "<h2>Файлы</h2><p>Каталог импортируется из CSV UTF-8 с "
            "разделителем ;. "
            "Перед импортом показан список ошибок. Отчёты сохраняются в "
            "TXT и CSV. "
            "Текстовые заметки можно открыть, изменить и сохранить "
            "отдельно.</p>"
            "<h2>Данные</h2><p>Все изменения сохраняются сразу. Резервная "
            "копия "
            "создаётся через меню «Файл». Цены указаны в рублях, количество "
            "поддерживает до трёх знаков после запятой.</p>"
            "<h2>Клавиши</h2><p>Ctrl+N — товар · Ctrl+M — операция · "
            "F5 — обновить · F1 — справка.</p>"
        )
        layout.addWidget(browser)
        controls = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        controls.rejected.connect(self.reject)
        layout.addWidget(controls)
