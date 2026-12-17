"""Сборка приложения в один EXE-файл Windows с помощью текущего виртуального окружения."""

# Подготовка инструментов: подключаем библиотеки и средства работы с путями для этого скрипта.
import os
import shutil
import subprocess
import sys
from pathlib import Path

import PyInstaller
from PyQt6.QtCore import QLibraryInfo

# Пути сборки: находим проект и выбираем загрузчик оконного или консольного приложения.
root = Path(__file__).resolve().parent.parent
windowed_loader = (
    Path(PyInstaller.__file__).parent
    / "bootloader"
    / "Windows-64bit-intel"
    / "runw.exe"
)
window_mode = "--windowed" if windowed_loader.exists() else "--console"
print(f"Build mode: {window_mode}", flush=True)
console_visibility = []
if window_mode == "--console":
    console_visibility = ["--hide-console", "hide-early"]
# Окружение сборки: задаём пути Python и Windows, кэш PyInstaller и исключаем PYTHONPATH.
environment = os.environ.copy()
windows = Path(environment.get("SystemRoot", "C:/Windows"))
environment["PATH"] = os.pathsep.join(
    [
        str(Path(sys.executable).parent),
        sys.base_prefix,
        str(windows / "System32"),
        str(windows),
    ]
)
environment["PYINSTALLER_CONFIG_DIR"] = str(root / "work" / "build_cache")
environment.pop("PYTHONPATH", None)
# Графические ресурсы: перед сборкой запускаем создание PNG и иконки ICO.
subprocess.run(
    [sys.executable, str(root / "tools" / "make_assets.py")], check=True
)
# Русский интерфейс Qt: находим перевод и копируем его в ресурсы приложения.
translations = Path(
    QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
)
translation = translations / "qtbase_ru.qm"
if translation.exists():
    shutil.copy2(translation, root / "resources" / translation.name)
# Сборка EXE: упаковываем app.py, зависимости и ресурсы, задаём значок и выходные папки.
subprocess.run(
    [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        window_mode,
        *console_visibility,
        "--name",
        "WarehouseDesk",
        "--icon",
        str(root / "resources" / "warehouse.ico"),
        "--add-data",
        f"{root / 'resources'};resources",
        "--distpath",
        str(root),
        "--workpath",
        str(root / "work" / "pyinstaller"),
        "--specpath",
        str(root / "work"),
        str(root / "app.py"),
    ],
    cwd=root,
    env=environment,
    check=True,
)
# Результат сборки: показываем полный путь к готовому WarehouseDesk.exe.
print(f"Executable: {root / 'WarehouseDesk.exe'}")
