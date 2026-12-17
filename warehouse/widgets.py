"""Общие таблицы на основе модели данных, карточки показателей и графики."""

# Зависимости модуля: подключаем стандартные инструменты, компоненты Qt и используемые части
# проекта.
from PyQt6.QtCore import (
    QAbstractTableModel,
    QModelIndex,
    QSortFilterProxyModel,
    Qt,
)
from PyQt6.QtGui import QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QGraphicsScene,
    QGraphicsView,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableView,
    QVBoxLayout,
)


# Создаём подпись, задаём имя для стилей и возможность переноса текста.
def label(text, name=None, wrap=False):
    widget = QLabel(text)
    if name:
        widget.setObjectName(name)
    widget.setWordWrap(wrap)
    return widget


# Создаём кнопку, настраиваем оформление и подключаем обработчик нажатия.
def button(text, callback=None, secondary=False):
    widget = QPushButton(text)
    widget.setProperty("secondary", secondary)
    if callback:
        widget.clicked.connect(callback)
    return widget


# Создаём поле поиска с подсказкой и кнопкой очистки.
def search_field(placeholder="Поиск по названию или артикулу…"):
    widget = QLineEdit()
    widget.setPlaceholderText(placeholder)
    widget.setClearButtonEnabled(True)
    widget.setMinimumWidth(180)
    return widget


class RecordModel(QAbstractTableModel):
    SORT_ROLE = Qt.ItemDataRole.UserRole.value + 1

    # Подготовка объекта: сохраняем зависимости и создаём необходимые данные и элементы
    # интерфейса.
    def __init__(self, columns, parent=None):
        super().__init__(parent)
        self.columns = columns
        self.rows = []

    # Возвращаем количество строк модели для таблицы Qt.
    def rowCount(self, parent=QModelIndex()):  # noqa: N802
        return 0 if parent.isValid() else len(self.rows)

    # Возвращаем количество столбцов модели для таблицы Qt.
    def columnCount(self, parent=QModelIndex()):  # noqa: N802
        return 0 if parent.isValid() else len(self.columns)

    # Возвращаем значение, форматирование или выравнивание запрошенной ячейки.
    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or index.row() >= len(self.rows):
            return None
        row = self.rows[index.row()]
        key, _, formatter = self.columns[index.column()]
        value = row.get(key)
        if role == self.SORT_ROLE:
            return value if value is not None else ""
        if role == Qt.ItemDataRole.DisplayRole:
            return formatter(value) if formatter else str(value or "—")
        if role == Qt.ItemDataRole.TextAlignmentRole:
            if isinstance(value, (int, float)):
                return (
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
                )
        if role == Qt.ItemDataRole.ToolTipRole:
            return str(value or "")
        return None

    # Возвращаем подпись нужного столбца таблицы.
    def headerData(self, section, orientation, role):  # noqa: N802
        if (
            role == Qt.ItemDataRole.DisplayRole
            and orientation == Qt.Orientation.Horizontal
        ):
            return self.columns[section][1]
        return None

    # Обновление модели: сообщаем Qt о полной замене строк таблицы.
    def replace(self, rows):
        self.beginResetModel()
        self.rows = list(rows)
        self.endResetModel()


class RecordTable(QTableView):
    # Подготовка объекта: сохраняем зависимости и создаём необходимые данные и элементы
    # интерфейса.
    def __init__(self, columns, parent=None):
        super().__init__(parent)
        self.records = RecordModel(columns, self)
        self.proxy = QSortFilterProxyModel(self)
        self.proxy.setSourceModel(self.records)
        self.proxy.setSortRole(RecordModel.SORT_ROLE)
        self.setModel(self.proxy)
        self.setSortingEnabled(True)
        self.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setAlternatingRowColors(True)
        self.setShowGrid(False)
        self.verticalHeader().setVisible(False)
        self.verticalHeader().setDefaultSectionSize(45)
        self.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.setMinimumHeight(140)

    # Заменяем записи таблицы и по возможности сохраняем выбранный товар.
    def set_rows(self, rows):
        current = self.selected_record()
        selected_id = current.get("id") if current else None
        self.records.replace(rows)
        if selected_id is not None:
            for index, row in enumerate(self.records.rows):
                if row.get("id") == selected_id:
                    proxy = self.proxy.mapFromSource(
                        self.records.index(index, 0)
                    )
                    self.selectRow(proxy.row())
                    break

    # Находим запись, соответствующую выбранной строке с учётом сортировки.
    def selected_record(self):
        index = self.currentIndex()
        if not index.isValid():
            return None
        source = self.proxy.mapToSource(index)
        if source.row() >= len(self.records.rows):
            return None
        return self.records.rows[source.row()]


class MetricCard(QFrame):
    # Подготовка объекта: сохраняем зависимости и создаём необходимые данные и элементы
    # интерфейса.
    def __init__(self, title, hint, parent=None):
        super().__init__(parent)
        self.setObjectName("Card")
        box = QVBoxLayout(self)
        box.setContentsMargins(20, 18, 20, 18)
        box.setSpacing(8)
        box.addWidget(label(title, "CardCaption"))
        self.value = label("0", "CardValue")
        box.addWidget(self.value)
        box.addWidget(label(hint, "Muted", True))

    # Преобразуем значение в текст и показываем его в карточке.
    def update_value(self, value):
        self.value.setText(str(value))


class ActivityChart(QGraphicsView):
    # Подготовка объекта: сохраняем зависимости и создаём необходимые данные и элементы
    # интерфейса.
    def __init__(self, parent=None):
        super().__init__(parent)
        self.chart_scene = QGraphicsScene(self)
        self.setScene(self.chart_scene)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setMinimumHeight(185)
        self.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.values = []

    # Данные графика: сохраняем новую последовательность и перерисовываем столбцы.
    def set_values(self, values):
        self.values = values
        self.draw_chart()

    # Изменение размера: пересчитываем график под новую область отображения.
    def resizeEvent(self, event):  # noqa: N802
        super().resizeEvent(event)
        self.draw_chart()

    # Очищаем сцену и рисуем столбцы активности с подписями и подсказками.
    def draw_chart(self):
        scene = self.chart_scene
        scene.clear()
        width = max(400, self.viewport().width() - 12)
        height = max(150, self.viewport().height() - 10)
        scene.setSceneRect(0, 0, width, height)
        scene.setBackgroundBrush(self.palette().base())
        if not self.values:
            return
        maximum = (
            max(
                max(incoming, outgoing)
                for _, incoming, outgoing in self.values
            )
            or 1
        )
        step = width / len(self.values)
        chart_height = height - 35
        baseline = chart_height
        for index, (day, incoming, outgoing) in enumerate(self.values):
            for side, amount, color in (
                (0, incoming, "#4c8f73"),
                (1, outgoing, "#cb714b"),
            ):
                bar_height = chart_height * amount / maximum
                x = index * step + 7 + side * (step / 3)
                rect = scene.addRect(
                    x,
                    baseline - max(2, bar_height),
                    step / 3 - 3,
                    max(2, bar_height),
                    QPen(Qt.PenStyle.NoPen),
                    QColor(color),
                )
                rect.setToolTip(
                    f"{day}: {'приход' if side == 0 else 'расход'} — {amount}"
                )
            caption = scene.addSimpleText(day, QFont("Segoe UI", 8))
            caption.setBrush(self.palette().text())
            caption.setPos(index * step + 3, baseline + 8)
