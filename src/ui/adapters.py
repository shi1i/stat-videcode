from typing import Any, Callable


class FunctionProvider:
    """Адаптер: обычная функция fetch_data(slide_id) -> dict как провайдер."""

    def __init__(self, fetch: Callable[[str], dict[str, Any]]) -> None:
        self._fetch = fetch

    def fetch_data(self, slide_id: str) -> dict[str, Any]:
        return self._fetch(slide_id)

__all__ = ["FunctionProvider"]
