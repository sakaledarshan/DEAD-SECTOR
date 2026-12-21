"""Standalone Windows executable builder for DEAD SECTOR (PyInstaller).

Usage:
  .\\.venv\\Scripts\\python.exe -m pip install pyinstaller
  .\\.venv\\Scripts\\python.exe tools\\build_exe.py

Outputs:
  dist/DeadSector.exe (single-file desktop game bundling assets/, data/, and app icon)
"""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent


def _ensure_icon() -> Path:
    """Builds a crisp multi-res assets/icon.ico from the upgraded player sprite if missing."""
    ico = ROOT / "assets" / "icon.ico"
    if ico.exists():
        return ico
    try:
        import pygame
        pygame.init()
        strip = pygame.image.load(str(ROOT / "assets" / "player_strip.png"))
        frame = strip.subsurface((0, 0, 32, strip.get_height())).copy()
        canvas = pygame.Surface((64, 64), pygame.SRCALPHA)
        canvas.fill((20, 24, 34, 255))
        pygame.draw.rect(canvas, (230, 178, 56), (2, 2, 60, 60), 3)
        scaled = pygame.transform.scale(frame, (48, 54))
        canvas.blit(scaled, (8, 5))
        png_tmp = ROOT / "assets" / "_icon_tmp.png"
        pygame.image.save(canvas, str(png_tmp))
        ico_src = png_tmp
        try:
            from PIL import Image  # type: ignore
            im = Image.open(png_tmp)
            im.save(ico, format="ICO", sizes=[(16, 16), (32, 32), (48, 48), (64, 64)])
            png_tmp.unlink(missing_ok=True)
            return ico
        except Exception:
            return ico_src
    except Exception:
        return ico


def main() -> int:
    icon = _ensure_icon()
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onefile",
        "--noconsole",
        "--name", "DeadSector",
        "--add-data", f"{ROOT / 'assets'};assets",
        "--add-data", f"{ROOT / 'data'};data",
        "--hidden-import", "moderngl",
        "--hidden-import", "glcontext",
    ]
    if icon.exists():
        cmd.extend(["--icon", str(icon)])
    cmd.append(str(ROOT / "main.py"))
    print("Running:", " ".join(cmd))
    return subprocess.call(cmd, cwd=str(ROOT))


if __name__ == "__main__":
    raise SystemExit(main())
