from typing import Any, Mapping

from ttt.core.enums import StageId


def canonical_json(obj: Any) -> str:
    """Детерминированная JSON-сериализация (sort_keys, без пробелов) для хэширования."""


def compute_params_hash(params: Mapping[str, Any]) -> str:
    """sha256 от канонического JSON параметров стадии."""


def compute_input_hash(stage_id: StageId,
                       params: Mapping[str, Any],
                       upstream_hashes: Mapping[StageId, str],
                       payload_digest: str | None = None) -> str:
    """sha256(стадия + params + input_hash всех предков + дайджест внешних данных)."""
