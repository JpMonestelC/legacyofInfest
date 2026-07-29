"""
Module: stage3_2_el_hall
System: stage (student assignment)
Academic Unit: Unit II (Vector Math), Unit III (Curves & Interpolation),
               Unit VI (Geometric Transformations)
Description: Student Stage — "3-2 El Hall" (Jose Pablo Monestel). Traversal
stage set in the Sede Heredia campus's grand entrance hall, per the world
design (docs/16_WORLD_DESIGN.md §5.3 "Stage 3-2 — El Hall"). Built from
student_templates/stage_template, following StageScene like every other
stage in the game.

Adds one custom, scene-owned object — HallSpiritLight — that is not part of
the TMX entity registry: a wandering light that traces a Catmull-Rom path
through the hall's skylight shafts using CurveTools, orbits on a rotating
offset (a geometric transformation), and fades its brightness with the
player's distance using the vector helpers in src/engine/utils/math_utils.py.
See README_template.md in this folder for the full design worksheet.

Test with:
   python main.py --stage stage3_2_el_hall
"""
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import pygame

from src.engine.core import settings
from src.engine.utils import math_utils
from src.framework.processing.curve_tools import CurveTools
from src.framework.scenes.stage_scene import StageScene
from src.framework.vfx.lighting import LightSource

if TYPE_CHECKING:
    from src.engine.core.game_context import GameContext


class HallSpiritLight:
    """A wandering light that drifts along the hall's skylight shafts.

    Position each frame is: a point sampled from a Catmull-Rom spline
    (``CurveTools.catmull_rom`` / ``CurveTools.sample_path``) through
    ``waypoints``, plus a small offset rotated continuously around that point
    (``pygame.Vector2.rotate`` — a 2D rotation transform) so the light
    orbits its own path instead of just sliding along it. Brightness is
    driven by ``math_utils.vec2_distance`` to the player, smoothed with
    ``math_utils.lerp`` so it never snaps.
    """

    def __init__(
        self,
        waypoints: list[tuple[float, float]],
        samples: int = 180,
        speed: float = 0.10,
        orbit_radius: float = 10.0,
        orbit_speed_deg: float = 70.0,
        color: tuple[int, int, int] = (180, 210, 255),
        light_radius: float = 70.0,
    ) -> None:
        self._path: list[tuple[float, float]] = CurveTools.catmull_rom(waypoints, samples)
        self._t: float = 0.0
        self._speed: float = speed
        self._angle_deg: float = 0.0
        self._orbit_radius: float = orbit_radius
        self._orbit_speed_deg: float = orbit_speed_deg
        self.position: pygame.Vector2 = pygame.Vector2(self._path[0])
        self.light: LightSource = LightSource(
            position=pygame.Vector2(self.position),
            radius=light_radius,
            color=color,
            intensity=0.5,
            flicker=True,
            flicker_speed=1.5,
            flicker_amount=0.08,
        )

    def update(self, dt: float, player_position: pygame.Vector2) -> None:
        # Ping-pong t in [0, 1] instead of snapping back to the start, and
        # ease the turnaround with math_utils so it reads as a drift, not a
        # tick-tock.
        self._t += self._speed * dt
        phase = self._t % 2.0
        linear_t = phase if phase <= 1.0 else 2.0 - phase
        eased_t = math_utils.ease_in_out_quad(linear_t)
        base_x, base_y = CurveTools.sample_path(self._path, eased_t)

        self._angle_deg = (self._angle_deg + self._orbit_speed_deg * dt) % 360.0
        offset = pygame.Vector2(self._orbit_radius, 0.0).rotate(self._angle_deg)
        self.position = pygame.Vector2(base_x, base_y) + offset
        self.light.position = pygame.Vector2(self.position)

        distance = math_utils.vec2_distance(self.position, player_position)
        proximity = 1.0 - math_utils.clamp(distance / 220.0, 0.0, 1.0)
        target_intensity = math_utils.lerp(0.35, 1.0, proximity)
        self.light.intensity = math_utils.lerp(
            self.light.intensity, target_intensity, min(1.0, dt * 3.0),
        )

    def draw(self, surface: pygame.Surface, camera_offset: pygame.Vector2) -> None:
        screen = self.position - camera_offset
        if not (-20 <= screen.x <= surface.get_width() + 20
                and -20 <= screen.y <= surface.get_height() + 20):
            return
        r = 10
        glow = pygame.Surface((r * 4, r * 4), pygame.SRCALPHA)
        alpha = min(255, int(60 + 140 * self.light.get_current_intensity()))
        pygame.draw.circle(glow, (*self.light.color, alpha), (r * 2, r * 2), r * 2)
        pygame.draw.circle(glow, (255, 255, 255, min(255, alpha + 60)), (r * 2, r * 2), max(1, r // 3))
        surface.blit(glow, (screen.x - r * 2, screen.y - r * 2), special_flags=pygame.BLEND_RGBA_ADD)


class Stage3_2_ElHall(StageScene):
    """Stage 3-2 — El Hall (student assignment: Jose Pablo Monestel).

    A wide traversal stage in Sede Heredia's entrance hall: floor level,
    twin balconies reached by staircases, and skylights overhead. See
    README_template.md in this folder for the design worksheet and the
    academic concepts demonstrated.
    """

    STAGE_ID: str = "stage3_2_el_hall"
    STAGE_NAME: str = "3-2 EL HALL"
    ZONE: int = 3

    TMX_PATH = settings.ASSETS_DIR / "maps/stage3_2_el_hall/stage3_2_el_hall.tmx"

    #: Waypoints for the spirit light's Catmull-Rom path, roughly tracing the
    #: three skylight shafts declared in the TMX Terrain_Detail layer
    #: (columns 20, 40, 60 at TS=16 -> x=320, 640, 960).
    _SPIRIT_WAYPOINTS: list[tuple[float, float]] = [
        (320.0, 48.0),
        (640.0, 88.0),
        (960.0, 48.0),
        (640.0, 24.0),
    ]

    def __init__(self, context: GameContext) -> None:
        super().__init__(context, Path(self.TMX_PATH))
        self._spirit_light = HallSpiritLight(self._SPIRIT_WAYPOINTS)

    def on_enter(self) -> None:
        # Runs after StageScene.on_enter(), which is where _setup_lighting()
        # clears and rebuilds the light list from the TMX. Adding our light
        # any earlier (e.g. from on_stage_start(), which StageScene calls
        # before _setup_lighting()) would have it wiped out immediately.
        super().on_enter()
        self._lighting.add_light(self._spirit_light.light)

    def update(self, dt: float) -> None:
        super().update(dt)
        if self._player is not None:
            self._spirit_light.update(dt, self._player.position)

    def draw(self, surface: pygame.Surface) -> None:
        super().draw(surface)
        if self._stage_data is not None and self._player is not None:
            self._spirit_light.draw(surface, self._camera.offset)
