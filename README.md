# BatchCrop Pro

**Professional batch image cropping for Linux** — dark-mode GUI + full CLI.

![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue)
![PyQt6](https://img.shields.io/badge/UI-PyQt6-green)
![License: MIT](https://img.shields.io/badge/license-MIT-yellow)

---

## Features

| Category | Details |
|---|---|
| **Formats** | JPG, JPEG, PNG, WEBP, BMP, TIFF |
| **Crop modes** | Freeform, Aspect ratio (1:1, 4:3, 16:9, 9:16…), Fixed size, Percentage trim, Centre crop, Smart/face-aware |
| **Batch** | Parallel processing (multi-core), progress dialog, per-file status |
| **Output** | Custom folder, format conversion, quality slider, auto-rename, EXIF preservation |
| **UI** | Dark theme, thumbnail grid, interactive crop editor with handles & rule-of-thirds grid, before/after info |
| **Profiles** | Save/load crop + output settings as JSON presets |
| **CLI** | Full automation via `cli.py` — pipeable, scriptable |
| **Extra** | Undo stack, keyboard shortcuts, detailed logging, skip corrupted files |

---

## Quick Start

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

For smart/face-aware crop (optional):
```bash
pip install opencv-python numpy
```

### 2. Run the GUI

```bash
python main.py
```

### 3. Run the CLI

```bash
# Crop a folder to 16:9, 90% quality
python cli.py crop -i ./photos -o ./out --ratio 16:9 --quality 90

# Fixed 800×600 crop, convert to WebP
python cli.py crop -i ./photos -o ./out --width 800 --height 600 --format webp

# Centre crop 512×512 from multiple files
python cli.py crop -i img1.jpg img2.png -o ./out --center --width 512 --height 512

# Trim 5% from each edge
python cli.py crop -i ./photos -o ./out --percent 5 5 5 5

# Smart (face-aware) crop
python cli.py crop -i ./portraits -o ./out --smart --width 400 --height 500

# Load a saved profile
python cli.py crop -i ./photos -o ./out --profile my_profile.json

# List saved profiles
python cli.py list-profiles

# Verbose / dry-run
python cli.py --verbose crop -i ./photos -o ./out --ratio 1:1 --dry-run
```

---

## GUI Walkthrough

```
┌─────────────────────────────────────────────────────────────┐
│  BatchCrop Pro                               [_] [□] [×]   │
├──────────────────────────────────────────────────────────────┤
│  File  Edit  Process  View  Profiles  Help                   │
├───────────────────┬──────────────────────┬──────────────────┤
│  Images           │   Crop Editor        │   Settings       │
│  ───────────────  │   ────────────────   │   ───────────    │
│  [img1.jpg] ✓    │                      │  ○ Freeform      │
│  [img2.png]      │   Interactive        │  ● Aspect Ratio  │
│  [img3.webp] ✓   │   crop rectangle     │  ○ Fixed Size    │
│  [img4.jpg] err  │   with handles       │  ○ Percentage    │
│                  │   rule-of-thirds     │  ○ Center Crop   │
│  [Add Files]     │   grid, dimensions   │  ○ Smart/Auto    │
│  [Add Folder]    │                      │                  │
│  [Clear][Remove] │   [Apply to All]     │  Ratio: 16:9     │
├──────────────────┴──────────────────────┴──────────────────┤
│  Output: [/path/out]  Format: [jpg]  Quality: [══════] 90% │
│  ☑ Preserve EXIF  ☐ Auto-rename                            │
│  [  Process All  ]  [ Process Selected ]                   │
└─────────────────────────────────────────────────────────────┘
```

**Key shortcuts:**

| Shortcut | Action |
|---|---|
| `Ctrl+O` | Add files |
| `Ctrl+Shift+O` | Add folder |
| `Ctrl+A` | Select all |
| `Delete` | Remove selected |
| `Ctrl+Enter` | Process all |
| `Ctrl+Shift+Enter` | Process selected |
| `Ctrl+Z` | Undo crop change |
| `Ctrl+Shift+D` | Clear all |

---

## Building Packages

### Standalone launcher + optional .deb / AppImage

```bash
bash build.sh
```

The script:
1. Creates a `dist/venv` with all dependencies
2. Writes `dist/batchcrop-pro` launcher
3. Builds `dist/batchcrop-pro_1.0.0_amd64.deb` (if `dpkg-deb` available)
4. Builds `dist/batchcrop-pro-1.0.0-x86_64.AppImage` (if `appimagetool` available)

### Install .deb

```bash
sudo dpkg -i dist/batchcrop-pro_1.0.0_amd64.deb
batchcrop-pro        # launch GUI
batchcrop-pro-cli    # launch CLI
```

### AppImage

```bash
chmod +x dist/batchcrop-pro-1.0.0-x86_64.AppImage
./dist/batchcrop-pro-1.0.0-x86_64.AppImage
```

---

## Project Structure

```
batchcrop_pro/
├── batchcrop_pro/
│   ├── app.py              # QApplication setup
│   ├── ui/
│   │   ├── styles.py       # Dark QSS theme
│   │   ├── main_window.py  # Main window, menus, toolbar
│   │   ├── thumbnail_widget.py  # Async image grid with drag-and-drop
│   │   ├── crop_editor.py  # Interactive crop rect widget
│   │   ├── settings_panel.py    # Crop + output settings panels
│   │   └── progress_dialog.py   # Batch progress dialog
│   ├── core/
│   │   ├── crop_engine.py       # Pure crop algorithms
│   │   ├── image_processor.py   # Pillow image I/O + EXIF
│   │   └── batch_processor.py   # QThread + ProcessPoolExecutor
│   ├── models/
│   │   ├── image_item.py        # ImageItem dataclass + status
│   │   └── crop_profile.py      # CropSettings, OutputSettings, profiles
│   └── utils/
│       ├── logger.py            # Rotating log file
│       └── config.py            # JSON config in ~/.config/batchcrop_pro/
├── main.py                 # GUI entry point
├── cli.py                  # CLI (click)
├── requirements.txt
├── setup.py
├── build.sh
└── packaging/
    └── batchcrop-pro.desktop
```

---

## Optional: Smart / AI Crop

Install OpenCV:
```bash
pip install opencv-python numpy
```

Then use **Smart/Auto** crop mode in the GUI or `--smart` in the CLI.
This uses Haar cascade face detection to centre the crop on detected faces,
falling back to centre crop when no faces are detected.

---

## Configuration

Settings are stored at `~/.config/batchcrop_pro/config.json`.
Profiles are stored at `~/.config/batchcrop_pro/profiles/`.
Log file: `~/.local/share/batchcrop_pro/app.log`.

---

## License

MIT
