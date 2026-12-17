"""Общая логика страниц и отображение ошибок пользователю."""

# Зависимости модуля: подключаем стандартные инструменты, компоненты Qt и используемые части
# проекта.
import functools
import logging

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QHBoxLayout, QMessageBox, QVBoxLayout, QWidget

from .domain import ValidationError
from .widgets import label


# Создаём обёртку обработчика, которая показывает ошибки пользователю.
def ui_action(method):
    """Не допускать, чтобы неудачное действие кнопки завершало цикл обработки событий Qt."""

    # Защищённый вызов: выполняем обработчик и преобразуем ошибки в сообщения пользователю.
    @functools.wraps(method)
    def wrapped(self, *_signal_arguments):
        try:
            return method(self)
        except ValidationError as error:
            QMessageBox.warning(self, "Проверьте данные", str(error))
        except OSError as error:
            logging.exception("File operation failed")
            QMessageBox.warning(self, "Не удалось открыть файл", str(error))
        except Exception as error:
            logging.exception("Action failed: %s", method.__name__)
            QMessageBox.critical(self, "Операция не выполнена", str(error))
        return None

    return wrapped


class Page(QWidget):
    changed = pyqtSignal()
    notice = pyqtSignal(str)

    # Подготовка объекта: сохраняем зависимости и создаём необходимые данные и элементы
    # интерфейса.
    def __init__(self, database, title, subtitle, parent=None):
        super().__init__(parent)
        self.db = database
        self.setObjectName("Page")
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(28, 22, 28, 22)
        self.layout.setSpacing(16)
        self.layout.addWidget(
            label("WAREHOUSE DESK / РАБОЧЕЕ ПРОСТРАНСТВО", "Eyebrow")
        )
        heading = QHBoxLayout()
        heading.addWidget(label(title, "Heading"))
        heading.addStretch()
        self.heading_actions = heading
        self.layout.addLayout(heading)
        self.layout.addWidget(label(subtitle, "Muted", True))

    # Заново получаем данные и заполняем элементы этой страницы.
    def refresh(self):
        """Override in pages that display persisted data."""

    # Выбор записи: получаем строку таблицы или сообщаем, что сначала нужен выбор.
    def require_selection(self, table):
        selected = table.selected_record()
        if selected is None:
            raise ValidationError("Сначала выберите строку в таблице.")
        return selected

    # Отправляем сигнал об изменении данных и сообщение об успешном действии.
    def completed(self, message):
        self.changed.emit()
        self.notice.emit(message)
