#!/usr/bin/env python3
"""
make_dynamic_wallpaper.py
Build a macOS dynamic wallpaper (.heic) from a folder of images whose
filenames carry the parameters.

Install:   pip3 install pillow-heif

Usage:     python3 make_dynamic_wallpaper.py ./input_images -o MyWallpaper.heic
           add  -s 2560 1440  to change the output size (default 1920 1080)

FILENAME TOKENS  (separate tokens with _ (or -), any order, examples put them first; a '-' right after az/el is a minus sign, any extension)
    t0630     time of day, 24h HHMM      -> time-based mode  (apple_desktop:h24)
    az120     sun azimuth in degrees     -> sun-based mode   (apple_desktop:solar)
    el15      sun elevation in degrees   (use together with az; can be negative)
    light     use as the Light-mode still image
    dark      use as the Dark-mode still image

EXAMPLES
    Time-based:   t0600_dawn.jpg  t1200_light_day.jpg  t1830_dusk.jpg  t0000_dark_night.jpg
    Sun-based:    az90_el0_sunrise.png  az180_el70_light_noon.png  az0_el-40_dark_night.png
    Light/dark:   light_a.png  dark_b.png        (no time or sun tokens = simple appearance pair)

MODE is picked automatically from the tokens. Do not mix t and az/el in one folder.
If no image is tagged light/dark in a time or sun mode, the script picks the image
closest to noon (or highest sun) for light and closest to midnight (or lowest sun) for dark.
"""
import argparse
import base64
import plistlib
import re
import sys
from pathlib import Path

try:
    from PIL import Image, ImageOps
    import pillow_heif
except ImportError:
    sys.exit("Missing dependency. Run:  pip3 install pillow-heif")

pillow_heif.register_heif_opener()

EXTS = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp", ".bmp", ".heic"}
RE_TIME = re.compile(r"^t(\d{2})(\d{2})$", re.I)
RE_AZ = re.compile(r"^az(-?\d+(?:\.\d+)?)$", re.I)
RE_EL = re.compile(r"^el(-?\d+(?:\.\d+)?)$", re.I)


def parse_name(path: Path) -> dict:
    info = {"path": path, "time": None, "az": None, "el": None, "light": False, "dark": False}
    for tok in re.split(r"[_\s]+|(?<!el)(?<!az)-", path.stem.lower()):
        if m := RE_TIME.match(tok):
            h, mi = int(m.group(1)), int(m.group(2))
            if not (0 <= h < 24 and 0 <= mi < 60):
                sys.exit(f"{path.name}: invalid time '{tok}' (use t0000 to t2359)")
            info["time"] = (h * 60 + mi) / 1440.0
        elif m := RE_AZ.match(tok):
            info["az"] = float(m.group(1))
        elif m := RE_EL.match(tok):
            info["el"] = float(m.group(1))
        elif tok.lower() == "light":
            info["light"] = True
        elif tok.lower() == "dark":
            info["dark"] = True
    return info


def load_images(folder: Path):
    files = sorted(p for p in folder.iterdir() if p.suffix.lower() in EXTS and not p.name.startswith("."))
    if not files:
        sys.exit(f"No images found in {folder}")
    return [parse_name(p) for p in files]


def detect_mode(items):
    has_time = [i["time"] is not None for i in items]
    has_sun = [i["az"] is not None or i["el"] is not None for i in items]
    if any(has_time) and any(has_sun):
        sys.exit("Mixed time (t0630) and sun (az/el) tokens. Pick one mode.")
    if any(has_time):
        if not all(has_time):
            bad = [i["path"].name for i in items if i["time"] is None]
            sys.exit(f"Time mode: these files have no tHHMM token: {bad}")
        return "h24"
    if any(has_sun):
        bad = [i["path"].name for i in items if i["az"] is None or i["el"] is None]
        if bad:
            sys.exit(f"Sun mode: these files need both azNNN and elNN tokens: {bad}")
        return "solar"
    return "apr"


def pick_appearance(items, mode):
    light = [n for n, i in enumerate(items) if i["light"]]
    dark = [n for n, i in enumerate(items) if i["dark"]]
    if len(light) > 1 or len(dark) > 1:
        sys.exit("Only one image can be tagged 'light' and one 'dark'.")

    if mode == "apr":
        if not (light and dark):
            sys.exit("Light/dark mode needs exactly one *_light and one *_dark image.")
        return light[0], dark[0]

    if mode == "h24":
        light_score = lambda i: abs(i["time"] - 0.5)       # closest to noon
        dark_score = lambda i: min(i["time"], 1 - i["time"])  # closest to midnight
    else:
        light_score = lambda i: -i["el"]   # highest sun
        dark_score = lambda i: i["el"]     # lowest sun

    if not light:
        light = [min(range(len(items)), key=lambda n: light_score(items[n]))]
        print(f"Note: no 'light' tag, using {items[light[0]]['path'].name} as light still")
    if not dark:
        dark = [min(range(len(items)), key=lambda n: dark_score(items[n]))]
        print(f"Note: no 'dark' tag, using {items[dark[0]]['path'].name} as dark still")
    return light[0], dark[0]


def build_plist(items, mode, light_idx, dark_idx) -> bytes:
    plist = {"ap": {"d": dark_idx, "l": light_idx}}
    if mode == "h24":
        plist["ti"] = [{"i": n, "t": i["time"]} for n, i in enumerate(items)]
    elif mode == "solar":
        plist["si"] = [{"i": n, "a": i["az"], "z": i["el"]} for n, i in enumerate(items)]
    return plistlib.dumps(plist, fmt=plistlib.FMT_BINARY)


def build_xmp(mode: str, plist_bytes: bytes) -> bytes:
    b64 = base64.b64encode(plist_bytes).decode()
    xmp = (
        '<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>\n'
        '<x:xmpmeta xmlns:x="adobe:ns:meta/" x:xmptk="XMP Core 6.0.0">\n'
        ' <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">\n'
        '  <rdf:Description rdf:about="" xmlns:apple_desktop="http://ns.apple.com/namespace/1.0/">\n'
        f'   <apple_desktop:{mode}>{b64}</apple_desktop:{mode}>\n'
        '  </rdf:Description>\n'
        ' </rdf:RDF>\n'
        '</x:xmpmeta>\n'
        '<?xpacket end="w"?>'
    )
    return xmp.encode("utf-8")


def open_rgb(path: Path, size):
    img = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    if size is not None and img.size != size:
        print(f"Note: resizing {path.name} {img.size} -> {size} (cover crop)")
        img = ImageOps.fit(img, size, method=Image.LANCZOS)
    return img


def main():
    ap = argparse.ArgumentParser(description="Build a macOS dynamic wallpaper .heic from a folder of images.")
    ap.add_argument("folder", type=Path, help="folder of images with parameterized filenames")
    ap.add_argument("-o", "--output", type=Path, default=Path("dynamic_wallpaper.heic"))
    ap.add_argument("-q", "--quality", type=int, default=90, help="HEIC quality 1-100 (default 90)")
    ap.add_argument("-s", "--size", type=int, nargs=2, default=(1920, 1080),
                    metavar=("W", "H"), help="output size (default 1920 1080)")
    args = ap.parse_args()

    if not args.folder.is_dir():
        sys.exit(f"Not a folder: {args.folder}")

    items = load_images(args.folder)
    mode = detect_mode(items)
    if mode != "apr" and len(items) < 2:
        sys.exit("Need at least 2 images.")

    # Sort first, THEN pick light/dark, so indexes match final image order.
    if mode == "h24":
        items.sort(key=lambda i: i["time"])
    elif mode == "solar":
        items.sort(key=lambda i: (i["az"], i["el"]))
    light_idx, dark_idx = pick_appearance(items, mode)

    if mode == "apr":
        # Only the light/dark pair is stored; extra images are ignored.
        items = [items[light_idx], items[dark_idx]]
        light_idx, dark_idx = 0, 1

    # Primary image must be the light still; reorder so it is first,
    # keeping the plist indexes pointing at the final positions.
    order = [light_idx] + [n for n in range(len(items)) if n != light_idx]
    remap = {old: new for new, old in enumerate(order)}
    items = [items[n] for n in order]
    light_idx, dark_idx = remap[light_idx], remap[dark_idx]

    print(f"Mode: {mode}  ({len(items)} images)")
    for n, i in enumerate(items):
        tag = " [light]" if n == light_idx else (" [dark]" if n == dark_idx else "")
        print(f"  {n}: {i['path'].name}{tag}")

    imgs = [open_rgb(i["path"], tuple(args.size)) for i in items]

    plist = build_plist(items, mode, light_idx, dark_idx)
    xmp = build_xmp(mode, plist)

    imgs[0].save(
        args.output, format="HEIF", save_all=True, append_images=imgs[1:],
        quality=args.quality, xmp=xmp,
    )
    print(f"Wrote {args.output}  ({args.output.stat().st_size / 1e6:.1f} MB)")
    print("Install: double-click it, or System Settings > Wallpaper > Add Photo.")


if __name__ == "__main__":
    main()