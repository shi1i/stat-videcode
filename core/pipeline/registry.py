from pydantic import BaseModel

from ttt.core.enums import StageId
from ttt.core.pipeline.stage import Stage, StageFn, StageSpec

STAGES: dict[StageId, StageFn]
STAGE_SPECS: dict[StageId, StageSpec]


def get_stage(stage_id: StageId) -> StageFn:
    ...


def get_spec(stage_id: StageId) -> StageSpec:
    ...


def params_model(stage_id: StageId) -> type[BaseModel]:
    ...


def register(spec: StageSpec) -> None:
    """Регистрация стадии; повторная регистрация того же id → InvalidStageTransition."""


def as_stage(stage_id: StageId) -> Stage:
    ...
