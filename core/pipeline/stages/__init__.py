from pydantic import BaseModel

from ttt.core.enums import StageId
from ttt.core.pipeline.stage import StageSpec


PARAMS_MODELS: dict[StageId, type[BaseModel]]
def collect_specs() -> dict[StageId, StageSpec]: ...