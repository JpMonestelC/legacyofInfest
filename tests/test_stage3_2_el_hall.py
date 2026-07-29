"""
Module: test_stage3_2_el_hall
System: tests
Description: Smoke tests for the student stage "3-2 El Hall" (Jose Pablo
Monestel) — TMX loads without exceptions, required layers and objects are
present, entities spawn, and the scene class imports and instantiates.
Mirrors the shape of tests/test_stage0_smoke.py.
"""
from __future__ import annotations

from collections import Counter
from pathlib import Path
from unittest.mock import MagicMock

import pygame
import pytest

from src.engine.core.event_bus import EventBus
from src.engine.core.game_context import GameContext
from src.framework.entities import entity_factory
from src.framework.stage.stage_loader import StageData, StageLoader

HALL_TMX = Path("assets/maps/stage3_2_el_hall/stage3_2_el_hall.tmx")


def _init_pygame_display() -> None:
    if not pygame.get_init():
        pygame.init()
    if pygame.display.get_surface() is None:
        pygame.display.set_mode((1, 1))


class TestStage3_2_ElHallTmx:
    def setup_method(self) -> None:
        _init_pygame_display()
        entity_factory.ensure_registered()

    def test_tmx_exists(self) -> None:
        assert HALL_TMX.exists(), f"TMX not found: {HALL_TMX}"

    def test_loads_without_exception(self) -> None:
        data = StageLoader.load(HALL_TMX)
        assert isinstance(data, StageData)

    def test_stage_metadata(self) -> None:
        data = StageLoader.load(HALL_TMX)
        assert data.stage_id == "stage3_2_el_hall"
        assert data.stage_name == "3-2 EL HALL"
        assert data.zone == 3
        assert data.bgm_track == "bgm_zone3"

    def test_has_required_layers(self) -> None:
        content = HALL_TMX.read_text()
        for layer in ("BG_Far", "BG_Mid", "BG_Near", "Terrain",
                      "Terrain_Detail", "Objects", "Collision", "FG_Overlay"):
            assert layer in content, f"Missing layer '{layer}'"

    def test_player_spawn(self) -> None:
        data = StageLoader.load(HALL_TMX)
        assert data.spawn_point.x == pytest.approx(48.0)
        assert data.spawn_point.y == pytest.approx(336.0 - 32.0)

    def test_next_trigger_present(self) -> None:
        data = StageLoader.load(HALL_TMX)
        assert data.next_trigger is not None

    def test_checkpoints(self) -> None:
        data = StageLoader.load(HALL_TMX)
        assert len(data.checkpoints) == 2
        ids = sorted(cp.checkpoint_id for cp in data.checkpoints)
        assert ids == [0, 1]

    def test_collision_rects_nonempty(self) -> None:
        data = StageLoader.load(HALL_TMX)
        assert len(data.collision_rects) > 0

    def test_enemy_population(self) -> None:
        data = StageLoader.load(HALL_TMX)
        by_type = Counter(type(e).__name__ for e in data.entity_list)
        assert by_type == {
            "EnemyWalker": 2,
            "EnemyShooter": 1,
            "EnemyFlying": 2,
        }, f"unexpected entity population: {dict(by_type)}"

    def test_bezier_flying_has_waypoints(self) -> None:
        """FlyingHalcon_02 is the CurveTools demonstration entity."""
        from src.framework.entities.enemy_flying import EnemyFlying
        data = StageLoader.load(HALL_TMX)
        fliers = [e for e in data.entity_list if isinstance(e, EnemyFlying)]
        bezier_fliers = [f for f in fliers if f.flight_mode == "bezier"]
        assert len(bezier_fliers) == 1
        assert len(bezier_fliers[0].waypoints or []) == 4


class TestStage3_2_ElHallScene:
    @pytest.fixture(autouse=True)
    def _init(self) -> None:
        _init_pygame_display()

    @pytest.fixture
    def context(self) -> GameContext:
        return GameContext(
            MagicMock(),  # input_manager
            MagicMock(),  # audio_manager
            MagicMock(),  # scene_manager
            EventBus(),   # event_bus
            clock=MagicMock(),
        )

    def test_import(self) -> None:
        from src.stages.stage3_2_el_hall.stage3_2_el_hall import Stage3_2_ElHall
        assert Stage3_2_ElHall is not None

    def test_inherits_from_stage_scene(self) -> None:
        from src.framework.scenes.stage_scene import StageScene
        from src.stages.stage3_2_el_hall.stage3_2_el_hall import Stage3_2_ElHall
        assert issubclass(Stage3_2_ElHall, StageScene)

    def test_can_instantiate(self, context: GameContext) -> None:
        from src.stages.stage3_2_el_hall.stage3_2_el_hall import Stage3_2_ElHall
        scene = Stage3_2_ElHall(context)
        assert hasattr(scene, "_stage_data")
        assert scene.STAGE_ID == "stage3_2_el_hall"
        assert scene.ZONE == 3

    def test_has_spirit_light(self, context: GameContext) -> None:
        from src.stages.stage3_2_el_hall.stage3_2_el_hall import Stage3_2_ElHall
        scene = Stage3_2_ElHall(context)
        assert hasattr(scene, "_spirit_light")
        assert scene._spirit_light.position is not None


class TestHallSpiritLight:
    """Unit tests for the custom CurveTools + math_utils vector entity."""

    @pytest.fixture(autouse=True)
    def _init(self) -> None:
        _init_pygame_display()

    def test_builds_path_from_waypoints(self) -> None:
        from src.stages.stage3_2_el_hall.stage3_2_el_hall import HallSpiritLight
        light = HallSpiritLight([(0.0, 0.0), (100.0, 0.0), (100.0, 100.0)], samples=20)
        assert len(light._path) == 20

    def test_intensity_increases_when_player_is_close(self) -> None:
        from src.stages.stage3_2_el_hall.stage3_2_el_hall import HallSpiritLight
        light = HallSpiritLight([(0.0, 0.0), (100.0, 0.0)], samples=10, speed=0.0, orbit_radius=0.0)
        far = pygame.Vector2(light.position.x + 5000, light.position.y)
        for _ in range(30):
            light.update(1 / 60, far)
        far_intensity = light.light.intensity

        near = pygame.Vector2(light.position)
        for _ in range(30):
            light.update(1 / 60, near)
        near_intensity = light.light.intensity

        assert near_intensity > far_intensity

    def test_position_stays_finite(self) -> None:
        from src.stages.stage3_2_el_hall.stage3_2_el_hall import HallSpiritLight
        light = HallSpiritLight([(320.0, 48.0), (640.0, 88.0), (960.0, 48.0), (640.0, 24.0)])
        player = pygame.Vector2(600, 200)
        for _ in range(120):
            light.update(1 / 60, player)
        assert light.position.x == light.position.x  # not NaN
        assert light.position.y == light.position.y


class TestStage3_2_ElHallRealFrames:
    """Drives the scene through real update()/draw() frames, the way
    tests/test_scene_smoke.py does for menu/lab scenes — StageLoader.load()
    succeeding is not the same as the scene surviving a frame on screen."""

    FRAMES = 5
    DT = 1.0 / 60.0
    INTERNAL_SIZE = (800, 600)

    @pytest.fixture
    def display(self):
        if not pygame.get_init():
            pygame.init()
        if pygame.display.get_surface() is None:
            pygame.display.set_mode(self.INTERNAL_SIZE)
        yield pygame.display.get_surface()

    @pytest.fixture
    def real_context(self, display) -> GameContext:
        from src.engine.audio.audio_manager import AudioManager
        from src.engine.input.input_manager import InputManager
        from src.engine.scene.scene_manager import SceneManager

        entity_factory.ensure_registered()
        bus = EventBus()
        ctx = GameContext(
            input_manager=InputManager(),
            audio_manager=AudioManager(),
            scene_manager=None,
            event_bus=bus,
            clock=None,
        )
        ctx.scene_manager = SceneManager(ctx)
        return ctx

    def test_stage_survives_real_frames(self, real_context: GameContext, display: pygame.Surface) -> None:
        from src.stages.stage3_2_el_hall.stage3_2_el_hall import Stage3_2_ElHall

        scene = Stage3_2_ElHall(real_context)
        scene.awake()
        scene.start()
        scene.on_enter()
        try:
            for _ in range(self.FRAMES):
                scene.process_events([])
                scene.update(self.DT)
                scene.draw(display)
        finally:
            scene.on_exit()
            scene.destroy()

    def test_spirit_light_present_after_on_enter(self, real_context: GameContext, display: pygame.Surface) -> None:
        """The light must survive StageScene._setup_lighting()'s clear()."""
        from src.stages.stage3_2_el_hall.stage3_2_el_hall import Stage3_2_ElHall

        scene = Stage3_2_ElHall(real_context)
        scene.awake()
        scene.start()
        scene.on_enter()
        try:
            assert scene._spirit_light.light in scene._lighting.lights
        finally:
            scene.on_exit()
            scene.destroy()
