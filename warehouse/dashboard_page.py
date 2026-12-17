"""Обзор склада с актуальными показателями запасов и графиком активности."""

# Зависимости модуля: подключаем стандартные инструменты, компоненты Qt и используемые части
# проекта.
from PyQt6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QSplitter,
    QVBoxLayout,
)

from .domain import price_text, quantity_text
from .reports import ReportService
from .ui_common import Page
from .widgets import ActivityChart, MetricCard, RecordTable, label


class DashboardPage(Page):
    # Подготовка объекта: сохраняем зависимости и создаём необходимые данные и элементы
    # интерфейса.
    def __init__(self, database, parent=None):
        super().__init__(
            database,
            "Обзор склада",
            "Главное на сегодня: остатки, движение и товары для пополнения.",
            parent,
        )
        self.reports = ReportService(database)
        self.badge = label("ОСНОВНОЙ СКЛАД", "Badge")
        self.heading_actions.addWidget(self.badge)
        # Карточки показателей: создаём количество товаров, стоимость, низкие остатки и
        # операции за сегодня.
        cards = QGridLayout()
        self.product_card = MetricCard(
            "ТОВАРОВ В КАТАЛОГЕ", "активных карточек"
        )
        self.value_card = MetricCard(
            "СТОИМОСТЬ ЗАПАСОВ", "по текущей закупочной цене"
        )
        self.low_card = MetricCard(
            "ТРЕБУЮТ ПОПОЛНЕНИЯ", "достигли минимального остатка"
        )
        self.today_card = MetricCard(
            "ОПЕРАЦИЙ СЕГОДНЯ", "записей в журнале движения"
        )
        for column, card in enumerate(
            [
                self.product_card,
                self.value_card,
                self.low_card,
                self.today_card,
            ]
        ):
            cards.addWidget(card, 0, column)
        self.layout.addLayout(cards)
        # Активность: создаём область графика с приходами и расходами за 14 дней.
        graph_card = QFrame()
        graph_card.setObjectName("Card")
        graph_card.setFixedHeight(275)
        box = QVBoxLayout(graph_card)
        box.setContentsMargins(18, 16, 18, 12)
        chart_header = QHBoxLayout()
        chart_header.addWidget(label("Активность за 14 дней", "Subheading"))
        chart_header.addStretch()
        chart_header.addWidget(
            label("● Приход    ● Расход · число операций", "Muted")
        )
        box.addLayout(chart_header)
        self.chart = ActivityChart()
        self.chart.setFixedHeight(195)
        box.addWidget(self.chart)
        self.layout.addWidget(graph_card)
        self.layout.addWidget(label("Пора пополнить", "Subheading"))
        split = QSplitter()
        # Таблицы обзора: показываем товары для пополнения и стоимость остатков по категориям.
        self.low_table = RecordTable(
            [
                ("sku", "Артикул", None),
                ("name", "Товар", None),
                ("stock_milli", "Остаток", quantity_text),
                ("minimum_milli", "Минимум", quantity_text),
                ("supplier", "Поставщик", None),
            ]
        )
        split.addWidget(self.low_table)
        self.categories = RecordTable(
            [
                ("category", "Категория", None),
                ("value", "Стоимость", price_text),
            ]
        )
        split.addWidget(self.categories)
        split.setSizes([760, 300])
        self.layout.addWidget(split, 1)
        # Пустой склад: подготавливаем подсказку о первых товарах и загружаем начальные
        # показатели.
        self.empty = label(
            "Добавьте товары и проведите первый приход — показатели "
            "обновятся автоматически.",
            "Muted",
            True,
        )
        self.layout.addWidget(self.empty)
        self.refresh()

    # Заново получаем данные и заполняем элементы этой страницы.
    def refresh(self):
        summary = self.reports.summary()
        self.badge.setText(self.db.setting("warehouse_name", "Основной склад"))
        self.product_card.update_value(summary["products"])
        self.value_card.update_value(price_text(summary["value_cents"]))
        self.low_card.update_value(summary["low"])
        self.today_card.update_value(summary["today"])
        self.low_table.set_rows(summary["low_products"])
        self.categories.set_rows(
            [
                {"category": category, "value": value}
                for category, value in self.reports.category_values()
            ]
        )
        self.chart.set_values(self.reports.activity())
        self.empty.setVisible(summary["products"] == 0)
