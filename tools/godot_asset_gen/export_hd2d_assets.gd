extends Node2D
## Godot 4.8 headless HD-2D pixel-art asset generator for DEAD SECTOR.
## Produces crisp high-detail RGBA albedo PNGs + matching emissive *_glow.png masks
## + tangent-space *_normal.png maps straight into ../assets/.

const OUT_DIR := "res://../assets"

func _ready() -> void:
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(OUT_DIR))
	var count := 0

	# --- 1. Subway / City Glowing Cyber Vending & News Terminal ---
	count += _save_pair("vending_machine", _make_vending_albedo(), _make_vending_glow())
	# --- 2. City Streetlamp (warm arched amber bulb) ---
	count += _save_pair("streetlamp", _make_streetlamp_albedo(), _make_streetlamp_glow())
	# --- 3. Bayou Oil Lantern Post ---
	count += _save_pair("lantern_post", _make_lantern_albedo(), _make_lantern_glow())
	# --- 4. Smeltery Blast Furnace (blazing molten mouth) ---
	count += _save_pair("furnace", _make_furnace_albedo(), _make_furnace_glow())
	# --- 5. Frost Base Burning Oil Barrel ---
	count += _save_pair("burning_barrel", _make_burn_barrel_albedo(), _make_burn_barrel_glow())
	# --- 6. Bio-Lab Biohazard Barrel (seeping neon acid) ---
	count += _save_pair("bio_barrel", _make_bio_barrel_albedo(), _make_bio_barrel_glow())
	# --- 7. Explosive Red Gas Canister ---
	count += _save_pair("gas_canister", _make_gas_albedo(), _make_gas_glow())
	# --- 8. Bio-Lab Computer & Specimen Console Desk ---
	count += _save_pair("lab_desk", _make_lab_desk_albedo(), _make_lab_desk_glow())
	# --- 9. Bio-Lab Blood-Stained Hospital Gurney ---
	count += _save_single("gurney", _make_gurney_albedo())
	# --- 10. Dead Carnival Ornate Ticket Booth (glowing marquee) ---
	count += _save_pair("ticket_booth", _make_ticket_albedo(), _make_ticket_glow())
	# --- 11. Dead Carnival Glowing Popcorn Cart ---
	count += _save_pair("popcorn_cart", _make_popcorn_albedo(), _make_popcorn_glow())
	# --- 12. Subway Tiled Concrete Pillar (hanging amber lantern) ---
	count += _save_pair("subway_pillar", _make_pillar_albedo(), _make_pillar_glow())
	# --- 13. Subway Brushed-Steel Turnstile (glowing status LED) ---
	count += _save_pair("turnstile", _make_turnstile_albedo(), _make_turnstile_glow())
	# --- 14. Subway Weathered Wooden Bench ---
	count += _save_single("bench", _make_bench_albedo())
	# --- 15. Frost Base Radar Dish (blinking aviation beacon) ---
	count += _save_pair("radar_dish", _make_radar_albedo(), _make_radar_glow())
	# --- 16. High-Detail Vehicles with Glowing Headlights & Taillights ---
	count += _save_pair("car_rust", _make_car_albedo(Color("#7a5a40"), Color("#a67e58"), Color("#5d3320"), 11), _make_car_glow())
	count += _save_pair("car_tan", _make_car_albedo(Color("#948666"), Color("#bdb088"), Color("#6b442a"), 23), _make_car_glow())
	count += _save_pair("car_grey", _make_car_albedo(Color("#747c88"), Color("#9da7b5"), Color("#5b3b2c"), 37), _make_car_glow())
	count += _save_pair("canyon_pickup", _make_pickup_albedo(), _make_pickup_glow())

	print("[GODOT HD-2D] Exported %d asset files to %s" % [count, ProjectSettings.globalize_path(OUT_DIR)])
	get_tree().quit(0)

# ---------------------------------------------------------------------------
# Save & Post-Processing Helpers
# ---------------------------------------------------------------------------

func _save_single(name: String, albedo: Image) -> int:
	var base := ProjectSettings.globalize_path(OUT_DIR) + "/" + name
	albedo.save_png(base + ".png")
	_make_normal(albedo).save_png(base + "_normal.png")
	return 2

func _save_pair(name: String, albedo: Image, glow: Image) -> int:
	var base := ProjectSettings.globalize_path(OUT_DIR) + "/" + name
	albedo.save_png(base + ".png")
	glow.save_png(base + "_glow.png")
	_make_normal(albedo).save_png(base + "_normal.png")
	return 3

func _make_img(w: int, h: int) -> Image:
	return Image.create(w, h, false, Image.FORMAT_RGBA8)

func _rect(img: Image, x: int, y: int, w: int, h: int, col: Color) -> void:
	for py in range(y, y + h):
		for px in range(x, x + w):
			if px >= 0 and px < img.get_width() and py >= 0 and py < img.get_height():
				img.set_pixel(px, py, col)

func _px(img: Image, x: int, y: int, col: Color) -> void:
	if x >= 0 and x < img.get_width() and y >= 0 and y < img.get_height():
		img.set_pixel(x, y, col)

func _grit(img: Image, seed_val: int, strength: float = 0.045) -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = seed_val
	for y in range(img.get_height()):
		for x in range(img.get_width()):
			var c := img.get_pixel(x, y)
			if c.a > 0.1 and (x + y) % 2 == 0 and rng.randf() < 0.42:
				var d := rng.randf_range(-strength, strength)
				img.set_pixel(x, y, Color(clampf(c.r + d, 0, 1), clampf(c.g + d, 0, 1), clampf(c.b + d, 0, 1), c.a))

func _make_normal(albedo: Image) -> Image:
	var w := albedo.get_width()
	var h := albedo.get_height()
	var norm := _make_img(w, h)
	for y in range(h):
		for x in range(w):
			if albedo.get_pixel(x, y).a < 0.1:
				norm.set_pixel(x, y, Color(0.5, 0.5, 1.0, 1.0))
				continue
			var lx := _lum(albedo, clampi(x - 1, 0, w - 1), y)
			var rx := _lum(albedo, clampi(x + 1, 0, w - 1), y)
			var uy := _lum(albedo, x, clampi(y - 1, 0, h - 1))
			var dy := _lum(albedo, x, clampi(y + 1, 0, h - 1))
			var n := Vector3((lx - rx) * 2.2, (uy - dy) * 2.2, 1.0).normalized()
			norm.set_pixel(x, y, Color(n.x * 0.5 + 0.5, n.y * 0.5 + 0.5, n.z * 0.5 + 0.5, 1.0))
	return norm

func _lum(img: Image, x: int, y: int) -> float:
	var c := img.get_pixel(x, y)
	return (c.r * 0.3 + c.g * 0.59 + c.b * 0.11) * c.a

# ---------------------------------------------------------------------------
# High-Detail HD-2D Asset Builders (matching The Last Night / Dead Sector!)
# ---------------------------------------------------------------------------

func _make_vending_albedo() -> Image:
	var i := _make_img(26, 36)
	_rect(i, 2, 1, 22, 34, Color("#12141c"))
	_rect(i, 3, 2, 20, 32, Color("#244260"))
	_rect(i, 4, 2, 18, 28, Color("#3a668f"))
	_rect(i, 4, 2, 18, 2, Color("#6ea2d0"))
	_rect(i, 4, 2, 2, 26, Color("#6495c2"))
	# Top marquee header
	_rect(i, 5, 4, 16, 5, Color("#161c26"))
	# Recessed CRT screen glass + cracked reflections
	_rect(i, 5, 11, 16, 12, Color("#121620"))
	_rect(i, 6, 12, 14, 10, Color("#1e2d34"))
	_px(i, 8, 13, Color("#88c4d4"))
	_px(i, 9, 14, Color("#88c4d4"))
	_px(i, 16, 19, Color("#88c4d4"))
	# Keypad & vent louvers
	_rect(i, 6, 25, 9, 5, Color("#34404a"))
	_rect(i, 17, 25, 4, 7, Color("#141a22"))
	for vy in range(26, 32, 2):
		_rect(i, 18, vy, 2, 1, Color("#485662"))
	# Rust & rivets
	_rect(i, 4, 30, 7, 4, Color("#6e3928"))
	_rect(i, 18, 31, 4, 3, Color("#6e3928"))
	for rx in [4, 21]:
		for ry in [3, 23, 33]:
			_px(i, rx, ry, Color("#c8d6e0"))
	_grit(i, 101)
	return i

func _make_vending_glow() -> Image:
	var g := _make_img(26, 36)
	# Warm glowing "NEWS" marquee + amber CRT scanlines + cyan/red LEDs
	_rect(g, 7, 6, 12, 2, Color("#ffaa38"))
	_rect(g, 8, 6, 4, 1, Color("#ffe89c"))
	_rect(g, 8, 14, 9, 1, Color("#ff9a30"))
	_rect(g, 8, 16, 6, 1, Color("#ffdd78"))
	_rect(g, 8, 18, 10, 1, Color("#ff9a30"))
	_px(g, 7, 26, Color("#56f2ff"))
	_px(g, 9, 26, Color("#ff4c44"))
	_px(g, 11, 26, Color("#56f2ff"))
	_px(g, 13, 28, Color("#ffd858"))
	return g

func _make_streetlamp_albedo() -> Image:
	var i := _make_img(18, 42)
	_rect(i, 7, 7, 4, 32, Color("#2c323c"))
	_rect(i, 8, 7, 1, 31, Color("#646e7c"))
	_rect(i, 5, 37, 8, 4, Color("#3a424e"))
	_rect(i, 6, 37, 6, 1, Color("#76808e"))
	# Curved top iron arm & lamp hood
	_rect(i, 2, 3, 11, 3, Color("#363e48"))
	_rect(i, 3, 2, 9, 1, Color("#6c7686"))
	_rect(i, 2, 6, 7, 3, Color("#e8a83c"))
	_grit(i, 102, 0.03)
	return i

func _make_streetlamp_glow() -> Image:
	var g := _make_img(18, 42)
	_rect(g, 1, 5, 9, 5, Color("#ff9e32", 0.55))
	_rect(g, 2, 6, 7, 3, Color("#ffd868"))
	_rect(g, 3, 6, 5, 2, Color("#fff4c4"))
	return g

func _make_lantern_albedo() -> Image:
	var i := _make_img(14, 26)
	_rect(i, 5, 5, 3, 19, Color("#4a3622"))
	_rect(i, 5, 5, 1, 18, Color("#7a5c3c"))
	_rect(i, 3, 2, 8, 3, Color("#2e3036"))
	_rect(i, 4, 5, 6, 6, Color("#a87834"))
	_rect(i, 4, 11, 6, 1, Color("#2e3036"))
	_grit(i, 103, 0.03)
	return i

func _make_lantern_glow() -> Image:
	var g := _make_img(14, 26)
	_rect(g, 3, 4, 8, 8, Color("#ff9c2e", 0.45))
	_rect(g, 5, 6, 4, 4, Color("#ffe082"))
	_rect(g, 6, 7, 2, 2, Color("#fff8d4"))
	return g

func _make_furnace_albedo() -> Image:
	var i := _make_img(42, 38)
	_rect(i, 4, 2, 34, 34, Color("#28262a"))
	_rect(i, 6, 4, 30, 14, Color("#4a4446"))
	_rect(i, 6, 4, 30, 3, Color("#726868"))
	_rect(i, 3, 14, 36, 4, Color("#343034"))
	_rect(i, 5, 20, 32, 16, Color("#3a3436"))
	# Rivets along iron bands
	for rx in range(6, 36, 5):
		_px(i, rx, 15, Color("#989090"))
		_px(i, rx, 33, Color("#888080"))
	# Arch hearth opening
	_rect(i, 12, 21, 18, 12, Color("#b83c14"))
	_rect(i, 14, 23, 14, 9, Color("#ff8a24"))
	_rect(i, 17, 25, 8, 6, Color("#ffe26e"))
	# Vertical iron grate bars across hearth
	for gx in [16, 20, 24]:
		_rect(i, gx, 21, 1, 12, Color("#261c1a"))
	_grit(i, 104, 0.04)
	return i

func _make_furnace_glow() -> Image:
	var g := _make_img(42, 38)
	_rect(g, 10, 19, 22, 16, Color("#ff761e", 0.55))
	_rect(g, 13, 22, 16, 11, Color("#ffa638"))
	_rect(g, 16, 24, 10, 7, Color("#fff09c"))
	return g

func _make_burn_barrel_albedo() -> Image:
	var i := _make_img(18, 24)
	_rect(i, 3, 6, 12, 16, Color("#5c3422"))
	_rect(i, 4, 7, 5, 14, Color("#8e5034"))
	_rect(i, 3, 11, 12, 2, Color("#2e2624"))
	_rect(i, 3, 17, 12, 2, Color("#2e2624"))
	_rect(i, 4, 4, 10, 3, Color("#3a1e14"))
	# Punched glowing ember vents
	for vx in [5, 9, 13]:
		_px(i, vx, 9, Color("#ff9c32"))
		_px(i, vx, 14, Color("#ff7a1e"))
	_grit(i, 105, 0.05)
	return i

func _make_burn_barrel_glow() -> Image:
	var g := _make_img(18, 24)
	_rect(g, 4, 3, 10, 4, Color("#ff982c", 0.7))
	for vx in [5, 9, 13]:
		_px(g, vx, 9, Color("#ffd258"))
		_px(g, vx, 14, Color("#ff982c"))
	return g

func _make_bio_barrel_albedo() -> Image:
	var i := _make_img(18, 22)
	_rect(i, 3, 3, 12, 17, Color("#8c6c18"))
	_rect(i, 4, 4, 6, 15, Color("#d4ae2e"))
	_rect(i, 4, 4, 3, 15, Color("#f2d856"))
	_rect(i, 3, 8, 12, 2, Color("#282a30"))
	_rect(i, 3, 15, 12, 2, Color("#282a30"))
	# Crisp biohazard pixel icon + oozing rim
	_rect(i, 7, 11, 4, 3, Color("#222226"))
	_px(i, 8, 12, Color("#f6da54"))
	_rect(i, 5, 2, 8, 2, Color("#98ea44"))
	_grit(i, 106, 0.04)
	return i

func _make_bio_barrel_glow() -> Image:
	var g := _make_img(18, 22)
	_rect(g, 4, 1, 10, 3, Color("#8af238", 0.65))
	_rect(g, 6, 2, 6, 2, Color("#dcff96"))
	return g

func _make_gas_albedo() -> Image:
	var i := _make_img(16, 22)
	_rect(i, 6, 1, 4, 3, Color("#6c7684"))
	_rect(i, 3, 4, 10, 16, Color("#7e2020"))
	_rect(i, 4, 5, 5, 14, Color("#c83834"))
	_rect(i, 4, 5, 2, 13, Color("#ea6656"))
	# Yellow caution stripe
	_rect(i, 3, 11, 10, 3, Color("#e8bc3c"))
	_rect(i, 3, 12, 10, 1, Color("#ffe882"))
	_grit(i, 107, 0.04)
	return i

func _make_gas_glow() -> Image:
	var g := _make_img(16, 22)
	_rect(g, 4, 11, 8, 2, Color("#ffda64", 0.35))
	return g

func _make_lab_desk_albedo() -> Image:
	var i := _make_img(38, 20)
	_rect(i, 1, 2, 36, 16, Color("#2c3842"))
	_rect(i, 2, 3, 34, 12, Color("#566874"))
	_rect(i, 2, 3, 34, 2, Color("#8aa0ac"))
	# Glowing specimen tank & CRT monitor
	_rect(i, 4, 4, 10, 8, Color("#1a2e34"))
	_rect(i, 18, 4, 8, 6, Color("#18222c"))
	_rect(i, 29, 5, 5, 7, Color("#1e2e20"))
	# Papers & keyboard
	_rect(i, 18, 12, 9, 3, Color("#cfd8de"))
	_rect(i, 6, 13, 8, 2, Color("#344048"))
	_grit(i, 108, 0.04)
	return i

func _make_lab_desk_glow() -> Image:
	var g := _make_img(38, 20)
	_rect(g, 5, 5, 8, 6, Color("#54f0e8", 0.7))
	_rect(g, 7, 6, 4, 4, Color("#cafffa"))
	_rect(g, 19, 5, 6, 4, Color("#52dcff"))
	_rect(g, 30, 6, 3, 5, Color("#98f644"))
	return g

func _make_gurney_albedo() -> Image:
	var i := _make_img(36, 18)
	_rect(i, 2, 2, 32, 14, Color("#4a5862"))
	_rect(i, 3, 3, 30, 12, Color("#c8d2d8"))
	_rect(i, 3, 3, 9, 12, Color("#aebbc4"))
	_rect(i, 3, 3, 30, 2, Color("#e8eff4"))
	# Fold wrinkles & gritty blood splatter
	_rect(i, 14, 5, 9, 7, Color("#8c1a20"))
	_rect(i, 16, 6, 5, 4, Color("#c4282e"))
	_px(i, 25, 10, Color("#8c1a20"))
	_px(i, 27, 8, Color("#a82226"))
	_grit(i, 109, 0.035)
	return i

func _make_ticket_albedo() -> Image:
	var i := _make_img(32, 36)
	_rect(i, 2, 2, 28, 7, Color("#9c2e2c"))
	for sx in range(2, 30, 6):
		_rect(i, sx, 2, 3, 7, Color("#e8dac0"))
	_rect(i, 4, 9, 24, 25, Color("#765032"))
	_rect(i, 5, 9, 20, 23, Color("#a47246"))
	_rect(i, 8, 13, 16, 12, Color("#201c22"))
	# Marquee sign plate
	_rect(i, 6, 9, 20, 4, Color("#2c1e16"))
	# Counter ledge
	_rect(i, 5, 25, 22, 3, Color("#d49e5c"))
	_grit(i, 110, 0.04)
	return i

func _make_ticket_glow() -> Image:
	var g := _make_img(32, 36)
	_rect(g, 7, 10, 18, 2, Color("#ffbe44"))
	_rect(g, 9, 10, 14, 1, Color("#fff2b4"))
	for bx in range(4, 28, 6):
		_px(g, bx, 8, Color("#ffe082"))
	return g

func _make_popcorn_albedo() -> Image:
	var i := _make_img(26, 26)
	_rect(i, 4, 12, 16, 10, Color("#a82e2a"))
	_rect(i, 5, 13, 14, 3, Color("#dc564c"))
	_rect(i, 4, 4, 16, 8, Color("#46505c"))
	_rect(i, 5, 5, 14, 6, Color("#e8d49c"))
	_rect(i, 3, 2, 18, 3, Color("#d8a63c"))
	_rect(i, 2, 18, 6, 6, Color("#28262c"))
	_rect(i, 16, 18, 6, 6, Color("#28262c"))
	_rect(i, 18, 16, 6, 6, Color("#e8d084"))
	_grit(i, 111, 0.04)
	return i

func _make_popcorn_glow() -> Image:
	var g := _make_img(26, 26)
	_rect(g, 5, 5, 14, 6, Color("#ffda74", 0.55))
	return g

func _make_pillar_albedo() -> Image:
	var i := _make_img(18, 42)
	_rect(i, 3, 0, 12, 41, Color("#404652"))
	_rect(i, 4, 0, 6, 40, Color("#6a7282"))
	_rect(i, 4, 0, 2, 40, Color("#949cae"))
	# Weathered poster flyer
	_rect(i, 6, 24, 6, 7, Color("#c8b698"))
	_rect(i, 7, 25, 4, 2, Color("#883834"))
	# Hanging amber lantern cage
	_rect(i, 6, 12, 6, 7, Color("#26282e"))
	_rect(i, 7, 13, 4, 5, Color("#f2a83c"))
	_grit(i, 112, 0.045)
	return i

func _make_pillar_glow() -> Image:
	var g := _make_img(18, 42)
	_rect(g, 5, 11, 8, 9, Color("#ff9c32", 0.55))
	_rect(g, 7, 13, 4, 5, Color("#ffe89c"))
	return g

func _make_turnstile_albedo() -> Image:
	var i := _make_img(16, 22)
	_rect(i, 2, 2, 10, 18, Color("#4a5460"))
	_rect(i, 3, 3, 8, 16, Color("#8894a4"))
	_rect(i, 3, 3, 3, 15, Color("#c4ced8"))
	_rect(i, 11, 10, 5, 2, Color("#c4d0da"))
	_grit(i, 113, 0.03)
	return i

func _make_turnstile_glow() -> Image:
	var g := _make_img(16, 22)
	_rect(g, 5, 4, 4, 2, Color("#ff4c44"))
	_px(g, 6, 4, Color("#ffc4bc"))
	return g

func _make_bench_albedo() -> Image:
	var i := _make_img(38, 16)
	_rect(i, 4, 10, 3, 5, Color("#2c3038"))
	_rect(i, 31, 10, 3, 5, Color("#2c3038"))
	_rect(i, 1, 3, 36, 4, Color("#6e4c30"))
	_rect(i, 2, 3, 34, 2, Color("#a4764c"))
	_rect(i, 1, 8, 36, 3, Color("#5a3e28"))
	_rect(i, 2, 8, 34, 1, Color("#8c623e"))
	_grit(i, 114, 0.04)
	return i

func _make_radar_albedo() -> Image:
	var i := _make_img(38, 38)
	_rect(i, 14, 22, 10, 14, Color("#3e4856"))
	_rect(i, 16, 22, 4, 14, Color("#6c7888"))
	# Dish bowl
	_rect(i, 5, 6, 28, 18, Color("#8c9cb0"))
	_rect(i, 7, 4, 24, 22, Color("#b8c8d8"))
	_rect(i, 10, 7, 18, 16, Color("#76889c"))
	_rect(i, 14, 11, 10, 8, Color("#dce6f0"))
	# Mast arm & red beacon
	_rect(i, 18, 10, 12, 2, Color("#343c48"))
	_rect(i, 28, 8, 4, 4, Color("#d43832"))
	_grit(i, 115, 0.035)
	return i

func _make_radar_glow() -> Image:
	var g := _make_img(38, 38)
	_rect(g, 27, 7, 6, 6, Color("#ff4238", 0.65))
	_rect(g, 29, 9, 2, 2, Color("#ffd4c8"))
	return g

func _make_car_albedo(body: Color, hi: Color, rust: Color, seed_val: int) -> Image:
	var i := _make_img(50, 28)
	var dk := Color(body.r * 0.62, body.g * 0.62, body.b * 0.68)
	# Tires
	for wx in [8, 32]:
		_rect(i, wx, 2, 10, 3, Color("#1a1c22"))
		_rect(i, wx, 23, 10, 3, Color("#1a1c22"))
	# Rounded fender chassis
	_rect(i, 3, 4, 44, 20, dk)
	_rect(i, 2, 6, 46, 16, dk)
	_rect(i, 4, 5, 42, 18, body)
	_rect(i, 3, 7, 44, 14, body)
	_rect(i, 5, 5, 38, 3, hi)
	# Cabin glass + roof + cracked specular lines
	_rect(i, 14, 7, 19, 14, Color("#2a3642"))
	_rect(i, 26, 8, 6, 12, Color("#4e6478"))
	_rect(i, 15, 8, 4, 12, Color("#3f5264"))
	_rect(i, 19, 8, 8, 12, body)
	_rect(i, 20, 8, 6, 3, hi)
	_px(i, 27, 9, Color("#cce4f0"))
	_px(i, 28, 10, Color("#cce4f0"))
	_px(i, 29, 11, Color("#e4f4fc"))
	_px(i, 28, 15, Color("#b8d4e4"))
	# Rust patches & chrome bumpers
	_rect(i, 6, 15, 7, 6, rust)
	_rect(i, 35, 8, 7, 5, rust)
	_rect(i, 46, 7, 2, 14, Color("#adb8c4"))
	_rect(i, 2, 7, 2, 14, Color("#88929e"))
	# Headlights & taillights
	_rect(i, 44, 6, 2, 4, Color("#ffe8a8"))
	_rect(i, 44, 18, 2, 4, Color("#ffe8a8"))
	_rect(i, 4, 6, 2, 4, Color("#d43832"))
	_rect(i, 4, 18, 2, 4, Color("#d43832"))
	_grit(i, seed_val, 0.045)
	return i

func _make_car_glow() -> Image:
	var g := _make_img(50, 28)
	_rect(g, 44, 5, 5, 6, Color("#ffd474", 0.55))
	_rect(g, 44, 17, 5, 6, Color("#ffd474", 0.55))
	_rect(g, 2, 5, 5, 5, Color("#ff3c36", 0.45))
	_rect(g, 2, 18, 5, 5, Color("#ff3c36", 0.45))
	return g

func _make_pickup_albedo() -> Image:
	var i := _make_img(56, 32)
	var body := Color("#884e34")
	var hi := Color("#b8744e")
	var rust := Color("#542a1c")
	for wx in [8, 36]:
		_rect(i, wx, 24, 10, 6, Color("#1a1c22"))
		_rect(i, wx + 2, 26, 6, 2, Color("#6e7682"))
	_rect(i, 2, 12, 52, 13, body)
	_rect(i, 4, 13, 48, 4, hi)
	_rect(i, 4, 15, 19, 6, Color("#4a2e22")) # open bed
	_rect(i, 22, 4, 18, 10, body)            # cab
	_rect(i, 24, 5, 14, 3, hi)
	_rect(i, 24, 7, 14, 6, Color("#4a6274")) # windshield
	_px(i, 33, 8, Color("#cde6f2"))
	_px(i, 34, 9, Color("#cde6f2"))
	_rect(i, 8, 18, 8, 5, rust)
	_rect(i, 50, 14, 4, 9, Color("#c0bab0")) # chrome grille
	_rect(i, 52, 15, 2, 3, Color("#ffe8a8"))
	_rect(i, 2, 15, 2, 3, Color("#d43832"))
	_grit(i, 202, 0.048)
	return i

func _make_pickup_glow() -> Image:
	var g := _make_img(56, 32)
	_rect(g, 51, 14, 4, 5, Color("#ffd474", 0.55))
	_rect(g, 1, 14, 4, 5, Color("#ff3c36", 0.42))
	return g
