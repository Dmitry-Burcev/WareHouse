# Соответствие критериям

| Критерий | Реализация | Где показать |
|---|---|---|
| PyQt6 | Всё приложение построено на Qt Widgets / PyQt6 | `warehouse/` |
| Дизайн отдельным классом | Цвета, QSS, шрифт и темы находятся в `Design` | `warehouse/design.py` |
| Минимум 2000 строк Python без дизайна | Подсчёт воспроизводится скриптом, не включает дизайн, тесты, инструменты, комментарии и пустые строки | `tools/code_metrics.py`, `docs/code_metrics.json` |
| Чистый код и PEP8 | Модули по задачам, классы форм, параметризованные SQL-запросы, форматирование и Ruff E/F/I/W, длина строки 79 | `pyproject.toml` |
| Несколько форм | Главное окно, товар, карточка товара, приход/расход, мастер накладной, инвентаризация, справочник, импорт, настройки, справка, галерея | Разделы приложения и меню |
| Разные виджеты | Элементы ввода, модельные таблицы, деревья, календарь, график, вкладки, списки, панели и регуляторы | Основные страницы и «Справка → Галерея виджетов Qt» |
| Стандартные диалоги | QMessageBox, QFileDialog, QInputDialog, QColorDialog, QFontDialog, QProgressDialog, QPrintDialog, QPrintPreviewDialog, QErrorMessage | Импорт, настройки, отчёты, галерея |
| Логотип | Видимый логотип в боковой панели, иконка окна и значок EXE | `resources/warehouse.svg`, `warehouse.ico` |
| TXT | Открытие, редактирование и сохранение заметок; выгрузка отчётов | Заметки, отчёты, `examples/shift_notes.txt` |
| CSV | Импорт с предпросмотром и проверкой; выгрузка каталога и движения; шаблон | Товары, отчёты, меню «Файл» |
| SQLite | Таблицы товаров, категорий, поставщиков, операций, аудита, настроек и задач | `data/warehouse.sqlite3` |
| Изменение БД | Создание, изменение, архив, удаление допустимых записей, проведение и отмена операций | Формы приложения |
| EXE | Однофайловая Windows x64 сборка с Python и Qt внутри | `WarehouseDesk.exe` |
| Работоспособность | Автоматические проверки логики и GUI, проверка запуска собранного EXE | `tests/`, `docs/TEST_REPORT.md` |

## Виджеты

В рабочих формах используются QMainWindow, QWidget, QDialog, QLabel, QFrame,
QPushButton, QToolButton, QLineEdit, QPlainTextEdit, QTextBrowser, QComboBox,
QFontComboBox, QSpinBox, QDoubleSpinBox, QDateEdit, QDateTimeEdit, QTimeEdit,
QCheckBox, QRadioButton, QSlider, QDial, QLCDNumber, QProgressBar,
QCalendarWidget, QListWidget, QTableView, QTableWidget, QTreeWidget,
QHeaderView, QTabWidget, QStackedWidget, QSplitter, QScrollArea, QGroupBox,
QToolBox, QGraphicsView, QDockWidget, QDialogButtonBox, QWizard и QWizardPage.
Меню и строка состояния используют QMenu, QMenuBar, QStatusBar.

Дополнительная галерея показывает QListView, QTreeView, QColumnView,
QTextEdit, QToolBar, QKeySequenceEdit, QScrollBar, QCommandLinkButton,
QMdiArea, QMdiSubWindow и QSizeGrip. QCompleter помогает искать товары.

Это широкий набор стандартных Qt Widgets. Специализированные компоненты
отдельных модулей Qt (браузер WebEngine, OpenGL, мультимедиа и другие) не
включены: буквальное использование всех классов Qt не является свойством
складского учёта. Точный перечень реализованных элементов приведён выше.

## Сценарий показа на защите

1. Запустить `WarehouseDesk.exe`, показать логотип и обзор склада.
2. В пустом каталоге нажать «Пример склада» либо самостоятельно добавить категорию, поставщика и товар.
3. Изменить цену и место хранения товара.
4. Провести приход, затем расход; показать отказ при расходе сверх остатка.
5. Провести накладную на несколько товаров, открыть журнал и карточку с историей.
6. Отменить операцию, затем выполнить инвентаризацию с основанием.
7. Сохранить каталог в CSV и отчёт в TXT, открыть TXT в заметках.
8. Показать задачи календаря, настройки цвета/шрифта, галерею Qt.
9. Создать резервную копию и показать повторный запуск с сохранёнными данными.
