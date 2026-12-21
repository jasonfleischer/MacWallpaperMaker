# make_dynamic_wallpaper

Build a macOS dynamic wallpaper (`.heic`) from a folder of images. The filenames carry the settings, so there is no config file.

## Install

```
pip3 install pillow-heif
```

Requires Python 3.8+.

## Usage

```
python3 make_dynamic_wallpaper.py ./my_images -o MyWallpaper.heic
```

| Option | Description |
|---|---|
| `folder` | Folder of images with parameterized filenames |
| `-o`, `--output` | Output file (default `dynamic_wallpaper.heic`) |
| `-q`, `--quality` | HEIC quality 1-100 (default 90) |

To use the result, double-click the `.heic` and choose "Set as Wallpaper", or go to System Settings > Wallpaper > Add Photo.

## Filename tokens

Separate tokens with `_` (any order). Supported extensions: jpg, jpeg, png, tif, tiff, webp, bmp, heic.

| Token | Meaning |
|---|---|
| `t0630` | Time of day, 24-hour HHMM |
| `az120` | Sun azimuth in degrees |
| `el15` | Sun elevation in degrees (can be negative, e.g. `el-5`) |
| `light` | Still image used in Light mode |
| `dark` | Still image used in Dark mode |

Any other words in the filename (`dawn`, `noon`, ...) are ignored, so use them as labels.

## Modes

The script picks the mode from the tokens it finds.

### Time of day

Every image needs a `tHHMM` token.

```
dawn_t0600.jpg
day_t1200.png
dusk_t1830.png
night_t0000_dark.png
```

### Sun position

Every image needs both `az` and `el`. This mode follows the real sun position, so it needs Location Services turned on.

```
sunrise_az90_el0.png
noon_az180_el70_light.png
sunset_az270_el-5.png
night_az0_el-40_dark.png
```

### Light/dark pair

Exactly one `light` and one `dark` image, no time or sun tokens.

```
a_light.png
b_dark.png
```

Don't mix time tokens and sun tokens in one folder. The script exits with an error if you do.

## Behavior notes

- In time and sun modes, if no image is tagged `light` or `dark`, the script picks the one closest to noon or highest sun for light, and closest to midnight or lowest sun for dark. It prints which it chose.
- Only one image can be tagged `light` and one `dark`.
- Images that differ in size from the first image are resized and cropped to fit. Use same-size images to avoid this.
- The Light still is stored as the primary image, so the file still works as an ordinary wallpaper in apps that ignore the dynamic data.
- In light/dark mode, any extra images in the folder are ignored.

## How it works

macOS reads dynamic wallpaper settings from an XMP block in the HEIC file. The script writes the images as a multi-image HEIC and embeds an `apple_desktop` XMP entry (`h24` for time, `solar` for sun, `apr` for light/dark) containing a base64-encoded binary plist that maps each image to its time or sun position.

## Status

Tested here by generating files in all three modes and decoding the embedded metadata. Not yet confirmed on a real Mac. If macOS rejects a file, the Homebrew tool [`wallpapper`](https://github.com/mczachurski/wallpapper) writes the same format and is a good fallback.
