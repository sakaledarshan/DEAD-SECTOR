"""Tests colorblind mode pixel transformation & saves 1-biome comparison snapshots."""

from __future__ import annotations

import os
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from pathlib import Path
import time
import pygame

from colorblind import apply_colorblind_filter
from main import DeadSectorGame


def test_colorblind_modes() -> None:
    out = Path("snapshots/colorblind")
    out.mkdir(parents=True, exist_ok=True)
    g = DeadSectorGame(headless=True, force_software=True)
    g.start_biome_idx = 0
    g.start_new_run()
    g.save.settings["colorblind_mode"] = "none"
    g._render()
    base = g.canvas.copy()
    base_bytes = pygame.image.tobytes(base, "RGB")
    pygame.image.save(base, str(out / "cb_none.png"))

    # Confirm 'none' is an exact no-op
    test_none = base.copy()
    apply_colorblind_filter(test_none, "none")
    assert pygame.image.tobytes(test_none, "RGB") == base_bytes, "'none' modified pixels!"

    for mode in ("protanopia", "deuteranopia", "tritanopia"):
        s = base.copy()
        t0 = time.perf_counter()
        apply_colorblind_filter(s, mode)
        ms = (time.perf_counter() - t0) * 1000.0
        mod_bytes = pygame.image.tobytes(s, "RGB")
        assert mod_bytes != base_bytes, f"{mode} did not alter any pixels!"
        assert ms < 5.0, f"{mode} took too long: {ms:.2f} ms"
        pygame.image.save(s, str(out / f"cb_{mode}.png"))
        print(f"[PASS] colorblind={mode:12s} | frame cost={ms:.3f} ms")


if __name__ == "__main__":
    test_colorblind_modes()
