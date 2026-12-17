"""Небольшой планировщик складских задач с сохранением данных."""

# Зависимости модуля: подключаем стандартные инструменты, компоненты Qt и используемые части
# проекта.
from datetime import datetime

from .domain import ValidationError, required


class TaskService:
    # Подготовка службы: сохраняем зависимости и настраиваем ресурсы для дальнейших операций.
    def __init__(self, database):
        self.db = database
        with database.transaction() as connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS tasks ("
                "id INTEGER PRIMARY KEY, title TEXT NOT NULL, due_at TEXT "
                "NOT NULL, "
                "done INTEGER NOT NULL DEFAULT 0 CHECK(done IN (0,1)), "
                "priority INTEGER NOT NULL DEFAULT 1 CHECK(priority "
                "BETWEEN 1 AND 3))"
            )

    # Новая задача: проверяем название, дату и приоритет, затем записываем её в базу.
    def add(self, title, due_at, priority=1):
        title = required(title, "Задача", 200)
        try:
            due_at = datetime.fromisoformat(due_at).isoformat(
                sep=" ", timespec="seconds"
            )
        except ValueError as error:
            raise ValidationError("Неверная дата задачи.") from error
        if priority not in (1, 2, 3):
            raise ValidationError("Неверный приоритет.")
        with self.db.transaction() as connection:
            cursor = connection.execute(
                "INSERT INTO tasks(title,due_at,priority) VALUES (?,?,?)",
                (title, due_at, priority),
            )
            return cursor.lastrowid

    # Получаем задачи на указанную дату в порядке выполнения, времени и приоритета.
    def for_day(self, day):
        return self.db.query(
            "SELECT * FROM tasks WHERE date(due_at)=? ORDER BY done, "
            "due_at, priority DESC",
            (day,),
        )

    # Сохраняем признак выполнения задачи.
    def mark_done(self, task_id, done):
        with self.db.transaction() as connection:
            connection.execute(
                "UPDATE tasks SET done=? WHERE id=?", (int(done), task_id)
            )

    # Удаление задачи: удаляем запись по её идентификатору в транзакции.
    def delete(self, task_id):
        with self.db.transaction() as connection:
            connection.execute("DELETE FROM tasks WHERE id=?", (task_id,))
