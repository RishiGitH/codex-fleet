from __future__ import annotations

from codex_fleet.plane_state_migration import migrate_plane_project_states


class FakePlaneClient:
    def __init__(self) -> None:
        self.settings = type("Settings", (), {"project_id": "project-1"})()
        self.states = [
            {"id": "ready-id", "name": "Ready"},
            {"id": "needs-input-id", "name": "Needs Input"},
            {"id": "human-review-id", "name": "Human Review"},
        ]
        self.items = [
            {"id": "1", "sequence_id": 1, "name": "Needs input item", "state_detail": {"name": "Needs Input"}},
            {"id": "2", "sequence_id": 2, "name": "Review item", "state_detail": {"name": "Human Review"}},
            {"id": "3", "sequence_id": 3, "name": "Ready item", "state_detail": {"name": "Ready"}},
        ]
        self.updated: list[tuple[str, dict[str, object]]] = []

    def list_states(self) -> list[dict[str, object]]:
        return self.states

    def create_state(self, name: str, group: str, color: str) -> dict[str, object]:
        state = {"id": f"{name.lower().replace(' ', '-')}-id", "name": name, "group": group, "color": color}
        self.states.append(state)
        return state

    def list_work_items(self) -> list[dict[str, object]]:
        return self.items

    def update_work_item(self, item_id: str, payload: dict[str, object]) -> None:
        self.updated.append((item_id, payload))


def test_plane_state_migration_dry_run_reports_legacy_items_without_moving() -> None:
    client = FakePlaneClient()

    result = migrate_plane_project_states(client, project_name="Project", apply=False)

    assert "Needs Human Input" in result.created_states
    assert "Merge" in result.created_states
    assert [move.item_id for move in result.moves] == ["1", "2"]
    assert client.updated == []


def test_plane_state_migration_apply_moves_legacy_review_items() -> None:
    client = FakePlaneClient()

    result = migrate_plane_project_states(client, project_name="Project", apply=True)

    needs_human_input_id = next(state["id"] for state in client.states if state["name"] == "Needs Human Input")
    assert [move.from_state for move in result.moves] == ["Needs Input", "Human Review"]
    assert client.updated == [("1", {"state": needs_human_input_id}), ("2", {"state": needs_human_input_id})]

