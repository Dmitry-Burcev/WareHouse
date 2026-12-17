"""Печатные отчёты с выбором дат и экспортом в TXT и CSV."""

# Зависимости модуля: подключаем стандартные инструменты, компоненты Qt и используемые части
# проекта.
from pathlib import Path

from PyQt6.QtCore import QDate
from PyQt6.QtPrintSupport import QPrintDialog, QPrinter, QPrintPreviewDialog
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QTextBrowser,
)

from .domain import ValidationError
from .files import CsvService, write_text
from .reports import ReportService
from .ui_common import Page, ui_action
from .widgets import button, label


class ReportPage(Page):
    # Подготовка объекта: сохраняем зависимости и создаём необходимые данные и элементы
    # интерфейса.
    def __init__(self, database, parent=None):
        super().__init__(
            database,
            "Отчёты",
            "Остатки и движение: просмотр, печать и выгрузка для работы.",
            parent,
        )
        self.reports = ReportService(database)
        self.heading_actions.addWidget(button("Сохранить TXT", self.save_txt))
        toolbar = QHBoxLayout()
        self.kind = QComboBox()
        self.kind.addItems(["Остатки на складе", "Журнал движения"])
        self.low = QCheckBox("Только для пополнения")
        self.start = QDateEdit(QDate.currentDate().addDays(-30))
        self.finish = QDateEdit(QDate.currentDate())
        for field in (self.start, self.finish):
            field.setCalendarPopup(True)
            field.setDisplayFormat("dd.MM.yyyy")
            field.dateChanged.connect(self.refresh)
        self.kind.currentIndexChanged.connect(self.refresh)
        self.low.toggled.connect(self.refresh)
        toolbar.addWidget(self.kind)
        toolbar.addWidget(self.low)
        toolbar.addStretch()
        toolbar.addWidget(self.start)
        toolbar.addWidget(label("—"))
        toolbar.addWidget(self.finish)
        self.layout.addLayout(toolbar)
        self.preview = QTextBrowser()
        self.layout.addWidget(self.preview, 1)
        buttons = QHBoxLayout()
        buttons.addWidget(button("Экспорт CSV", self.save_csv, True))
        buttons.addWidget(
            button("Предпросмотр печати", self.print_preview, True)
        )
        buttons.addWidget(button("Печать…", self.print_report, True))
        buttons.addStretch()
        self.layout.addLayout(buttons)
        self.report_text = ""
        self.refresh()

    # Период отчёта: получаем начальную и конечную даты из полей интерфейса.
    def dates(self):
        return self.start.date().toString(
            "yyyy-MM-dd"
        ), self.finish.date().toString("yyyy-MM-dd")

    # Заново получаем данные и заполняем элементы этой страницы.
    def refresh(self):
        if not hasattr(self, "preview"):
            return
        stock = self.kind.currentIndex() == 0
        self.start.setEnabled(not stock)
        self.finish.setEnabled(not stock)
        self.low.setEnabled(stock)
        if stock:
            self.report_text = self.reports.stock_text(self.low.isChecked())
            self.preview.setHtml(self.reports.stock_html(self.low.isChecked()))
        else:
            start, finish = self.dates()
            if start > finish:
                self.report_text = (
                    "Начало периода должно быть не позже окончания."
                )
            else:
                self.report_text = self.reports.movements_text(start, finish)
            self.preview.setPlainText(self.report_text)

    # Текстовый отчёт: выбираем путь и сохраняем сформированное содержимое в TXT.
    @ui_action
    def save_txt(self):
        self.refresh()
        path, _ = QFileDialog.getSaveFileName(
            self, "Сохранить отчёт", "warehouse_report.txt", "Текст (*.txt)"
        )
        if path:
            write_text(Path(path), self.report_text)
            self.notice.emit("Текстовый отчёт сохранён.")

    # Табличный отчёт: выбираем файл и выгружаем данные в CSV.
    @ui_action
    def save_csv(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Экспорт отчёта", "warehouse_report.csv", "CSV (*.csv)"
        )
        if not path:
            return
        if self.kind.currentIndex() == 0:
            rows = self.db.products()
            if self.low.isChecked():
                rows = [
                    p for p in rows if p["stock_milli"] <= p["minimum_milli"]
                ]
            count = CsvService.export_catalog(Path(path), rows)
        else:
            start, finish = self.dates()
            if start > finish:
                raise ValidationError("Начало периода позже окончания.")
            count = self.reports.export_movements(Path(path), start, finish)
        self.notice.emit(f"CSV сохранён. Записей: {count}.")

    # Предпросмотр печати: показываем сформированный документ перед печатью.
    @ui_action
    def print_preview(self):
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        dialog = QPrintPreviewDialog(printer, self)
        dialog.paintRequested.connect(self.preview.document().print)
        dialog.exec()

    # Печать отчёта: выбираем принтер и отправляем подготовленный документ.
    @ui_action
    def print_report(self):
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        dialog = QPrintDialog(printer, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.preview.document().print(printer)
