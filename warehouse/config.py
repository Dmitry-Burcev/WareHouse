"""Определение путей к данным и встроенным ресурсам при запуске из исходников и EXE."""

# Зависимости модуля: подключаем стандартные инструменты, компоненты Qt и используемые части
# проекта.
import os
import sys
from pathlib import Path

# Настройки и пути: задаём название, версию и базовые папки исходников, ресурсов и EXE.
APP_NAME = "Warehouse Desk"
VERSION = "2.0.0"
RESOURCE_ROOT = Path(__file__).resolve().parent.parent / "resources"
PROJECT_ROOT = (
    Path(sys.executable).resolve().parent
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parent.parent
)


# Выбираем доступную для записи папку, где данные сохранятся между запусками.
def data_directory() -> Path:
    """Предпочитайте переносить данные рядом с программой; используйте их, если они доступны только для чтения."""
    override = os.environ.get("WAREHOUSE_DATA_DIR")
    candidates = [Path(override)] if override else [PROJECT_ROOT / "data"]
    if not override:
        local = Path(os.environ.get("LOCALAPPDATA", str(Path.home())))
        candidates.append(local / "WarehouseDesk")
    for candidate in candidates:
        try:
            candidate.mkdir(parents=True, exist_ok=True)
            probe = candidate / ".write_probe"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink()
            return candidate
        except OSError:
            continue
    raise OSError("Не удалось открыть папку для сохранения данных.")


# Строим путь к файлу ресурса внутри проекта или упакованного приложения.
def resource(name: str) -> Path:
    return RESOURCE_ROOT / name
