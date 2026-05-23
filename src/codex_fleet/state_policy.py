from __future__ import annotations

CANONICAL_HUMAN_INPUT_STATE = "Needs Human Input"

CANONICAL_BOARD_STATES: tuple[str, ...] = (
    "Backlog",
    "Ready",
    "Running",
    CANONICAL_HUMAN_INPUT_STATE,
    "Merge",
    "Done",
)

LEGACY_STATE_ALIASES: dict[str, str] = {
    "needs input": CANONICAL_HUMAN_INPUT_STATE,
    "human review": CANONICAL_HUMAN_INPUT_STATE,
    "blocked": CANONICAL_HUMAN_INPUT_STATE,
    "rework": CANONICAL_HUMAN_INPUT_STATE,
    "in progress": "Running",
}


def canonical_human_input_state() -> str:
    return CANONICAL_HUMAN_INPUT_STATE


def canonical_board_states() -> tuple[str, ...]:
    return CANONICAL_BOARD_STATES


def normalize_state_name(name: str | None) -> str:
    value = str(name or "").strip()
    if not value:
        return value
    return LEGACY_STATE_ALIASES.get(value.lower(), value)


def is_needs_human_input_state(name: str | None) -> bool:
    return normalize_state_name(name).lower() == CANONICAL_HUMAN_INPUT_STATE.lower()

