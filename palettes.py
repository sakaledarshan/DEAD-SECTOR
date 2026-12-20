"""Locked 16-bit hue-shifted biome palettes (4-step material ramps) & global top-left lighting helpers."""

from __future__ import annotations

from dataclasses import dataclass

RGB = tuple[int, int, int]


@dataclass(frozen=True)
class MaterialRamp:
    """4-step hue-shifted pixel-art color ramp (cool shadow -> warm highlight)."""
    shadow: RGB
    base: RGB
    light: RGB
    highlight: RGB


@dataclass(frozen=True)
class BiomePalette:
    biome_id: str
    ground_main: MaterialRamp
    ground_alt: MaterialRamp
    wall: MaterialRamp
    cover: MaterialRamp
    accent: RGB
    hazard: RGB
    shadow_tint: RGB


def selective_outline(col: RGB, factor: float = 0.36, blue_bias: int = 16) -> RGB:
    """Computes a crisp 1px hue-shifted selective outline (darker cool tone, never pure black)."""
    return (
        max(14, int(col[0] * factor)),
        max(14, int(col[1] * factor)),
        min(255, max(20, int(col[2] * factor) + blue_bias)),
    )


def cast_shadow_rgb(floor_col: RGB, cool_shift: int = 10) -> RGB:
    """Darkens the underlying floor color with a cool blue-purple shift for grounded cast shadows."""
    return (
        max(8, int(floor_col[0] * 0.56)),
        max(8, int(floor_col[1] * 0.58)),
        min(255, max(14, int(floor_col[2] * 0.64) + cool_shift)),
    )


BIOME_PALETTES: dict[str, BiomePalette] = {
    "city": BiomePalette(
        "city",
        ground_main=MaterialRamp((44, 46, 56), (60, 62, 68), (74, 76, 82), (92, 94, 100)),
        ground_alt=MaterialRamp((88, 90, 98), (118, 120, 124), (140, 140, 142), (168, 166, 160)),
        wall=MaterialRamp((48, 38, 42), (78, 58, 52), (104, 76, 66), (132, 98, 84)),
        cover=MaterialRamp((76, 82, 92), (118, 124, 132), (156, 162, 168), (196, 200, 204)),
        accent=(238, 184, 64),
        hazard=(224, 62, 48),
        shadow_tint=(18, 22, 34),
    ),
    "biolab": BiomePalette(
        "biolab",
        ground_main=MaterialRamp((82, 102, 112), (112, 134, 140), (142, 164, 166), (176, 196, 194)),
        ground_alt=MaterialRamp((52, 66, 76), (72, 88, 96), (96, 116, 124), (124, 148, 152)),
        wall=MaterialRamp((34, 46, 56), (54, 70, 78), (78, 98, 108), (112, 138, 146)),
        cover=MaterialRamp((44, 64, 72), (74, 102, 110), (118, 152, 158), (168, 212, 212)),
        accent=(116, 238, 216),
        hazard=(132, 242, 54),
        shadow_tint=(16, 28, 38),
    ),
    "bayou": BiomePalette(
        "bayou",
        ground_main=MaterialRamp((30, 44, 34), (46, 64, 44), (62, 82, 54), (86, 112, 68)),
        ground_alt=MaterialRamp((62, 44, 32), (96, 68, 44), (128, 94, 58), (164, 126, 78)),
        wall=MaterialRamp((32, 40, 28), (54, 66, 40), (78, 94, 54), (112, 130, 74)),
        cover=MaterialRamp((56, 42, 30), (88, 66, 44), (124, 96, 62), (162, 130, 84)),
        accent=(244, 192, 88),
        hazard=(98, 168, 56),
        shadow_tint=(14, 24, 20),
    ),
    "smeltery": BiomePalette(
        "smeltery",
        ground_main=MaterialRamp((36, 32, 40), (58, 52, 56), (78, 70, 72), (104, 94, 92)),
        ground_alt=MaterialRamp((28, 24, 30), (44, 40, 44), (66, 58, 58), (92, 82, 78)),
        wall=MaterialRamp((32, 28, 34), (52, 46, 48), (74, 66, 66), (102, 92, 88)),
        cover=MaterialRamp((48, 44, 52), (82, 78, 86), (122, 116, 122), (168, 160, 162)),
        accent=(248, 152, 46),
        hazard=(255, 118, 28),
        shadow_tint=(20, 14, 22),
    ),
    "frost": BiomePalette(
        "frost",
        ground_main=MaterialRamp((128, 148, 178), (168, 188, 212), (202, 218, 234), (234, 244, 252)),
        ground_alt=MaterialRamp((88, 132, 174), (124, 174, 212), (164, 212, 240), (214, 242, 255)),
        wall=MaterialRamp((68, 82, 102), (98, 114, 132), (132, 148, 166), (176, 192, 208)),
        cover=MaterialRamp((72, 102, 132), (112, 152, 188), (156, 196, 228), (212, 236, 252)),
        accent=(252, 166, 72),
        hazard=(98, 212, 252),
        shadow_tint=(68, 88, 126),
    ),
    "carnival": BiomePalette(
        "carnival",
        ground_main=MaterialRamp((92, 48, 56), (136, 68, 66), (166, 104, 88), (196, 148, 122)),
        ground_alt=MaterialRamp((116, 98, 88), (158, 136, 114), (196, 172, 142), (232, 214, 182)),
        wall=MaterialRamp((72, 34, 42), (118, 50, 48), (168, 68, 58), (214, 104, 82)),
        cover=MaterialRamp((98, 64, 46), (146, 98, 64), (194, 142, 84), (238, 198, 112)),
        accent=(255, 208, 78),
        hazard=(248, 84, 168),
        shadow_tint=(38, 22, 34),
    ),
    "canyon": BiomePalette(
        "canyon",
        ground_main=MaterialRamp((126, 74, 52), (168, 110, 68), (196, 138, 88), (224, 172, 118)),
        ground_alt=MaterialRamp((98, 52, 40), (142, 82, 54), (176, 108, 68), (212, 142, 92)),
        wall=MaterialRamp((88, 42, 36), (132, 62, 42), (172, 88, 54), (208, 124, 76)),
        cover=MaterialRamp((78, 52, 36), (122, 82, 50), (164, 118, 74), (206, 162, 108)),
        accent=(246, 196, 86),
        hazard=(228, 72, 42),
        shadow_tint=(68, 38, 34),
    ),
    "subway": BiomePalette(
        "subway",
        ground_main=MaterialRamp((62, 68, 82), (96, 104, 118), (124, 132, 146), (156, 164, 176)),
        ground_alt=MaterialRamp((32, 34, 42), (48, 50, 58), (68, 72, 82), (94, 98, 110)),
        wall=MaterialRamp((36, 44, 56), (62, 74, 88), (92, 106, 120), (132, 148, 162)),
        cover=MaterialRamp((68, 76, 92), (112, 122, 136), (154, 164, 178), (202, 212, 224)),
        accent=(98, 228, 255),
        hazard=(232, 186, 54),
        shadow_tint=(18, 24, 38),
    ),
}
