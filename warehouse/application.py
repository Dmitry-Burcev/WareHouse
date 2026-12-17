"""Подготовка и запуск приложения из Python и упакованного EXE-файла."""

# Зависимости модуля: подключаем стандартные инструменты, компоненты Qt и используемые части
# проекта.
import argparse
import json
import logging
import os
import sys
from pathlib import Path

from PyQt6.QtCore import QLibraryInfo, QLocale, QTimer, QTranslator
from PyQt6.QtGui import QFontDatabase, QIcon
from PyQt6.QtWidgets import QApplication, QMessageBox

from .config import APP_NAME, VERSION, data_directory, resource
from .design import Design
from .main_window import MainWindow
from .storage import Database


# Определяем и читаем диагностические параметры командной строки.
def arguments():
    parser = argparse.ArgumentParser(description="Warehouse Desk")
    parser.add_argument(
        "--diagnose", type=Path, help="Save startup diagnostics and exit."
    )
    parser.add_argument(
        "--screenshot", type=Path, help="Save the initial window image."
    )
    return parser.parse_args()


# Готовим среду Qt, открываем базу, показываем главное окно и запускаем обработку событий.
def main():
    # Начало запуска: читаем параметры, выбираем папку данных и настраиваем журнал
    # warehouse.log.
    options = arguments()
    directory = data_directory()
    logging.basicConfig(
        filename=directory / "warehouse.log",
        encoding="utf-8",
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    # Среда Qt: выбираем российские настройки, создаём приложение и при необходимости загружаем
    # шрифты.
    QLocale.setDefault(QLocale("ru_RU"))
    app = QApplication(sys.argv[:1])
    if not QFontDatabase.families():
        fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        for name in ("segoeui.ttf", "segoeuib.ttf", "segoeuil.ttf"):
            QFontDatabase.addApplicationFont(str(fonts / name))
    # Сведения о приложении: назначаем название, организацию, версию и значок окон.
    app.setApplicationName(APP_NAME)
    app.setOrganizationName("WarehouseDesk")
    app.setApplicationVersion(VERSION)
    app.setWindowIcon(QIcon(str(resource("warehouse.svg"))))
    # Перевод Qt: сначала ищем русский перевод в ресурсах, затем среди установленных переводов
    # Qt.
    translator = QTranslator(app)
    local_translation = resource("qtbase_ru.qm")
    loaded = translator.load(str(local_translation))
    if not loaded:
        translations = QLibraryInfo.path(
            QLibraryInfo.LibraryPath.TranslationsPath
        )
        translator.load("qtbase_ru", translations)
    app.installTranslator(translator)

    # Необработанные ошибки: записываем подробности в лог и показываем сообщение пользователю.
    def exception_handler(error_type, error, trace):
        logging.error("Unhandled error", exc_info=(error_type, error, trace))
        if not options.diagnose:
            QMessageBox.critical(
                None, "Ошибка приложения", f"Операция не выполнена.\n{error}"
            )

    # Открытие склада: подключаем обработчик ошибок, открываем базу, применяем оформление и
    # показываем окно.
    sys.excepthook = exception_handler
    try:
        database = Database(directory / "warehouse.sqlite3")
        design = Design(app)
        design.apply()
        window = MainWindow(database, design, directory)
        window.show()
    # Ошибка запуска: сохраняем подробности в журнал и сообщаем, почему склад не открылся.
    except Exception:
        logging.exception("Startup failed")
        if options.diagnose:
            raise
        QMessageBox.critical(
            None,
            "Не удалось открыть склад",
            f"Подробности записаны в {directory / 'warehouse.log'}",
        )
        return 1

    # Диагностический запуск: планируем отчёт и необязательный снимок с последующим выходом.
    if options.diagnose:

        # Диагностика запуска: проверяем окно и базу, сохраняем отчёт и при необходимости
        # снимок.
        def diagnose():
            window.resize(1450, 930)
            app.processEvents()
            report = {
                "version": VERSION,
                "ready": True,
                "pages": window.stack.count(),
                "logo_loaded": not window.windowIcon().isNull(),
                "database": database.health(),
                "database_path": str(database.path),
                "frozen": bool(getattr(sys, "frozen", False)),
            }
            if options.screenshot:
                window.grab().save(str(options.screenshot))
            options.diagnose.write_text(
                json.dumps(report, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            app.quit()

        QTimer.singleShot(500, diagnose)
    # Работа приложения: фиксируем запуск и передаём управление циклу событий Qt до закрытия
    # программы.
    logging.info("Application started, version %s", VERSION)
    return app.exec()
