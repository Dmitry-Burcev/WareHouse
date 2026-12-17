"""Текстовые заметки склада с сохранением в TXT-файлы."""

# Зависимости модуля: подключаем стандартные инструменты, компоненты Qt и используемые части
# проекта.
from pathlib import Path

from PyQt6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QMessageBox,
    QPlainTextEdit,
)

from .files import read_text, write_text
from .ui_common import Page, ui_action
from .widgets import button, label


class NotesPage(Page):
    # Подготовка объекта: сохраняем зависимости и создаём необходимые данные и элементы
    # интерфейса.
    def __init__(self, database, directory, parent=None):
        super().__init__(
            database,
            "Заметки",
            "Инструкции кладовщику, списки дел и заметки в обычном TXT-файле.",
            parent,
        )
        self.path = Path(directory) / "warehouse_notes.txt"
        self.heading_actions.addWidget(button("Сохранить", self.save))
        toolbar = QHBoxLayout()
        toolbar.addWidget(button("Новый файл", self.new_file, True))
        toolbar.addWidget(button("Открыть TXT…", self.open_file, True))
        toolbar.addWidget(button("Сохранить как…", self.save_as, True))
        toolbar.addStretch()
        self.layout.addLayout(toolbar)
        self.editor = QPlainTextEdit()
        self.editor.setPlaceholderText(
            "Например: проверить поставку в зоне B перед закрытием склада…"
        )
        self.layout.addWidget(self.editor, 1)
        self.info = label("", "Muted")
        self.layout.addWidget(self.info)
        self.editor.textChanged.connect(self.update_status)
        if self.path.exists():
            self.editor.setPlainText(read_text(self.path))
        self.editor.document().setModified(False)
        self.update_status()

    # Состояние заметки: обновляем сведения о тексте и наличии несохранённых изменений.
    def update_status(self):
        text = self.editor.toPlainText()
        changed = (
            " · Есть несохранённые изменения"
            if self.editor.document().isModified()
            else ""
        )
        filename = self.path.name if self.path else "Новый документ"
        self.info.setText(f"{filename} · Символов: {len(text)}{changed}")

    # Защита заметок: перед закрытием предлагаем сохранить изменённый текст.
    def can_close(self):
        if not self.editor.document().isModified():
            return True
        answer = QMessageBox.question(
            self,
            "Сохранить заметки?",
            "В заметках есть несохранённые изменения.",
            QMessageBox.StandardButton.Save
            | QMessageBox.StandardButton.Discard
            | QMessageBox.StandardButton.Cancel,
        )
        if answer == QMessageBox.StandardButton.Cancel:
            return False
        if answer == QMessageBox.StandardButton.Save:
            self.save()
            return not self.editor.document().isModified()
        return True

    # Новая заметка: проверяем несохранённые изменения и очищаем редактор.
    @ui_action
    def new_file(self):
        if self.can_close():
            self.editor.clear()
            self.path = None
            self.editor.document().setModified(False)
            self.update_status()

    # Открытие заметки: выбираем TXT-файл и загружаем его содержимое в редактор.
    @ui_action
    def open_file(self):
        if not self.can_close():
            return
        path, _ = QFileDialog.getOpenFileName(
            self, "Открыть заметки", "", "Текст (*.txt)"
        )
        if path:
            text = read_text(Path(path))
            self.path = Path(path)
            self.editor.setPlainText(text)
            self.editor.document().setModified(False)
            self.update_status()

    # Сохранение заметки: записываем текст в текущий файл или запрашиваем новый путь.
    @ui_action
    def save(self):
        if self.path is None:
            self.save_as()
            return
        write_text(self.path, self.editor.toPlainText())
        self.editor.document().setModified(False)
        self.update_status()
        self.notice.emit("TXT-заметки сохранены.")

    # Сохранить как: выбираем путь TXT-файла и сохраняем заметку.
    @ui_action
    def save_as(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Сохранить заметки", "notes.txt", "Текст (*.txt)"
        )
        if path:
            write_text(Path(path), self.editor.toPlainText())
            self.path = Path(path)
            self.editor.document().setModified(False)
            self.update_status()
            self.notice.emit("TXT-файл сохранён.")
