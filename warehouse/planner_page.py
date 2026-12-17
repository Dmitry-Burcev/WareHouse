"""Задачи в календаре, вместимость палет и калькулятор пополнения запасов."""

# Зависимости модуля: подключаем стандартные инструменты, компоненты Qt и используемые части
# проекта.
from PyQt6.QtCore import Qt, QTime
from PyQt6.QtWidgets import (
    QCalendarWidget,
    QComboBox,
    QDial,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLCDNumber,
    QListWidget,
    QListWidgetItem,
    QProgressBar,
    QScrollArea,
    QSlider,
    QSpinBox,
    QSplitter,
    QTabWidget,
    QTimeEdit,
    QToolBox,
    QVBoxLayout,
    QWidget,
)

from .dialogs import decimal_box
from .domain import ValidationError
from .tasks import TaskService
from .ui_common import Page, ui_action
from .widgets import button, label, search_field


class PlannerPage(Page):
    # Подготовка объекта: сохраняем зависимости и создаём необходимые данные и элементы
    # интерфейса.
    def __init__(self, database, parent=None):
        super().__init__(
            database,
            "Планирование",
            "Дела на день, загрузка стеллажей и расчёт запаса.",
            parent,
        )
        self.tasks = TaskService(database)
        self.tabs = QTabWidget()
        self.layout.addWidget(self.tabs, 1)
        self.build_calendar()
        self.build_calculators()
        self.load_tasks()

    # Календарь задач: создаём выбор даты, список задач и действия добавления и удаления.
    def build_calendar(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        split = QSplitter()
        self.calendar = QCalendarWidget()
        self.calendar.setGridVisible(True)
        self.calendar.selectionChanged.connect(self.load_tasks)
        split.addWidget(self.calendar)
        right = QWidget()
        box = QVBoxLayout(right)
        self.task_list = QListWidget()
        self.task_list.itemChanged.connect(self.task_checked)
        box.addWidget(label("Задачи на выбранный день", "Subheading"))
        box.addWidget(self.task_list, 1)
        self.progress = QProgressBar()
        self.progress.setFormat("Выполнено %v из %m")
        box.addWidget(self.progress)
        box.addWidget(
            button("Удалить выбранную задачу", self.delete_task, True)
        )
        split.addWidget(right)
        layout.addWidget(split, 1)
        form = QHBoxLayout()
        self.task_name = search_field("Например: принять поставку упаковки")
        self.time = QTimeEdit(QTime(9, 0))
        self.time.setDisplayFormat("HH:mm")
        self.priority = QComboBox()
        self.priority.addItems(["Обычная", "Важная", "Срочная"])
        form.addWidget(self.task_name, 1)
        form.addWidget(self.time)
        form.addWidget(self.priority)
        form.addWidget(button("Добавить задачу", self.add_task))
        layout.addLayout(form)
        self.tabs.addTab(page, "Календарь и задачи")

    # Калькуляторы: создаём поля вместимости склада и параметров пополнения запасов.
    def build_calculators(self):
        tools = QToolBox()
        capacity = QWidget()
        box = QVBoxLayout(capacity)
        box.addWidget(
            label(
                "Ручная оценка загрузки склада в паллетоместах.", "Muted", True
            )
        )
        form = QFormLayout()
        self.capacity = QSpinBox()
        self.capacity.setRange(1, 10000)
        self.capacity.setValue(self.db.setting("pallet_capacity", 100))
        self.dial = QDial()
        self.dial.setNotchesVisible(True)
        self.dial.setRange(0, self.capacity.value())
        self.dial.setValue(
            min(self.capacity.value(), self.db.setting("pallet_used", 0))
        )
        self.dial.setMaximumSize(150, 150)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, self.capacity.value())
        self.slider.setValue(self.dial.value())
        self.slider.valueChanged.connect(self.dial.setValue)
        self.dial.valueChanged.connect(self.slider.setValue)
        self.dial.valueChanged.connect(self.update_capacity)
        self.capacity.valueChanged.connect(self.capacity_changed)
        self.capacity_progress = QProgressBar()
        self.free_lcd = QLCDNumber(5)
        self.free_lcd.setSegmentStyle(QLCDNumber.SegmentStyle.Flat)
        form.addRow("Всего паллетомест", self.capacity)
        form.addRow("Занято (регулятор)", self.dial)
        form.addRow("Занято (шкала)", self.slider)
        form.addRow("Загрузка", self.capacity_progress)
        form.addRow("Свободно", self.free_lcd)
        box.addLayout(form)
        box.addWidget(button("Сохранить загрузку", self.save_capacity))
        box.addStretch()
        tools.addItem(capacity, "Загрузка склада")
        reorder = QGroupBox("Запас на время поставки")
        form = QFormLayout(reorder)
        self.usage = decimal_box()
        self.usage.setValue(10)
        self.days = QSpinBox()
        self.days.setRange(1, 365)
        self.days.setValue(7)
        self.reserve = QSpinBox()
        self.reserve.setRange(0, 200)
        self.reserve.setSuffix(" %")
        self.reserve.setValue(20)
        self.result = label("", "Subheading")
        for control in (self.usage, self.days, self.reserve):
            control.valueChanged.connect(self.calculate_reorder)
        form.addRow("Средний расход за день", self.usage)
        form.addRow("Поставка, дней", self.days)
        form.addRow("Страховой запас", self.reserve)
        form.addRow("Рекомендуемый минимум", self.result)
        form.addRow(
            label(
                "Расчёт: расход × дни × (1 + запас / 100). Результат "
                "задаётся в единицах товара.",
                "Muted",
                True,
            )
        )
        tools.addItem(reorder, "Расчёт минимального остатка")
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(tools)
        self.tabs.addTab(scroll, "Инструменты склада")
        self.update_capacity()
        self.calculate_reorder()

    # Задачи выбранного дня: читаем записи из базы и показываем приоритет и выполнение.
    def load_tasks(self):
        if not hasattr(self, "task_list"):
            return
        day = self.calendar.selectedDate().toString("yyyy-MM-dd")
        rows = self.tasks.for_day(day)
        self.task_list.blockSignals(True)
        self.task_list.clear()
        for row in rows:
            prefix = {1: "", 2: "! ", 3: "!! "}[row["priority"]]
            item = QListWidgetItem(
                f"{row['due_at'][11:16]}  {prefix}{row['title']}"
            )
            item.setData(Qt.ItemDataRole.UserRole, row["id"])
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(
                Qt.CheckState.Checked
                if row["done"]
                else Qt.CheckState.Unchecked
            )
            self.task_list.addItem(item)
        self.task_list.blockSignals(False)
        self.progress.setRange(0, max(1, len(rows)))
        self.progress.setValue(sum(row["done"] for row in rows))
        self.progress.setFormat(
            "Нет задач" if not rows else "Выполнено %v из %m"
        )

    # Новая задача: собираем название, дату и приоритет, сохраняем запись и обновляем список.
    @ui_action
    def add_task(self):
        day = self.calendar.selectedDate().toString("yyyy-MM-dd")
        time = self.time.time().toString("HH:mm:ss")
        self.tasks.add(
            self.task_name.text(),
            day + " " + time,
            self.priority.currentIndex() + 1,
        )
        self.task_name.clear()
        self.load_tasks()
        self.notice.emit("Задача добавлена.")

    # Выполнение задачи: сохраняем изменённое состояние флажка в базе.
    def task_checked(self, item):
        self.tasks.mark_done(
            item.data(Qt.ItemDataRole.UserRole),
            item.checkState() == Qt.CheckState.Checked,
        )
        self.load_tasks()

    # Удаление задачи: удаляем выбранную запись и перечитываем список.
    @ui_action
    def delete_task(self):
        item = self.task_list.currentItem()
        if item is None:
            raise ValidationError("Сначала выберите задачу.")
        self.tasks.delete(item.data(Qt.ItemDataRole.UserRole))
        self.load_tasks()

    # Изменение вместимости: обрабатываем ввод и обновляем связанные показатели.
    def capacity_changed(self):
        self.dial.setMaximum(self.capacity.value())
        self.slider.setMaximum(self.capacity.value())
        self.update_capacity()

    # Заполнение склада: пересчитываем отображение занятой и доступной вместимости.
    def update_capacity(self):
        self.capacity_progress.setRange(0, self.capacity.value())
        self.capacity_progress.setValue(self.dial.value())
        self.free_lcd.display(self.capacity.value() - self.dial.value())

    # Сохранение вместимости: записываем введённые параметры в настройки склада.
    @ui_action
    def save_capacity(self):
        self.db.save_setting("pallet_capacity", self.capacity.value())
        self.db.save_setting("pallet_used", self.dial.value())
        self.notice.emit("Загрузка сохранена.")

    # Рассчитываем рекомендуемое пополнение по введённым параметрам.
    def calculate_reorder(self):
        value = (
            self.usage.value()
            * self.days.value()
            * (1 + self.reserve.value() / 100)
        )
        self.result.setText(f"{value:.3f}")
