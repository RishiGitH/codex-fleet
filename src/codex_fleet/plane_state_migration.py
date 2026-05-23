from __future__ import annotations

from dataclasses import dataclass, field

from codex_fleet.config import FleetConfig
from codex_fleet.plane import PlaneClient, PlaneSettings, state_id_by_name
from codex_fleet.plane_bootstrap import ensure_plane_states
from codex_fleet.project_registry import ProjectRegistry
from codex_fleet.state_policy import CANONICAL_HUMAN_INPUT_STATE

LEGACY_HUMAN_INPUT_STATES = ("Needs Input", "Human Review")
LEGACY_REPORT_ONLY_STATES = ("Planning",)


@dataclass(frozen=True)
class PlaneStateMove:
    item_id: str
    identifier: str
    title: str
    from_state: str
    to_state: str = CANONICAL_HUMAN_INPUT_STATE


@dataclass
class PlaneProjectStateMigration:
    project_id: str
    project_name: str
    created_states: tuple[str, ...] = ()
    moves: list[PlaneStateMove] = field(default_factory=list)
    legacy_states: tuple[str, ...] = ()
    apply: bool = False
    error: str | None = None


@dataclass(frozen=True)
class PlaneStateMigrationResult:
    projects: tuple[PlaneProjectStateMigration, ...]

    @property
    def moved_count(self) -> int:
        return sum(len(project.moves) for project in self.projects)


def migrate_registered_plane_states(config: FleetConfig, registry: ProjectRegistry, *, apply: bool = False) -> PlaneStateMigrationResult:
    if config.tracker.kind != "plane" or not config.tracker.plane_workspace_slug:
        return PlaneStateMigrationResult(projects=())
    project_ids: dict[str, str] = {}
    if config.tracker.plane_project_id:
        project_ids[config.tracker.plane_project_id] = "codex-fleet"
    for project in registry.list_projects():
        if project.plane_project_id:
            project_ids[project.plane_project_id] = project.name

    migrations: list[PlaneProjectStateMigration] = []
    for project_id, project_name in sorted(project_ids.items(), key=lambda item: item[1].lower()):
        client = _client_for_project(config, project_id)
        migrations.append(migrate_plane_project_states(client, project_name=project_name, apply=apply))
    return PlaneStateMigrationResult(projects=tuple(migrations))


def migrate_plane_project_states(client: PlaneClient, *, project_name: str, apply: bool = False) -> PlaneProjectStateMigration:
    project_id = client.settings.project_id
    migration = PlaneProjectStateMigration(project_id=project_id, project_name=project_name, apply=apply)
    try:
        state_result = ensure_plane_states(client, active_states=["Ready"])
        migration.created_states = tuple(state_result.created_states)
        states = client.list_states()
        state_names = tuple(str(state.get("name") or "").strip() for state in states if str(state.get("name") or "").strip())
        migration.legacy_states = tuple(
            name
            for name in state_names
            if name in LEGACY_HUMAN_INPUT_STATES or name in LEGACY_REPORT_ONLY_STATES
        )
        target_state_id = state_id_by_name(states, CANONICAL_HUMAN_INPUT_STATE)
        legacy_state_names = {name.lower() for name in LEGACY_HUMAN_INPUT_STATES}
        for raw in client.list_work_items():
            state_name = str(raw.get("state_detail", {}).get("name") or raw.get("state") or "").strip()
            if state_name.lower() not in legacy_state_names:
                continue
            move = PlaneStateMove(
                item_id=str(raw.get("id")),
                identifier=str(raw.get("sequence_id") or raw.get("identifier") or raw.get("id")),
                title=str(raw.get("name") or raw.get("title") or "Untitled"),
                from_state=state_name,
            )
            migration.moves.append(move)
            if apply:
                client.update_work_item(move.item_id, {"state": target_state_id})
    except Exception as exc:  # noqa: BLE001 - migration should report all projects.
        migration.error = str(exc)
    return migration


def _client_for_project(config: FleetConfig, project_id: str) -> PlaneClient:
    return PlaneClient(
        PlaneSettings(
            base_url=str(config.tracker.plane_base_url),
            api_key=str(config.tracker.plane_api_key),
            workspace_slug=str(config.tracker.plane_workspace_slug),
            project_id=project_id,
        )
    )
