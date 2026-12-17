"""Отдельная учебная галерея стандартных элементов интерфейса Qt."""

# Зависимости модуля: подключаем стандартные инструменты, компоненты Qt и используемые части
# проекта.
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QStandardItem, QStandardItemModel
from PyQt6.QtWidgets import (
    QColumnView,
    QCommandLinkButton,
    QDialog,
    QDialogButtonBox,
    QErrorMessage,
    QFormLayout,
    QHBoxLayout,
    QKeySequenceEdit,
    QLabel,
    QListView,
    QMdiArea,
    QMdiSubWindow,
    QScrollArea,
    QScrollBar,
    QSizeGrip,
    QStackedWidget,
    QTabWidget,
    QTextEdit,
    QToolBar,
    QTreeView,
    QVBoxLayout,
    QWidget,
)

from .widgets import button, label


class WidgetGallery(QDialog):
    """Дополнительные виджеты имеют свою собственную демонстрацию, вне складских потоков."""

    # Подготовка объекта: сохраняем зависимости и создаём необходимые данные и элементы
    # интерфейса.
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Галерея виджетов Qt")
        self.resize(850, 620)
        layout = QVBoxLayout(self)
        layout.addWidget(
            label("Дополнительные элементы интерфейса", "Subheading")
        )
        layout.addWidget(
            label(
                "Учебная форма. Основные виджеты уже используются в "
                "разделах склада; "
                "здесь можно попробовать дополнительные модели "
                "представления и окна.",
                "Muted",
                True,
            )
        )
        tabs = QTabWidget()
        tabs.addTab(self.build_views(), "Представления данных")
        tabs.addTab(self.build_editor(), "Редактор и команды")
        tabs.addTab(self.build_mdi(), "Вложенные окна")
        layout.addWidget(tabs, 1)
        footer = QHBoxLayout()
        footer.addWidget(
            label("Изменения здесь не влияют на данные склада.", "Muted")
        )
        footer.addStretch()
        controls = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        controls.rejected.connect(self.reject)
        footer.addWidget(controls)
        footer.addWidget(QSizeGrip(self))
        layout.addLayout(footer)

    # Примеры представлений: создаём демонстрационные списки, деревья и таблицы Qt.
    def build_views(self):
        container = QWidget()
        layout = QVBoxLayout(container)
        model = QStandardItemModel(self)
        model.setHorizontalHeaderLabels(["Складская структура"])
        for zone in ("Упаковка", "Инструменты", "Оборудование"):
            item = QStandardItem(zone)
            for shelf in ("Стеллаж 01", "Стеллаж 02"):
                child = QStandardItem(shelf)
                child.appendRow(QStandardItem("Ячейка A"))
                child.appendRow(QStandardItem("Ячейка B"))
                item.appendRow(child)
            model.appendRow(item)
        layout.addWidget(label("Одна модель в трёх представлениях", "Muted"))
        row = QHBoxLayout()
        for title, view_type in (
            ("Список · QListView", QListView),
            ("Дерево · QTreeView", QTreeView),
            ("Колонки · QColumnView", QColumnView),
        ):
            column = QVBoxLayout()
            column.addWidget(label(title))
            view = view_type()
            view.setModel(model)
            if isinstance(view, QTreeView):
                view.expandToDepth(0)
            column.addWidget(view)
            row.addLayout(column)
        layout.addLayout(row)
        return container

    # Пример редактора: создаём область текста и элементы управления редактированием.
    def build_editor(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        toolbar = QToolBar("Форматирование")
        editor = QTextEdit()
        editor.setHtml(
            "<h2>Заметка о поставке</h2><p>Выделите текст и попробуйте "
            "форматирование.</p>"
        )
        bold = toolbar.addAction("Жирный")
        bold.setCheckable(True)
        bold.toggled.connect(
            lambda enabled: editor.setFontWeight(700 if enabled else 400)
        )
        italic = toolbar.addAction("Курсив")
        italic.setCheckable(True)
        italic.toggled.connect(editor.setFontItalic)
        toolbar.addSeparator()
        toolbar.addAction("Отменить").triggered.connect(editor.undo)
        toolbar.addAction("Повторить").triggered.connect(editor.redo)
        layout.addWidget(toolbar)
        layout.addWidget(editor, 1)
        form = QFormLayout()
        shortcut = QKeySequenceEdit()
        shortcut.setToolTip("Поле демонстрирует ввод сочетаний клавиш")
        form.addRow("Сочетание клавиш", shortcut)
        scroll = QScrollBar(Qt.Orientation.Horizontal)
        scroll.setRange(8, 30)
        scroll.setValue(12)
        scroll.valueChanged.connect(editor.setFontPointSize)
        form.addRow("Размер текста", scroll)
        layout.addLayout(form)
        command = QCommandLinkButton(
            "Показать сообщение",
            "Стандартный QErrorMessage в демонстрационной форме",
        )
        command.clicked.connect(self.show_error_example)
        layout.addWidget(command)
        return page

    # Учебная ошибка: показываем пример сообщения пользователю.
    def show_error_example(self):
        dialog = QErrorMessage(self)
        dialog.setWindowTitle("Демонстрация сообщения")
        dialog.showMessage(
            "Пример сообщения. Это демонстрация виджета, а не ошибка склада."
        )
        dialog.exec()

    # Дочерние окна: создаём учебную рабочую область с несколькими внутренними окнами.
    def build_mdi(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        area = QMdiArea()
        for number in (1, 2):
            subwindow = QMdiSubWindow()
            subwindow.setWindowTitle(f"Вложенная форма {number}")
            content = QWidget()
            inner = QVBoxLayout(content)
            stack = QStackedWidget()
            stack.addWidget(QLabel("Первая страница"))
            stack.addWidget(QLabel("Вторая страница"))
            inner.addWidget(stack)
            switch = button("Переключить страницу", secondary=True)
            switch.clicked.connect(
                lambda checked=False, current=stack: current.setCurrentIndex(
                    1 - current.currentIndex()
                )
            )
            inner.addWidget(switch)
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setWidget(content)
            subwindow.setWidget(scroll)
            area.addSubWindow(subwindow)
            subwindow.resize(300, 220)
            subwindow.show()
        controls = QHBoxLayout()
        controls.addWidget(
            button("Расположить рядом", area.tileSubWindows, True)
        )
        controls.addWidget(button("Каскадом", area.cascadeSubWindows, True))
        controls.addStretch()
        layout.addLayout(controls)
        layout.addWidget(area, 1)
        return page
