"""Optional ModernGL (OpenGL 3.3) GPU presenter with pixel-crisp shaders & graceful SW fallback."""

from __future__ import annotations

from dataclasses import dataclass
import math
import pygame

try:
    import moderngl  # type: ignore
    HAS_MODERNGL = True
except Exception:
    moderngl = None
    HAS_MODERNGL = False


@dataclass
class ShaderSettings:
    """Toggleable post-processing flags persisted safely in user settings."""
    bloom: bool = True
    color_grade: bool = True
    vignette: bool = True
    film_grain: bool = False
    crt_scanlines: bool = False
    chromatic_hit: bool = True
    heat_shimmer: bool = True
    water_distortion: bool = True


_VERT_SHADER = """
#version 330 core
in vec2 in_pos;
in vec2 in_uv;
out vec2 v_uv;
void main() {
    v_uv = in_uv;
    gl_Position = vec4(in_pos, 0.0, 1.0);
}
"""

_FRAG_SHADER = """
#version 330 core
uniform sampler2D u_tex;
uniform vec2 u_res;
uniform vec2 u_subpixel;
uniform float u_time;
uniform float u_chroma;
uniform float u_heat;
uniform float u_water;
uniform float u_bloom;
uniform float u_vignette;
uniform float u_grain;
uniform float u_crt;
uniform vec3 u_grade;
in vec2 v_uv;
out vec4 fragColor;

float hash12(vec2 p) {
    vec3 p3 = fract(vec3(p.xyx) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
}

void main() {
    vec2 uv = v_uv + (u_subpixel / u_res);

    // Subtle heat shimmer / water ripple distortion
    if (u_heat > 0.01) {
        uv.x += sin(uv.y * 52.0 + u_time * 9.0) * 0.0012 * u_heat;
    }
    if (u_water > 0.01) {
        uv.y += cos(uv.x * 46.0 + u_time * 6.0) * 0.0010 * u_water;
    }

    vec3 col;
    if (u_chroma > 0.001) {
        float off = u_chroma * 0.0035;
        col.r = texture(u_tex, uv + vec2(off, 0.0)).r;
        col.g = texture(u_tex, uv).g;
        col.b = texture(u_tex, uv - vec2(off, 0.0)).b;
    } else {
        col = texture(u_tex, uv).rgb;
    }

    // Lightweight emissive bloom tap (4 cardinal nearest neighbors)
    if (u_bloom > 0.01) {
        vec2 px = 1.0 / u_res;
        vec3 b = (
            texture(u_tex, uv + vec2(px.x, 0.0)).rgb +
            texture(u_tex, uv - vec2(px.x, 0.0)).rgb +
            texture(u_tex, uv + vec2(0.0, px.y)).rgb +
            texture(u_tex, uv - vec2(0.0, px.y)).rgb
        ) * 0.25;
        float lum = dot(b, vec3(0.299, 0.587, 0.114));
        col += b * smoothstep(0.62, 1.0, lum) * (0.28 * u_bloom);
    }

    // Per-biome subtle color grade
    col *= u_grade;

    // Optional CRT scanlines
    if (u_crt > 0.01) {
        float scan = 0.88 + 0.12 * sin(v_uv.y * u_res.y * 3.14159 * 2.0);
        col *= mix(1.0, scan, u_crt);
    }

    // Subtle film grain
    if (u_grain > 0.01) {
        col += (hash12(floor(v_uv * u_res) + u_time) - 0.5) * 0.03 * u_grain;
    }

    // Soft arcade vignette
    if (u_vignette > 0.01) {
        float d = distance(v_uv, vec2(0.5));
        col *= mix(1.0, smoothstep(0.85, 0.32, d), 0.35 * u_vignette);
    }

    fragColor = vec4(clamp(col, 0.0, 1.0), 1.0);
}
"""


class GPUPresenter:
    """Presents the 480x270 canvas via OpenGL 3.3 shaders or nearest-neighbor software fallback."""

    def __init__(self, virtual_w: int, virtual_h: int, use_gpu: bool = True) -> None:
        self.virtual_w = virtual_w
        self.virtual_h = virtual_h
        self.settings = ShaderSettings()
        self.backend = "software"
        self.draw_calls = 1
        self._ctx = None
        self._prog = None
        self._vao = None
        self._tex = None
        self._scan_surf: pygame.Surface | None = None

        if use_gpu and HAS_MODERNGL:
            self._try_init_gl()

    def _try_init_gl(self) -> None:
        try:
            ctx = moderngl.create_context()
            prog = ctx.program(vertex_shader=_VERT_SHADER, fragment_shader=_FRAG_SHADER)
            import array
            verts = array.array("f", [
                -1.0, -1.0, 0.0, 1.0,
                 1.0, -1.0, 1.0, 1.0,
                -1.0,  1.0, 0.0, 0.0,
                 1.0,  1.0, 1.0, 0.0,
            ])
            vbo = ctx.buffer(verts.tobytes())
            vao = ctx.simple_vertex_array(prog, vbo, "in_pos", "in_uv")
            tex = ctx.texture((self.virtual_w, self.virtual_h), 4)
            tex.filter = (moderngl.NEAREST, moderngl.NEAREST)
            self._ctx = ctx
            self._prog = prog
            self._vao = vao
            self._tex = tex
            self.backend = "opengl"
        except Exception:
            self.backend = "software"

    def _get_scanlines(self, w: int, h: int) -> pygame.Surface:
        if self._scan_surf is None or self._scan_surf.get_size() != (w, h):
            s = pygame.Surface((w, h), pygame.SRCALPHA)
            for y in range(0, h, 3):
                s.fill((0, 0, 0, 42), (0, y, w, 1))
            self._scan_surf = s
        return self._scan_surf

    def reinit_gl(self) -> None:
        """Rebuilds ModernGL context/shaders cleanly after an OS display-mode switch if needed."""
        self._ctx = None
        self._prog = None
        self._vao = None
        self._tex = None
        if HAS_MODERNGL:
            self._try_init_gl()

    def present(
        self,
        screen: pygame.Surface,
        canvas: pygame.Surface,
        offset_x: int,
        offset_y: int,
        dest_w: int,
        dest_h: int,
        *,
        time_s: float = 0.0,
        subpixel: tuple[float, float] = (0.0, 0.0),
        chroma: float = 0.0,
        heat: float = 0.0,
        water: float = 0.0,
        grade: tuple[float, float, float] = (1.0, 1.0, 1.0),
    ) -> None:
        """Presents `canvas` cleanly using GL shaders (if active) or crisp nearest-neighbor SW scale."""
        self.draw_calls = 1
        if self.backend == "opengl" and self._ctx is not None and self._tex is not None and self._prog is not None:
            try:
                raw = pygame.image.tobytes(canvas, "RGBA")
                self._tex.write(raw)
                # Ensure default framebuffer is bound and viewport matches live OS window coords
                self._ctx.screen.use()
                win_w, win_h = pygame.display.get_window_size()
                self._ctx.viewport = (0, 0, max(1, win_w), max(1, win_h))
                self._ctx.clear(0.04, 0.05, 0.06)
                # OpenGL viewport origin is bottom-left -> flip Y offset for top-down letterboxing!
                gl_y = max(0, win_h - (offset_y + dest_h))
                self._ctx.viewport = (offset_x, gl_y, max(1, dest_w), max(1, dest_h))
                self._tex.use(0)
                p = self._prog
                p["u_tex"] = 0
                p["u_res"] = (float(self.virtual_w), float(self.virtual_h))
                p["u_subpixel"] = subpixel
                p["u_time"] = time_s
                p["u_chroma"] = chroma if self.settings.chromatic_hit else 0.0
                p["u_heat"] = heat if self.settings.heat_shimmer else 0.0
                p["u_water"] = water if self.settings.water_distortion else 0.0
                p["u_bloom"] = 1.0 if self.settings.bloom else 0.0
                p["u_vignette"] = 1.0 if self.settings.vignette else 0.0
                p["u_grain"] = 1.0 if self.settings.film_grain else 0.0
                p["u_crt"] = 1.0 if self.settings.crt_scanlines else 0.0
                p["u_grade"] = grade if self.settings.color_grade else (1.0, 1.0, 1.0)
                self._vao.render(moderngl.TRIANGLE_STRIP)
                pygame.display.flip()
                return
            except Exception:
                # Never leave the player staring at a blank window if the GL context is lost
                self.backend = "software"

        # Graceful nearest-neighbor CPU fallback (+ optional software CRT scanlines & hit tint!)
        screen.fill((10, 12, 16))
        scaled = pygame.transform.scale(canvas, (dest_w, dest_h))
        screen.blit(scaled, (offset_x, offset_y))
        if self.settings.crt_scanlines:
            screen.blit(self._get_scanlines(dest_w, dest_h), (offset_x, offset_y))
            self.draw_calls += 1
        pygame.display.flip()
