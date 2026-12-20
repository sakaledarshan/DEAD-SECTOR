"""Cross-platform input handler supporting keyboard, mouse, and SDL gamepads."""

from __future__ import annotations

from dataclasses import dataclass
import math
import sys

import pygame

# Optional Windows physical mouse poll kept strictly behind platform guard so
# Linux/macOS run cleanly on pure SDL input.
_WIN_USER32 = None
if sys.platform == "win32":
    try:
        import ctypes
        _WIN_USER32 = ctypes.windll.user32
    except Exception:
        _WIN_USER32 = None

VK_LBUTTON = 0x01
VK_RBUTTON = 0x02


def win_mouse_down(vk_code: int) -> bool:
    """Reads physical Windows mouse button state if available; False on other OSes."""
    if _WIN_USER32 is None:
        return False
    try:
        return bool(_WIN_USER32.GetAsyncKeyState(vk_code) & 0x8000)
    except Exception:
        return False


@dataclass
class PadState:
    """Snapshot of the active gamepad axes and triggers for a frame."""
    connected: bool = False
    move_x: float = 0.0
    move_y: float = 0.0
    aim_x: float = 0.0
    aim_y: float = 0.0
    aim_active: bool = False
    fire_held: bool = False
    grenade_pressed: bool = False
    reload_pressed: bool = False
    dash_pressed: bool = False
    weapon_delta: int = 0
    pause_pressed: bool = False


class InputHandler:
    """Unifies keyboard, mouse, and first connected gamepad without breaking SDL events."""

    DEADZONE = 0.22

    def __init__(self, headless: bool = False) -> None:
        self.headless = headless
        self.joystick: pygame.joystick.JoystickType | None = None
        self._prev_buttons: dict[int, bool] = {}
        self._prev_rt: bool = False
        self._prev_lt: bool = False
        if not headless:
            self._init_joystick()

    def _init_joystick(self) -> None:
        try:
            pygame.joystick.init()
            if pygame.joystick.get_count() > 0:
                self.joystick = pygame.joystick.Joystick(0)
                self.joystick.init()
        except Exception:
            self.joystick = None

    def handle_device_event(self, event: pygame.event.Event) -> None:
        """Tracks hot-plugged gamepads gracefully."""
        if self.headless:
            return
        if event.type == pygame.JOYDEVICEADDED and self.joystick is None:
            try:
                self.joystick = pygame.joystick.Joystick(event.device_index)
                self.joystick.init()
            except Exception:
                self.joystick = None
        elif event.type == pygame.JOYDEVICEREMOVED and self.joystick is not None:
            try:
                if event.instance_id == self.joystick.get_instance_id():
                    self.joystick = None
            except Exception:
                self.joystick = None

    def _axis(self, idx: int) -> float:
        if self.joystick is None or idx >= self.joystick.get_numaxes():
            return 0.0
        v = float(self.joystick.get_axis(idx))
        return 0.0 if abs(v) < self.DEADZONE else v

    def _btn_edge(self, idx: int) -> bool:
        if self.joystick is None or idx >= self.joystick.get_numbuttons():
            return False
        cur = bool(self.joystick.get_button(idx))
        prev = self._prev_buttons.get(idx, False)
        self._prev_buttons[idx] = cur
        return cur and not prev

    def _btn_held(self, idx: int) -> bool:
        if self.joystick is None or idx >= self.joystick.get_numbuttons():
            return False
        return bool(self.joystick.get_button(idx))

    def poll_gamepad(self) -> PadState:
        """Reads the first connected controller using standard Xbox/SDL mappings."""
        st = PadState()
        if self.joystick is None:
            return st
        st.connected = True
        st.move_x = self._axis(0)
        st.move_y = self._axis(1)
        ax = self._axis(2)
        ay = self._axis(3)
        if math.hypot(ax, ay) > self.DEADZONE:
            st.aim_x = ax
            st.aim_y = ay
            st.aim_active = True

        # Right trigger (axis 5) or A/RB-alt button (0) to fire
        rt_held = (self.joystick.get_numaxes() > 5 and self.joystick.get_axis(5) > 0.25) or self._btn_held(0)
        lt_held = self.joystick.get_numaxes() > 4 and self.joystick.get_axis(4) > 0.35
        st.fire_held = rt_held
        st.grenade_pressed = (lt_held and not self._prev_lt) or self._btn_edge(1)  # B or LT
        self._prev_rt = rt_held
        self._prev_lt = lt_held

        st.reload_pressed = self._btn_edge(2)  # X
        st.dash_pressed = self._btn_edge(3) or self._btn_edge(4)  # Y or LB
        if self._btn_edge(5):  # RB cycles weapon forward
            st.weapon_delta = 1
        st.pause_pressed = self._btn_edge(7)  # Start
        return st

    def is_left_mouse_held(self, event_down: bool) -> bool:
        if event_down or win_mouse_down(VK_LBUTTON):
            return True
        if self.headless:
            return False
        try:
            return bool(pygame.mouse.get_pressed(3)[0])
        except Exception:
            return False

    def is_right_mouse_held(self) -> bool:
        if win_mouse_down(VK_RBUTTON):
            return True
        if self.headless:
            return False
        try:
            return bool(pygame.mouse.get_pressed(3)[2])
        except Exception:
            return False
