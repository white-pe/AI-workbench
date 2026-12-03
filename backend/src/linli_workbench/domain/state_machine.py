from enum import Enum

from linli_workbench.core.exceptions import ConflictError


class EventLifecycle(str, Enum):
    DRAFT = "draft"
    ESTABLISHING = "establishing"
    AWAITING_CONFIRMATION = "awaiting_confirmation"
    EXECUTING = "executing"
    AWAITING_ACCEPTANCE = "awaiting_acceptance"
    COMPLETED = "completed"


LIFECYCLE_LABELS: dict[EventLifecycle, str] = {
    EventLifecycle.DRAFT: "草稿",
    EventLifecycle.ESTABLISHING: "建立任务中",
    EventLifecycle.AWAITING_CONFIRMATION: "待确认规划",
    EventLifecycle.EXECUTING: "执行中",
    EventLifecycle.AWAITING_ACCEPTANCE: "待验收",
    EventLifecycle.COMPLETED: "已完成",
}


def lifecycle_to_status(lifecycle: EventLifecycle) -> str:
    return "completed" if lifecycle == EventLifecycle.COMPLETED else "in_progress"


class EventStateMachine:
    _TRANSITIONS: dict[EventLifecycle, dict[str, EventLifecycle]] = {
        EventLifecycle.DRAFT: {
            "user_message": EventLifecycle.ESTABLISHING,
        },
        EventLifecycle.ESTABLISHING: {
            "planning_ready": EventLifecycle.AWAITING_CONFIRMATION,
        },
        EventLifecycle.AWAITING_CONFIRMATION: {
            "user_message": EventLifecycle.ESTABLISHING,
            "confirm": EventLifecycle.EXECUTING,
        },
        EventLifecycle.EXECUTING: {
            "workflow_done": EventLifecycle.AWAITING_ACCEPTANCE,
            "accept": EventLifecycle.COMPLETED,  # legacy: run completed before workflow_done migration
        },
        EventLifecycle.AWAITING_ACCEPTANCE: {
            "accept": EventLifecycle.COMPLETED,
        },
        EventLifecycle.COMPLETED: {},
    }

    @classmethod
    def transition(cls, current: EventLifecycle, action: str) -> EventLifecycle:
        allowed = cls._TRANSITIONS.get(current, {})
        target = allowed.get(action)
        if target is None:
            raise ConflictError(f"当前状态「{LIFECYCLE_LABELS[current]}」不允许操作「{action}」")
        return target
