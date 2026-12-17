"""Цвета, шрифты и стили оформления приложения."""

# Зависимости модуля: подключаем стандартные инструменты, компоненты Qt и используемые части
# проекта.
from PyQt6.QtGui import QColor, QFont


class Design:
    LIGHT = {
        "background": "#f3f5f1",
        "surface": "#ffffff",
        "text": "#183535",
        "muted": "#71817c",
        "border": "#dfe6df",
        "field": "#f8faf7",
        "selection": "#e0eee5",
        "sidebar": "#183b38",
        "side_text": "#dbe6df",
    }
    DARK = {
        "background": "#142423",
        "surface": "#1d3331",
        "text": "#e1ebe5",
        "muted": "#a1b5aa",
        "border": "#39504a",
        "field": "#172c29",
        "selection": "#33564b",
        "sidebar": "#10201e",
        "side_text": "#e0ebe2",
    }

    # Подготовка службы: сохраняем зависимости и настраиваем ресурсы для дальнейших операций.
    def __init__(self, app):
        self.app = app
        self.dark = False
        self.accent = "#c7613c"
        self.font_size = 10
        self.font_family = "Segoe UI"

    # Оформление приложения: выбираем тему, проверяем цвет и размер шрифта, применяем стили Qt.
    def apply(
        self, dark=False, accent="#c7613c", font_size=10, family="Segoe UI"
    ):
        self.dark = dark
        self.accent = accent if QColor(accent).isValid() else "#c7613c"
        self.font_size = max(9, min(14, int(font_size)))
        self.font_family = family
        self.app.setStyle("Fusion")
        self.app.setFont(QFont(family, self.font_size))
        palette = self.DARK if dark else self.LIGHT
        self.app.setStyleSheet(self.stylesheet(palette))

    # Формируем строку правил Qt для цветов, размеров и оформления элементов.
    def stylesheet(self, p):
        accent = self.accent
        hover = QColor(accent).darker(112).name()
        return f"""
        QWidget {{ color: {p["text"]}; }}
        QMainWindow, QDialog, QWidget#Page {{ background: {p["background"]}; }}
        QFrame#Sidebar {{ background: {p["sidebar"]}; border-radius: 0; }}
        QFrame#Sidebar QLabel {{ color: {p["side_text"]}; background:
        transparent; }}
        QLabel#Brand {{ font-size: 15pt; font-weight: 700; letter-spacing:
        1px; }}
        QLabel#Eyebrow {{ color: {p["muted"]}; font-size: 9pt;
        font-weight: 600; }}
        QLabel#Heading {{ font-size: 25pt; font-weight: 700; }}
        QLabel#Subheading {{ font-size: 12pt; font-weight: 600; }}
        QLabel#Muted {{ color: {p["muted"]}; }}
        QLabel#CardValue {{ font-size: 24pt; font-weight: 600; }}
        QLabel#CardCaption {{ color: {p["muted"]}; font-size: 9pt; }}
        QLabel#Badge {{ color: {accent}; background: {p["selection"]};
            border-radius: 9px; padding: 5px 10px; font-size: 9pt; }}
        QFrame#Card, QGroupBox {{ background: {p["surface"]};
            border: 1px solid {p["border"]}; border-radius: 12px; }}
        QGroupBox {{ margin-top: 15px; padding-top: 15px; }}
        QGroupBox::title {{ subcontrol-origin: margin; left: 12px;
        padding: 0 6px; }}
        QFrame#Card QLabel {{ background: transparent; }}
        QListWidget#Navigation {{ background: transparent; border: none;
            color: {p["side_text"]}; outline: none; }}
        QListWidget#Navigation::item {{ padding: 14px 16px; margin: 3px 8px;
            border-radius: 8px; color: {p["side_text"]}; }}
        QListWidget#Navigation::item:selected {{ background: #31594e;
            color: white; font-weight: 600; }}
        QListWidget#Navigation::item:hover {{ background: #264c43; }}
        QPushButton {{ background: {accent}; color: white; border: 0;
            padding: 9px 16px; border-radius: 7px; font-weight: 600; }}
        QPushButton:hover {{ background: {hover}; }}
        QPushButton:disabled {{ background: {p["border"]}; color:
        {p["muted"]}; }}
        QPushButton[secondary="true"] {{ background: {p["surface"]};
            color: {p["text"]}; border: 1px solid {p["border"]}; }}
        QPushButton[secondary="true"]:hover {{ background: {p["selection"]}; }}
        QPushButton[danger="true"] {{ background: #b74545; color: white; }}
        QToolButton {{ background: {p["surface"]}; border: 1px solid
        {p["border"]};
            border-radius: 6px; padding: 6px; }}
        QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit,
        QDateTimeEdit, QTimeEdit {{ background: {p["field"]};
            border: 1px solid {p["border"]}; border-radius: 6px;
            padding: 7px; min-height: 19px; }}
        QLineEdit:focus, QComboBox:focus {{ border: 1px solid {accent}; }}
        QComboBox QAbstractItemView {{ background: {p["surface"]};
        selection-background-color: {p["selection"]}; color: {p["text"]};
        }}
        QPlainTextEdit, QTextEdit, QTextBrowser, QListWidget, QTreeWidget {{
            background: {p["surface"]}; border: 1px solid {p["border"]};
            border-radius: 8px; padding: 6px; }}
        QTableView, QTableWidget {{ background: {p["surface"]};
        alternate-background-color: {p["field"]}; gridline-color:
        {p["border"]};
            border: 1px solid {p["border"]}; border-radius: 9px;
            selection-background-color: {p["selection"]};
            selection-color: {p["text"]}; }}
        QTableView::item {{ padding: 7px; border-bottom: 1px solid
        {p["border"]}; }}
        QHeaderView::section {{ background: {p["surface"]}; color:
        {p["muted"]};
            border: 0; border-bottom: 1px solid {p["border"]};
            padding: 11px 8px; font-weight: 600; }}
        QTabWidget::pane {{ border: 1px solid {p["border"]};
            background: {p["surface"]}; border-radius: 9px; }}
        QTabBar::tab {{ background: {p["field"]}; padding: 11px 18px;
            border-bottom: 2px solid transparent; }}
        QTabBar::tab:selected {{ border-bottom: 2px solid {accent};
            background: {p["surface"]}; }}
        QSplitter::handle {{ background: {p["border"]}; }}
        QScrollArea {{ border: 0; background: transparent; }}
        QProgressBar {{ border: 0; border-radius: 4px; background:
        {p["border"]};
            height: 10px; text-align: center; }}
        QProgressBar::chunk {{ background: #4e8c70; border-radius: 4px; }}
        QSlider::groove:horizontal {{ height: 5px; background:
        {p["border"]}; }}
        QSlider::handle:horizontal {{ width: 16px; background: {accent};
            margin: -6px 0; border-radius: 8px; }}
        QStatusBar, QMenuBar, QMenu {{ background: {p["surface"]}; }}
        QMenu::item:selected {{ background: {p["selection"]}; }}
        QToolTip {{ background: {p["sidebar"]}; color: white; border: 0;
        padding: 6px; }}
        """
