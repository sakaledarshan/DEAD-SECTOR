"""Tests integer scaling dimensions and exact screen <-> virtual round-trip accuracy."""

from __future__ import annotations

from camera import Camera
from settings import VIRTUAL_H, VIRTUAL_W


def test_integer_and_fit_scaling() -> None:
    cam = Camera()
    cases = [
        (960, 540, 2.0, 0, 0),
        (1280, 720, 2.0, 160, 90),
        (1440, 810, 3.0, 0, 0),
        (1920, 1080, 4.0, 0, 0),
        (2560, 1440, 5.0, 80, 45),
    ]
    for sw, sh, exp_s, exp_ox, exp_oy in cases:
        cam.integer_scaling = True
        dw, dh = cam.update_letterbox(sw, sh)
        assert cam.view_scale == exp_s, f"{sw}x{sh}: got scale {cam.view_scale}, expected {exp_s}"
        assert (dw, dh) == (int(VIRTUAL_W * exp_s), int(VIRTUAL_H * exp_s))
        assert (cam.view_offset_x, cam.view_offset_y) == (exp_ox, exp_oy)
        # Round-trip accuracy at multiple virtual coordinates
        for vx, vy in ((0, 0), (120, 80), (240, 135), (479, 269)):
            sx = int(round(cam.view_offset_x + vx * cam.view_scale))
            sy = int(round(cam.view_offset_y + vy * cam.view_scale))
            rvx, rvy = cam.screen_to_virtual(sx, sy, sw, sh)
            assert abs(rvx - vx) < 0.01 and abs(rvy - vy) < 0.01, f"INT RT fail at {sw}x{sh}: {(vx,vy)} -> {(rvx,rvy)}"

        # FIT mode fractional check
        cam.integer_scaling = False
        dw_f, dh_f = cam.update_letterbox(sw, sh)
        exp_f = min(sw / VIRTUAL_W, sh / VIRTUAL_H)
        assert abs(cam.view_scale - exp_f) < 1e-6
        assert (dw_f, dh_f) == (int(round(VIRTUAL_W * exp_f)), int(round(VIRTUAL_H * exp_f)))
        for vx, vy in ((10, 15), (240, 135), (450, 250)):
            sx = int(round(cam.view_offset_x + vx * cam.view_scale))
            sy = int(round(cam.view_offset_y + vy * cam.view_scale))
            rvx, rvy = cam.screen_to_virtual(sx, sy, sw, sh)
            assert abs(rvx - vx) < 0.6 and abs(rvy - vy) < 0.6, f"FIT RT fail at {sw}x{sh}: {(vx,vy)} -> {(rvx,rvy)}"

    print("[PASS] Integer (2x/3x/4x/5x) and FIT scaling + round-trip tests passed!")


if __name__ == "__main__":
    test_integer_and_fit_scaling()
