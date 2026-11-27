import io
from typing import Any

from PIL import Image, ImageDraw, ImageFont


def _stub_font(size: int) -> Any:
    """Шрифт для заглушки: сначала системный (нужна кириллица), потом встроенный."""
    for name in ("arial.ttf", "segoeui.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # Pillow < 9.2
        return ImageFont.load_default()


def make_stub_image(caption: str, size: tuple[int, int] = (960, 540)) -> bytes:
    """PNG-заглушка «скана»: рамка, строки текста и подпись по центру.

    Возвращает байты, как будто картинка пришла из настоящего API:
    декодирует её потом LoadWorker, а не UI-поток.
    """
    width, height = size
    image = Image.new("RGB", size, (238, 241, 246))
    draw = ImageDraw.Draw(image)
    draw.rectangle((10, 10, width - 10, height - 10),
                   outline=(150, 162, 178),
                   width=4)
    draw.line((40, 96, width - 40, 96), fill=(190, 198, 210), width=3)
    for index in range(6):
        y = 140 + index * 46
        draw.line((40, y, width - 40, y), fill=(206, 212, 221), width=3)

    font = _stub_font(34)
    left, top, right, bottom = draw.textbbox((0, 0), caption, font=font)
    draw.text(
        (
            int((width - (right - left)) / 2 - left),
            int((height - (bottom - top)) / 2 - top),
        ),
        caption,
        font=font,
        fill=(60, 72, 90),
    )

    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def validate_payload(payload: Any) -> dict[str, Any]:
    """Проверка/нормализация данных перед применением в UI.

    Бросает TypeError/ValueError — вызывающая сторона показывает ошибку на слайде.
    Незнакомые ключи сохраняются: рендер читает только свои поля.
    Изображение сюда приходит уже декодированным (см. decode_images).
    """
    if not isinstance(payload, dict):
        raise TypeError(
            f"payload должен быть dict, получено {type(payload).__name__}")

    data: dict[str, Any] = dict(payload)

    for field in ("title", "text", "body"):
        value = data.get(field)
        if value is not None and not isinstance(value, str):
            data[field] = str(value)

    if data.get("progress") is not None:
        try:
            data["progress"] = min(1.0, max(0.0, float(data["progress"])))
        except (TypeError, ValueError) as exc:
            raise ValueError(
                f"payload['progress'] должен быть числом, получено {data['progress']!r}"
            ) from exc

    image = data.get("image")
    if image is not None and not isinstance(image, Image.Image):
        raise TypeError(
            "payload['image'] должен быть PIL.Image "
            f"(декодирование — в LoadWorker), получено {type(image).__name__}")

    return data


def decode_images(payload: dict[str, Any]) -> dict[str, Any]:
    """Декодирует payload['image'] в PIL.Image.

    Вызывается ТОЛЬКО из worker-потока: PIL-безопасен вне Tk, а CTkImage потом
    создаёт главный поток. Поддерживаются PIL.Image, байты PNG/JPEG и путь к файлу.
    """
    raw = payload.get("image")
    if raw is None:
        return payload

    data = dict(payload)
    if isinstance(raw, Image.Image):
        data["image"] = raw
        return data

    try:
        if isinstance(raw, (bytes, bytearray, memoryview)):
            with Image.open(io.BytesIO(bytes(raw))) as source:
                data["image"] = source.convert("RGB").copy()
        elif isinstance(raw, str):
            with Image.open(raw) as source:
                data["image"] = source.convert("RGB").copy()
        else:
            raise TypeError(
                f"payload['image']: неподдерживаемый тип {type(raw).__name__}")
    except TypeError:
        raise
    except Exception as exc:  # битые байты, отсутствующий файл и т.п.
        raise ValueError(
            f"не удалось декодировать изображение: {exc}") from exc

    return data

__all__ = ["decode_images", "validate_payload", "make_stub_image"]