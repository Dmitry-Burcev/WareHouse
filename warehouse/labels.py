"""Печатные этикетки для проведённых операций расхода."""

# Зависимости модуля: подключаем стандартные инструменты, компоненты Qt и используемые части
# проекта.
from html import escape

from PyQt6.QtCore import QMarginsF, QSizeF
from PyQt6.QtGui import QPageLayout, QPageSize, QTextDocument
from PyQt6.QtPrintSupport import QPrinter, QPrintPreviewDialog

from .domain import price_text, quantity_text, stock_value


# Содержимое этикетки: формируем HTML расходной операции и экранируем вставляемый текст.
def expense_label_html(row):
    name = escape(row["name"])
    sku = escape(row["sku"])
    unit = escape(row["unit"])
    date = escape(row["occurred_at"])
    quantity = quantity_text(abs(row["delta_milli"]))
    price = price_text(row["price_cents"])
    total = price_text(
        stock_value(row["price_cents"], abs(row["delta_milli"]))
    )
    return (
        '<html><body style="font-family: sans-serif; font-size: 9pt">'
        f'<h3 style="margin: 0 0 4px">Расход №{int(row["id"])}</h3>'
        f"<b>{name}</b><br>Артикул: {sku}<br>"
        f"Количество: {quantity} {unit}<br>"
        f"Цена за единицу: {price}<br>"
        f"<b>Общая стоимость: {total}</b><br>{date}"
        "</body></html>"
    )


# Печать этикетки: получаем расходную операцию и передаём её документ на печать.
def print_expense_label(row, parent=None):
    printer = QPrinter(QPrinter.PrinterMode.HighResolution)
    printer.setPageSize(QPageSize(QSizeF(80, 50), QPageSize.Unit.Millimeter))
    printer.setPageMargins(QMarginsF(3, 3, 3, 3), QPageLayout.Unit.Millimeter)
    document = QTextDocument()
    document.setHtml(expense_label_html(row))
    preview = QPrintPreviewDialog(printer, parent)
    preview.setWindowTitle(f"Этикетка расхода №{row['id']} — 80 × 50 мм")
    preview.paintRequested.connect(document.print)
    preview.exec()
