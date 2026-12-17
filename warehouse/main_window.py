"""Главное окно приложения, навигация, меню и общие команды."""

# Зависимости модуля: подключаем стандартные инструменты, компоненты Qt и используемые части
# проекта.
from pathlib import Path

from PyQt6.QtCore import QByteArray, QDateTime, Qt, QTimer
from PyQt6.QtGui import QAction, QIcon, QKeySequence
from PyQt6.QtWidgets import (
    QDockWidget,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QScrollArea,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .catalog_page import CatalogPage
from .config import VERSION, resource
from .dashboard_page import DashboardPage
from .demo import seed_demo
from .dialogs import HelpDialog, SettingsDialog
from .files import CsvService
from .gallery import WidgetGallery
from .movement_page import InventoryPage, MovementPage
from .notes_page import NotesPage
from .planner_page import PlannerPage
from .reference_page import ReferencePage
from .report_page import ReportPage
from .ui_common import ui_action
from .widgets import RecordTable, button, label


class MainWindow(QMainWindow):
    # Подготовка объекта: сохраняем зависимости и создаём необходимые данные и элементы
    # интерфейса.
    def __init__(self, database, design, directory):
        super().__init__()
        self.db = database
        self.design = design
        self.directory = Path(directory)
        self.setWindowTitle("Warehouse Desk — складской учёт")
        self.setWindowIcon(QIcon(str(resource("warehouse.svg"))))
        self.resize(1450, 930)
        self.setMinimumSize(1120, 720)
        container = QWidget()
        root = QHBoxLayout(container)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(215)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(8, 26, 8, 18)
        logo = label("")
        logo.setPixmap(self.windowIcon().pixmap(56, 56))
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        side.addWidget(logo)
        brand = label("WAREHOUSE\nDESK", "Brand")
        brand.setAlignment(Qt.AlignmentFlag.AlignCenter)
        side.addWidget(brand)
        caption = label("Склад под контролем")
        caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        side.addWidget(caption)
        side.addSpacing(22)
        # Навигация: создаём левое меню разделов и кнопки общих действий.
        self.navigation = QListWidget()
        self.navigation.setObjectName("Navigation")
        self.navigation.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.navigation.addItems(
            [
                "01   Обзор",
                "02   Товары",
                "03   Движение",
                "04   Инвентаризация",
                "05   Справочники",
                "06   Отчёты",
                "07   Планирование",
                "08   Заметки",
            ]
        )
        side.addWidget(self.navigation, 1)
        side.addWidget(button("Пример склада", self.load_demo, True))
        side.addWidget(button("Настройки", self.settings, True))
        footer = label(f"v{VERSION}\nДанные на этом компьютере", wrap=True)
        footer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        side.addSpacing(12)
        side.addWidget(footer)
        root.addWidget(sidebar)
        # Страницы склада: создаём разделы, добавляем в переключаемый контейнер и связываем
        # сигналы обновления.
        self.stack = QStackedWidget()
        self.pages = [
            DashboardPage(database),
            CatalogPage(database),
            MovementPage(database),
            InventoryPage(database),
            ReferencePage(database),
            ReportPage(database),
            PlannerPage(database),
            NotesPage(database, directory),
        ]
        for page in self.pages:
            if isinstance(page, DashboardPage):
                scroll = QScrollArea()
                scroll.setWidgetResizable(True)
                scroll.setWidget(page)
                self.stack.addWidget(scroll)
            else:
                self.stack.addWidget(page)
            page.changed.connect(self.refresh_all)
            page.notice.connect(self.notify)
        root.addWidget(self.stack, 1)
        self.setCentralWidget(container)
        # Переключение разделов: номер выбранной строки определяет видимую страницу; начинаем с
        # обзора.
        self.navigation.currentRowChanged.connect(self.stack.setCurrentIndex)
        self.navigation.setCurrentRow(0)
        self.build_audit_dock()
        self.build_menus()
        # Фоновое обновление: создаём часы, таймер перечитывания данных и применяем сохранённые
        # настройки.
        self.status_clock = label("")
        self.statusBar().addPermanentWidget(self.status_clock)
        self.refresh_timer = QTimer(self)
        self.refresh_timer.timeout.connect(self.refresh_all)
        self.clock_timer = QTimer(self)
        self.clock_timer.timeout.connect(self.update_clock)
        self.clock_timer.start(1000)
        self.update_clock()
        self.apply_preferences()
        geometry = self.db.setting("window_geometry")
        if geometry and self.db.setting("remember_window", True):
            self.restoreGeometry(QByteArray.fromHex(geometry.encode("ascii")))
        self.notify("Готово к работе")

    # Команда меню: создаём действие, связываем обработчик и назначаем сочетание клавиш.
    def add_action(self, menu, title, callback, shortcut=None):
        action = QAction(title, self)
        action.triggered.connect(callback)
        if shortcut:
            action.setShortcut(QKeySequence(shortcut))
        menu.addAction(action)
        return action

    # Создаём меню и связываем команды с обработчиками.
    def build_menus(self):
        file_menu = self.menuBar().addMenu("Файл")
        self.add_action(
            file_menu, "Импорт товаров CSV…", self.pages[1].import_csv
        )
        self.add_action(file_menu, "Шаблон импорта CSV…", self.export_template)
        self.add_action(file_menu, "Резервная копия…", self.backup)
        file_menu.addSeparator()
        self.add_action(file_menu, "Выход", self.close, "Alt+F4")
        warehouse_menu = self.menuBar().addMenu("Склад")
        self.add_action(
            warehouse_menu, "Новый товар", self.pages[1].add_product, "Ctrl+N"
        )
        self.add_action(
            warehouse_menu,
            "Приход / расход",
            self.pages[2].add_operation,
            "Ctrl+M",
        )
        self.add_action(
            warehouse_menu, "Накладная", self.pages[2].add_document
        )
        self.add_action(
            warehouse_menu, "Обновить данные", self.refresh_all, "F5"
        )
        view_menu = self.menuBar().addMenu("Вид")
        view_menu.addAction(self.audit_dock.toggleViewAction())
        self.add_action(view_menu, "Настройки оформления…", self.settings)
        help_menu = self.menuBar().addMenu("Справка")
        self.add_action(help_menu, "Как работать со складом", self.help, "F1")
        self.add_action(help_menu, "Галерея виджетов Qt", self.show_gallery)
        self.add_action(help_menu, "Проверить базу", self.check_database)
        self.add_action(help_menu, "О приложении", self.about)

    # Журнал действий: создаём выдвижную таблицу аудита и кнопку обновления данных.
    def build_audit_dock(self):
        self.audit_dock = QDockWidget("Последние действия", self)
        self.audit_dock.setObjectName("AuditDock")
        self.audit_table = RecordTable(
            [
                ("occurred_at", "Время", None),
                ("action", "Действие", None),
                ("details", "Подробности", None),
            ]
        )
        self.audit_dock.setWidget(self.audit_table)
        self.addDockWidget(
            Qt.DockWidgetArea.BottomDockWidgetArea, self.audit_dock
        )
        self.audit_dock.hide()
        self.audit_dock.visibilityChanged.connect(self.refresh_audit)
        refresh_button = QToolButton()
        refresh_button.setText("F5")
        refresh_button.setToolTip("Обновить данные (F5)")
        refresh_button.clicked.connect(self.refresh_all)
        self.statusBar().addPermanentWidget(refresh_button)

    # Обновление аудита: загружаем последние записи, когда панель журнала видима.
    def refresh_audit(self):
        if self.audit_dock.isVisible():
            self.audit_table.set_rows(self.db.audits(100))

    # Вызываем обновление каждой страницы и журнала действий.
    @ui_action
    def refresh_all(self):
        for page in self.pages:
            page.refresh()
        self.refresh_audit()
        self.statusBar().showMessage("Данные обновлены", 2500)

    # Уведомление: выводим переданное сообщение в строке состояния на ограниченное время.
    def notify(self, message):
        self.statusBar().showMessage(message, 10000)

    # Часы интерфейса: показываем текущую дату и время в строке состояния.
    def update_clock(self):
        self.status_clock.setText(
            QDateTime.currentDateTime().toString("dd MMMM yyyy  ·  HH:mm")
        )

    # Применяем сохранённую тему, шрифт и интервал обновления данных.
    def apply_preferences(self):
        self.design.apply(
            self.db.setting("dark", False),
            self.db.setting("accent", "#c7613c"),
            self.db.setting("font_size", 10),
            self.db.setting("font_family", "Segoe UI"),
        )
        seconds = self.db.setting("refresh_seconds", 30)
        self.refresh_timer.stop()
        if seconds:
            self.refresh_timer.start(seconds * 1000)

    # Настройки: открываем форму, сохраняем подтверждённые значения и применяем изменения.
    @ui_action
    def settings(self):
        from PyQt6.QtWidgets import QDialog

        dialog = SettingsDialog(self.db, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            for key, value in dialog.values().items():
                self.db.save_setting(key, value)
            self.apply_preferences()
            self.refresh_all()
            self.notify("Настройки сохранены")

    # Резервная копия: сохраняем содержимое базы в отдельный файл SQLite.
    @ui_action
    def backup(self):
        filename = (
            "warehouse_"
            + QDateTime.currentDateTime().toString("yyyyMMdd_HHmm")
            + ".sqlite3"
        )
        path, _ = QFileDialog.getSaveFileName(
            self, "Резервная копия", filename, "SQLite (*.sqlite3)"
        )
        if path:
            self.db.backup(Path(path))
            self.notify("Резервная копия сохранена")

    # Шаблон импорта: выбираем путь и сохраняем образец CSV для заполнения.
    @ui_action
    def export_template(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Шаблон каталога", "catalog_template.csv", "CSV (*.csv)"
        )
        if path:
            CsvService.write_template(Path(path))
            self.notify("Шаблон CSV сохранён")

    # Учебные данные: запрашиваем подтверждение, наполняем пустой склад и обновляем страницы.
    @ui_action
    def load_demo(self):
        answer = QMessageBox.question(
            self,
            "Учебный пример склада",
            "Добавить 12 примерных товаров и историю операций? Доступно "
            "для пустого каталога.",
        )
        if answer == QMessageBox.StandardButton.Yes:
            count = seed_demo(self.db)
            self.refresh_all()
            self.notify(f"Добавлено примерных товаров: {count}")

    # Справка: открываем окно с инструкцией по работе со складом.
    def help(self):
        HelpDialog(self).exec()

    # Галерея Qt: открываем отдельное окно с примерами элементов интерфейса.
    def show_gallery(self):
        WidgetGallery(self).exec()

    # Проверка базы: показываем целостность, ошибки связей и отрицательные остатки.
    @ui_action
    def check_database(self):
        result = self.db.health()
        message = (
            f"Целостность: {result['integrity']}\n"
            f"Ошибок связей: {result['foreign_key_errors']}\n"
            f"Отрицательных остатков: {result['negative_balances']}\n\n"
            f"Файл данных: {self.db.path}"
        )
        QMessageBox.information(self, "Состояние базы", message)

    # Сведения о программе: показываем название, версию и используемые технологии.
    def about(self):
        QMessageBox.about(
            self,
            "О Warehouse Desk",
            f"<h2>Warehouse Desk {VERSION}</h2>"
            "<p>Учёт товаров, движения и запасов.</p>"
            "<p>Python · PyQt6 · SQLite</p>"
            "<p>Логотип встроен в окно и исполняемый файл.</p>",
        )

    # Проверяем несохранённые заметки, сохраняем положение окна и завершаем таймеры.
    def closeEvent(self, event):  # noqa: N802
        if not self.pages[7].can_close():
            event.ignore()
            return
        if self.db.setting("remember_window", True):
            self.db.save_setting(
                "window_geometry", bytes(self.saveGeometry()).hex()
            )
        self.refresh_timer.stop()
        self.clock_timer.stop()
        event.accept()
