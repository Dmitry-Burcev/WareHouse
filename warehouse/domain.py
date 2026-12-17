"""Проверка данных и точные числовые преобразования, не зависящие от интерфейса."""

# Зависимости модуля: подключаем стандартные инструменты, компоненты Qt и используемые части
# проекта.
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

# Складские обозначения: задаём единицы измерения и названия видов движения товаров.
UNITS = ("шт.", "кг", "л", "м", "упак.", "компл.")
KINDS = {
    "IN": "Приход",
    "OUT": "Расход",
    "ADJUST_IN": "Излишек",
    "ADJUST_OUT": "Недостача",
    "REVERSAL": "Отмена операции",
}


class ValidationError(ValueError):
    """Бизнес-правило отклонило операцию без изменения данных."""


# Очищаем обязательный текст и проверяем заполнение и длину.
def required(value: Any, title: str, maximum: int = 200) -> str:
    result = str(value or "").strip()
    if not result:
        raise ValidationError(f"Заполните поле «{title}».")
    if len(result) > maximum:
        raise ValidationError(f"«{title}»: не больше {maximum} символов.")
    return result


# Очищаем необязательный текст и проверяем максимальную длину.
def optional(value: Any, maximum: int = 2000) -> str:
    result = str(value or "").strip()
    if len(result) > maximum:
        raise ValidationError(f"Текст слишком длинный: предел {maximum}.")
    return result


# Переводим число в целые копейки или тысячные доли без потери точности.
def scaled(value: Any, scale: int, title: str) -> int:
    """Хранит деньги в копейках, а количество - в тысячных долях."""
    try:
        number = Decimal(str(value).strip().replace(",", "."))
    except InvalidOperation as error:
        raise ValidationError(f"«{title}» должно быть числом.") from error
    if not number.is_finite() or number < 0 or number > 999_999_999:
        raise ValidationError(f"«{title}» должно быть от 0 до 999 999 999.")
    result = number * scale
    if result != result.to_integral_value():
        digits = len(str(scale)) - 1
        raise ValidationError(
            f"«{title}»: не больше {digits} знаков после запятой."
        )
    return int(result)


# Переводим целые тысячные доли в читаемое количество.
def quantity_text(value: int) -> str:
    return f"{Decimal(value) / 1000:.3f}".rstrip("0").rstrip(".")


# Переводим целые копейки в читаемую цену в рублях.
def price_text(value: int, suffix: bool = True) -> str:
    number = f"{Decimal(value) / 100:,.2f}".replace(",", " ")
    return number + (" ₽" if suffix else "")


# Вычисляем стоимость остатка и округляем до целой копейки.
def stock_value(price_cents: int, quantity_milli: int) -> int:
    value = Decimal(price_cents) * Decimal(quantity_milli) / 1000
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


@dataclass(frozen=True)
class ProductInput:
    sku: str
    name: str
    category_id: int | None
    supplier_id: int | None
    unit: str
    price_cents: int
    minimum_milli: int
    location: str = ""
    notes: str = ""

    # Проверка карточки: преобразуем поля формы в объект с проверенными значениями товара.
    @classmethod
    def parse(cls, values: dict) -> "ProductInput":
        sku = required(values.get("sku"), "Артикул", 50).upper()
        name = required(values.get("name"), "Название", 200)
        unit = required(values.get("unit", "шт."), "Единица", 20)
        return cls(
            sku=sku,
            name=name,
            category_id=values.get("category_id"),
            supplier_id=values.get("supplier_id"),
            unit=unit,
            price_cents=scaled(values.get("price", 0), 100, "Цена"),
            minimum_milli=scaled(values.get("minimum", 0), 1000, "Минимум"),
            location=optional(values.get("location"), 80),
            notes=optional(values.get("notes")),
        )

    # Данные для SQL: возвращаем поля товара в порядке параметров запроса.
    def sql_values(self) -> tuple:
        return (
            self.sku,
            self.name,
            self.category_id,
            self.supplier_id,
            self.unit,
            self.price_cents,
            self.minimum_milli,
            self.location,
            self.notes,
        )


# Проверяем количество и выбираем знак изменения остатка по виду операции.
def movement_delta(kind: str, amount: Any) -> int:
    value = scaled(amount, 1000, "Количество")
    if value == 0:
        raise ValidationError("Количество должно быть больше нуля.")
    if kind in ("IN", "ADJUST_IN"):
        return value
    if kind in ("OUT", "ADJUST_OUT"):
        return -value
    raise ValidationError("Неизвестный вид операции.")


# Проверка справочника: подготавливаем поля категории или поставщика перед сохранением.
def reference_values(kind: str, values: dict) -> tuple:
    name = required(values.get("name"), "Название", 160)
    notes = optional(values.get("notes"))
    if kind == "categories":
        return name, notes
    if kind == "suppliers":
        phone = optional(values.get("phone"), 60)
        email = optional(values.get("email"), 200)
        if email and ("@" not in email or "." not in email.split("@")[-1]):
            raise ValidationError("Проверьте адрес электронной почты.")
        return name, phone, email, notes
    raise ValidationError("Неизвестный справочник.")
