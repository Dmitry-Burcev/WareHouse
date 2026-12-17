"""Преобразование исходного SVG в значок приложения Windows с несколькими размерами."""

# Подготовка инструментов: подключаем библиотеки и средства работы с путями для этого скрипта.
import os
from pathlib import Path

# Режим рисования: разрешаем Qt готовить изображения без видимого окна.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QImage, QPainter
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import QApplication

# Подготовка изображения: загружаем SVG и создаём прозрачный холст 256 × 256 пикселей.
root = Path(__file__).resolve().parent.parent
app = QApplication([])
renderer = QSvgRenderer(str(root / "resources" / "warehouse.svg"))
image = QImage(256, 256, QImage.Format.Format_ARGB32)
image.fill(Qt.GlobalColor.transparent)
# Отрисовка: переносим SVG на холст и сохраняем растровую копию warehouse.png.
painter = QPainter(image)
renderer.render(painter)
painter.end()
png = root / "resources" / "warehouse.png"
image.save(str(png))
# Иконка Windows: сохраняем несколько размеров изображения внутри одного warehouse.ico.
with Image.open(png) as source:
    source.save(
        root / "resources" / "warehouse.ico",
        format="ICO",
        sizes=[
            (16, 16),
            (24, 24),
            (32, 32),
            (48, 48),
            (64, 64),
            (128, 128),
            (256, 256),
        ],
    )
