"""Подсчёт строк Python-кода приложения без оформления, тестов и вспомогательных средств сборки."""

# Подготовка инструментов: подключаем библиотеки и средства работы с путями для этого скрипта.
import ast
import json
from pathlib import Path

# Область подсчёта: выбираем app.py и модули warehouse; результаты собираем по каждому файлу.
root = Path(__file__).resolve().parent.parent
files = [root / "app.py"] + sorted((root / "warehouse").glob("*.py"))
results = []
# Обработка файлов: пропускаем оформление design.py и читаем исходный текст остальных модулей.
for path in files:
    if path.name == "design.py":
        continue
    source = path.read_text(encoding="utf-8-sig")
    # Документация: через дерево Python находим строки описаний модулей, классов и функций.
    docstrings = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(
            node,
            (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef),
        ):
            if node.body and isinstance(node.body[0], ast.Expr):
                first = node.body[0].value
                if isinstance(first, ast.Constant) and isinstance(
                    first.value, str
                ):
                    docstrings.update(
                        range(first.lineno, first.end_lineno + 1)
                    )
    # Подсчёт: считаем непустые строки, исключая комментарии и найденную документацию.
    lines = source.splitlines()
    code = sum(
        bool(line.strip())
        and not line.lstrip().startswith("#")
        and number not in docstrings
        for number, line in enumerate(lines, 1)
    )
    # Результат файла: сохраняем относительный путь, общее число строк и число строк кода.
    results.append(
        {
            "file": str(path.relative_to(root)),
            "physical_lines": len(lines),
            "code_lines": code,
        }
    )
# Общий отчёт: суммируем показатели файлов и перечисляем исключённые материалы.
report = {
    "excluded": [
        "warehouse/design.py",
        "tests/",
        "tools/",
        "work/",
        "comments",
        "blank lines",
        "docstrings",
    ],
    "physical_lines": sum(row["physical_lines"] for row in results),
    "code_lines": sum(row["code_lines"] for row in results),
    "files": results,
}
# Сохранение: записываем полный отчёт в docs/code_metrics.json и выводим краткие итоги.
output = root / "docs" / "code_metrics.json"
output.parent.mkdir(exist_ok=True)
output.write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
)
print(
    json.dumps(
        {key: value for key, value in report.items() if key != "files"},
        ensure_ascii=False,
    )
)
