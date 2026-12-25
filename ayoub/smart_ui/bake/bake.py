"""bake.py - makes every picture in smart_ui/assets (NOT needed to run the project).

    python -m smart_ui.bake.bake            (from the ayoub folder)
    python -m smart_ui.bake.bake scenes     only one group: house mini scenes sprites people

Only the person who changes a drawing runs this. It needs numpy, Pillow and
Node.js with Playwright. The apps themselves need only Python + Tkinter:
they read the finished files.

What it makes, once per screen scale (folders ui-1, ui-1.25, house-0.8 ...):

    NAME.lit   a picture that can be re-lit while the program runs. It is a
               zip with PNG tiles (256 colors each) and scene.json: for each
               color, how much light it gets from every lamp. See lighting.py.
    NAME.map   a picture that can be revealed little by little (gauges, the
               vacuum's trail, the water level). See lighting.py.
    people.set the people: materials without colors. See art_people.py.
    NAME.png   a normal picture with transparency (the parts that move).
"""

import io
import json
import os
import subprocess
import sys
import tempfile
import zipfile

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "..", "assets")


# ----------------------------------------------------------------- render --

def render(jobs, scale):
    """[(svg text, width, height)] -> list of RGBA arrays (0..255 floats)."""
    with tempfile.TemporaryDirectory() as tmp:
        todo = []
        for i, (svg, w, h) in enumerate(jobs):
            path = os.path.join(tmp, f"{i}.svg")
            with open(path, "w", encoding="utf-8") as f:
                f.write(svg)
            todo.append({"svg": path, "png": path[:-3] + "png", "width": w, "height": h, "scale": scale})
        with open(os.path.join(tmp, "jobs.json"), "w") as f:
            json.dump(todo, f)
        subprocess.run(["node", os.path.join(HERE, "render.js"), os.path.join(tmp, "jobs.json")], check=True)
        out = []
        for (svg, w, h), job in zip(jobs, todo):
            im = Image.open(job["png"]).convert("RGBA")
            out.append(np.asarray(im.crop((0, 0, round(w * scale), round(h * scale))), dtype=np.float32))
        return out


# ------------------------------------------------- .lit: relightable scene --

def cluster(points, k=256, rounds=9):
    """Group the pixels of one tile into at most k "colors" (k-means).

    A point is (r, g, b under light 1, r, g, b under light 2, ...), so two
    pixels share a color only if they look the same under EVERY light.
    """
    unique, inverse, counts = np.unique(np.round(points / 3).astype(np.int16), axis=0,
                                        return_inverse=True, return_counts=True)
    inverse = inverse.reshape(-1)
    centers = np.zeros((len(unique), points.shape[1]), np.float32)
    for c in range(points.shape[1]):
        centers[:, c] = np.bincount(inverse, points[:, c]) / counts
    if len(unique) <= k:
        return centers, inverse
    data, weight = centers, counts.astype(np.float32)
    # start: spread over the brightness order, weighted by a softened count
    order = np.argsort(data.sum(1))
    steps = np.cumsum(weight[order] ** 0.5)
    start = order[np.searchsorted(steps, np.linspace(0, steps[-1] * .9999, k))]
    cent = data[start].copy()
    for turn in range(rounds):
        d = (data ** 2).sum(1)[:, None] - 2 * data @ cent.T + (cent ** 2).sum(1)[None]
        near = d.argmin(1)
        w = np.bincount(near, weight, k)
        for c in range(data.shape[1]):
            total = np.bincount(near, weight * data[:, c], k)
            cent[:, c] = np.where(w > 0, total / np.maximum(w, 1), cent[:, c])
        if turn < rounds - 2:                # move the least useful groups to the worst pixels
            error = np.maximum(d.min(1), 0)
            loss = np.bincount(near, error * weight, k)
            cheap = np.argsort(loss + (w > 0) * 1e-3)[:16]
            worst = np.argsort(-(error * np.minimum(weight, 40)))[:160:10][:len(cheap)]
            cent[cheap[:len(worst)]] = data[worst]
    d = (data ** 2).sum(1)[:, None] - 2 * data @ cent.T + (cent ** 2).sum(1)[None]
    return cent, d.argmin(1)[inverse]


def save_lit(path, base, channels, tile):
    """base: HxWx3, channels: {name: HxWx3 light that this lamp ADDS}."""
    h, w = base.shape[:2]
    names = list(channels)
    tiles = []
    with zipfile.ZipFile(path, "w", zipfile.ZIP_STORED) as z:
        for y in range(0, h, tile):
            for x in range(0, w, tile):
                part = [base[y:y + tile, x:x + tile]]
                used = []
                for n in names:
                    c = channels[n][y:y + tile, x:x + tile]
                    if c.max() >= 4:
                        used.append(n)
                        part.append(c)
                th, tw = part[0].shape[:2]
                pts = np.concatenate([p.reshape(-1, 3) for p in part], axis=1)
                cent, idx = cluster(pts)
                cent = np.clip(np.round(cent), 0, 255).astype(np.uint8)
                im = Image.fromarray(idx.reshape(th, tw).astype(np.uint8), "P")
                im.putpalette(cent[:, :3].tobytes())
                buf = io.BytesIO()
                im.save(buf, "PNG")
                name = f"{len(tiles)}.png"
                z.writestr(name, buf.getvalue())
                tiles.append({"file": name, "x": x, "y": y,
                              "base": cent[:, :3].tobytes().hex(),
                              "lights": {n: cent[:, 3 + 3 * i:6 + 3 * i].tobytes().hex() for i, n in enumerate(used)}})
        z.writestr("scene.json", json.dumps({"size": [w, h], "lights": names, "tiles": tiles}),
                   compress_type=zipfile.ZIP_DEFLATED)


# ------------------------------------------------- .map: revealed picture --

def save_map(path, when, alpha, steps=62):
    """when: 0..1 = at which value a pixel appears; alpha: 0..1 = its edge.

    One byte per pixel: 1 + step * 4 + (alpha level 0..3), 0 = nothing here.
    """
    step = np.clip((when * (steps - 1)).round(), 0, steps - 1).astype(np.int32)
    level = np.clip((alpha * 4).round(), 0, 4).astype(np.int32)
    idx = np.where(level > 0, 1 + step * 4 + level - 1, 0).astype(np.uint8)
    im = Image.fromarray(idx, "P")
    im.putpalette(bytes(768))
    im.info["transparency"] = bytes(256)
    im.save(path, "PNG", transparency=bytes(256))


def save_png(path, rgba):
    im = Image.fromarray(np.clip(rgba, 0, 255).round().astype(np.uint8), "RGBA")
    if im.getextrema()[3][0] == 255:                    # no transparency: plain RGB
        im = im.convert("RGB")
    im.save(path, "PNG", optimize=True)


# ------------------------------------------------------ light in the house --

def rays(mask, sources, reach, facing=None):
    """How much light each point of the floor gets (0..1), walls stop it.

    For every source point we walk from every floor point towards the source
    in small steps; if a step is inside a wall, that ray is dark. Averaging
    several source points gives soft shadows.
    """
    h, w = mask.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    total = np.zeros((h, w), np.float32)
    for sx, sy in sources:
        dx, dy = sx - xx, sy - yy
        dist = np.sqrt(dx * dx + dy * dy)
        near = dist < reach * 3.2
        free = np.ones(int(near.sum()), bool)
        px, py, vx, vy = xx[near], yy[near], dx[near], dy[near]
        for t in np.linspace(0.02, .98, 90):
            free &= ~mask[(py + vy * t).astype(int).clip(0, h - 1), (px + vx * t).astype(int).clip(0, w - 1)]
        power = 1 / (1 + (dist[near] / reach) ** 2) ** 1.35
        if facing is not None:                          # a window or a TV shines one way
            fx, fy = facing
            power = power * np.clip(-(vx * fx + vy * fy) / np.maximum(dist[near], 1), 0, 1) ** .8
        total[near] += free * power
    return total / len(sources)


def resize(a, w, h):
    return np.asarray(Image.fromarray(a.astype(np.float32), "F").resize((w, h), Image.BICUBIC))


def tone(x):
    """Bright light saturates softly instead of clipping."""
    return 255 * (1 - np.exp(-x / 255 * 1.25)) / (1 - np.exp(-1.25 * 1.12))


def house_light():
    from smart_ui import house_map as H
    from smart_ui.bake import art_house
    w, h = H.SHEET
    mask = render([(art_house.wall_mask(), w, h)], 1)[0][:, :, 0] > 128
    ring = [(np.cos(a), np.sin(a)) for a in np.linspace(0, 2 * np.pi, 14, endpoint=False)]
    light = {}
    for room, (x, y) in H.LAMPS.items():
        reach = {"LIVING": 125, "BEDROOM": 112, "KITCHEN": 96, "HALL": 100}[room]
        light[room] = rays(mask, [(x + 9 * cx, y + 9 * cy) for cx, cy in ring], reach)
    y1, y2 = H.GLASS
    window = [(630, y) for y in np.linspace(y1 + 4, y2 - 4, 26)]
    light["DAY"] = rays(mask, window, 210, facing=(-1, 0))
    # lamplight that leaves through the glass wall into the garden
    outside = mask.copy()
    outside[y1:y2, 634:640] = False
    spill = rays(outside, [(H.LAMPS["LIVING"][0] + 9 * cx, H.LAMPS["LIVING"][1] + 9 * cy) for cx, cy in ring], 170)
    spill[:, :641] = 0
    light["SPILL"] = spill
    tv = [(x, 290) for x in np.linspace(400, 500, 12)]
    light["TV"] = rays(mask, tv, 90, facing=(0, -1))
    return light


def bake_house(scales, light):
    from smart_ui import house_map as H
    from smart_ui.bake import art_house
    w, h = H.SHEET
    strength = {"DAY": 1.25, "SPILL": .8, "TV": 1.1}
    for scale in scales:
        albedo, lines = render([(art_house.house_albedo(), w, h), (art_house.house_lines(), w, h)], scale)
        ph, pw = albedo.shape[:2]
        alb = albedo[:, :, :3]
        up = {n: np.clip(resize(m, pw, ph), 0, None)[:, :, None] for n, m in light.items()}
        night = np.array([.17, .225, .34], np.float32)
        yy, xx = np.mgrid[0:ph, 0:pw] / scale
        outdoors = (((xx > 640) & (xx < 892) & (yy > 8) & (yy < 552)) | ((yy > 496) & (yy < 552) & (xx > 24) & (xx < 640)))[:, :, None]
        ambient = alb * night * (1 + .35 * outdoors)
        for x, y in ((112, 505), (168, 505), (704, 268), (704, 48), (768, 300), (668, 470), (756, 470)):   # tiny garden lights
            d2 = (xx - x) ** 2 + (yy - y) ** 2
            ambient += alb * (np.exp(-d2 / 420) * .55)[:, :, None] * np.array([1, .78, .5])
            ambient += (np.exp(-d2 / 3.0) * 210)[:, :, None] * np.array([1, .85, .6])
        la = lines[:, :, 3:4] / 255
        lc = lines[:, :, :3]

        def finish(img):                                # drawing lines go on top of everything
            return tone(img) * (1 - la) + lc * la

        base = finish(ambient)
        channels = {}
        for n, m in up.items():
            lit = finish(ambient + alb * m * strength.get(n, 1.2))
            channels[n] = np.clip(lit - base, 0, 255)
        save_lit(out_path(f"house-{scale:g}", "house.lit"), base, channels, round(90 * scale))
        print("house", scale, flush=True)


# ------------------------------------------------------------ device pictures

def bake_scenes(scale):
    from smart_ui.bake import art_devices as D
    folder = f"ui-{scale:g}"
    for name, (w, h, draw, lamps) in D.SCENES.items():
        sheets = render([(D.svg(draw(on), w, h), w, h) for on in [set()] + [{n} for n in lamps]], scale)
        base = sheets[0][:, :, :3]
        channels = {n: np.clip(s[:, :, :3] - base, 0, 255) for n, s in zip(lamps, sheets[1:])}
        save_lit(out_path(folder, f"{name}.lit"), base, channels, round(70 * scale))
    # the four rooms of the LIGHT window: material x light, like the house
    w, h = D.ROOM_W, D.ROOM_H
    dark, lit = render([(D.svg(D.bulb_lines(k), w, h), w, h) for k in (False, True)], scale)
    for room in ("LIVING", "KITCHEN", "BEDROOM", "HALL"):
        alb = render([(D.svg(D.room(room), w, h), w, h)], scale)[0][:, :, :3]
        yy, xx = np.mgrid[0:alb.shape[0], 0:alb.shape[1]] / scale
        d2 = (xx - D.BULB[0]) ** 2 + ((yy - D.BULB[1]) * 1.15) ** 2
        lamp = (1.25 / (1 + d2 / 95 ** 2) ** 1.5 + .9 * np.exp(-d2 / 420))[:, :, None]
        ambient = alb * np.array([.17, .225, .34])
        a = dark[:, :, 3:4] / 255
        base = tone(ambient) * (1 - a) + dark[:, :, :3] * a
        on = tone(ambient + alb * lamp + 120 * np.exp(-d2 / 300)[:, :, None]) * (1 - a) + lit[:, :, :3] * a
        save_lit(out_path(folder, f"room_{room.lower()}.lit"), base, {"lamp": np.clip(on - base, 0, 255)}, round(66 * scale))


def bake_sprites(sprites, scale, folder):
    from smart_ui.bake import art_devices as D
    pictures = render([(D.svg(body, w, h), w, h) for w, h, body in sprites.values()], scale)
    for name, rgba in zip(sprites, pictures):
        save_png(out_path(folder, f"{name}.png"), rgba)


def bake_maps(maps, scale, folder):
    for name, (w, h, f) in maps.items():
        ph, pw = round(h * scale), round(w * scale)
        yy, xx = (np.mgrid[0:ph, 0:pw] + .5) / scale
        when, inside = f(xx, yy)                         # inside = distance from the edge, in units
        save_map(out_path(folder, f"{name}.map"), when, np.clip(inside * scale + .5, 0, 1))


# -------------------------------------------------------------------- main --

def out_path(folder, name):
    os.makedirs(os.path.join(ASSETS, folder), exist_ok=True)
    return os.path.join(ASSETS, folder, name)


HOUSE_SCALES = (0.8, 0.9, 1, 1.15, 1.3, 1.5, 1.75)
UI_SCALES = (1, 1.25, 1.5)


def work(job):
    from smart_ui.bake import art_devices as D
    kind, scale, light = job
    if kind == "house":
        bake_house([scale], light)
    elif kind == "mini":
        bake_sprites(D.MINI, scale, f"house-{scale:g}")
        bake_maps(D.MINI_MAPS, scale, f"house-{scale:g}")
    elif kind == "scenes":
        bake_scenes(scale)
    elif kind in ("people", "crowd"):
        from smart_ui.bake.art_people import bake_people
        if kind == "crowd":                                # the floor plan of the central app
            bake_people(out_path(f"house-{scale:g}", "people.set"), ("top", "bed"), scale)
        else:                                              # the windows: vacuum (from above), light and doorbell
            for file, kinds, zoom in (("people", ("top", "bed"), 440 / 370), ("people_small", ("front",), .92), ("people_big", ("front",), 1.75)):
                bake_people(out_path(f"ui-{scale:g}", file + ".set"), kinds, scale * zoom)
    else:
        bake_sprites(D.UI_SPRITES, scale, f"ui-{scale:g}")
        bake_maps(D.UI_MAPS, scale, f"ui-{scale:g}")
    print("done:", kind, scale, flush=True)


def main():
    from concurrent.futures import ProcessPoolExecutor
    kinds = sys.argv[1:] or ["house", "mini", "scenes", "sprites", "people"]
    light = house_light() if "house" in kinds else None
    jobs = [(k, s, light) for k in kinds for s in (HOUSE_SCALES if k in ("house", "mini") else UI_SCALES)]
    if "people" in kinds:
        jobs += [("crowd", s, None) for s in HOUSE_SCALES]
    with ProcessPoolExecutor() as pool:
        list(pool.map(work, jobs))


if __name__ == "__main__":
    main()
