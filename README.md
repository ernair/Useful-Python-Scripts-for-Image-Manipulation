# Useful Scripts for Image Manipulation (USIM)

A unified, modular Python toolkit and **PyQt6 Desktop Studio** for high-efficiency single-image and bulk batch processing, format conversion, optimization, metadata privacy stripping, computer vision face anonymization, workflow pipelines, and SQLite script vault recovery.

All CLI scripts support both **single-file targeting** and **folder-wide batch processing (`all`)**, powered by `Click`, `Pillow`, `OpenCV`, `resvg-py`, `PyMuPDF`, and `PyQt6`.


---

## 🖥️ USIM Studio (PyQt6 Desktop GUI)

In addition to standalone CLI usage, the entire 22-tool suite can be launched as a modern PyQt6 desktop application (**USIM Studio**):

```bash
# Launch via Python
python main_gui.py

# Or double-click on Windows (launches cleanly without a console window)
launch_usim.bat
```

### GUI Highlights
- **Project-Based Non-Destructive Workflow (`projects/`):** Create or load named projects (`project.json`) with a Drag & Drop virtual image queue. Original source files are never altered; all outputs are written cleanly to `projects/<name>/output/` (with built-in protection preventing output files from being re-added to the source queue).
- **Single-Select & Multi-Select Queue:** Highlight a single image or `Ctrl`-select multiple images to process a subset, or deselect all to batch-process the entire project queue.
- **Visual Workflow Pipeline Builder (`🛠 Pipeline Builder`):** Visually assemble, reorder, edit, and save multi-step `config/pipelines.json` workflows without manual JSON editing.
- **Interactive Dual-Mode Image Inspector & Output Gallery:** Inspect images with smooth mouse-wheel zoom and click-drag panning (`🔍 Single Zoom`), compare original vs. processed images side-by-side (`◫ Before / After`), browse live output thumbnails, and open project output folders directly (`📂 Output Folder`).
- **Dynamic Tool Configuration & Cross-Session Memory:** Automatically generates parameter forms from each script's Click metadata and optionally remembers your preferred settings across sessions in `config/tool_presets.json`.
- **Non-Blocking Background Execution & Multi-Step Undo:** Runs jobs asynchronously in an isolated staging workspace (`QThread`) with live log streaming, instant cancellation (`⏹ Cancel Job`), and a 10-step `Ctrl + Z` Undo stack.
- **Live Theme & Font Setup (`⚙ Setup`):** Switch live between *Ultraviolet Neon (Dark)*, *Midnight Cyber (Dark)*, *Studio Daylight (Light)*, or create your own custom color profiles.
- **Single-Instance Protection:** Prevents accidental duplicate windows and brings the active USIM Studio window to the foreground.

---

## ✨ Key Features

- **Unified Single & Batch Processing:** Run any tool on a specific file (`photo.jpg`) or an entire directory (`all`).
- **Safety Guards:** Built-in confirmation prompts (`--force` to bypass) protect against accidental mass modifications when processing more than 5 files.
- **External JSON Configuration:** Customize color grading filters, multi-step pipelines, GUI themes, and tool catalogs in `config/` without modifying Python source code.
- **Offline YuNet Face Detection:** Uses OpenCV's deep learning YuNet neural network (`models/face_detection_yunet_2023mar.onnx`) for fast, offline face anonymization.
- **SQLite Script Vault:** Built-in SHA-256 integrity auditing and automated recovery for all scripts in `scripts/`.

---

## 🛠️ Prerequisites & Installation

1. **Python 3.10+** is recommended.
2. Install the required dependencies:

```bash
pip install Pillow click opencv-python numpy resvg-py pymupdf PyQt6
```

---

## 🧰 Included Tools (22 Scripts)

### 1. `batch_ico.py` (Windows Icon Generator)
Converts images into multi-resolution Windows `.ico` files (`16x16` up to `256x256`) with optional square canvas padding and custom background fill.
```bash
python batch_ico.py <target_input> [-b BG] [--no-pad] [-f]
```

### 2. `batch_cur.py` (Windows Cursor Generator)
Generates Windows `.cur` mouse cursor files (`32x32` or `48x48`) with configurable hotspot coordinates (`--hx`, `--hy`).
```bash
python batch_cur.py <target_input> [-s 32|48] [--hx X] [--hy Y] [-b BG] [-f]
```

### 3. `batch_convert.py` (Universal Raster Exporter)
Converts raster images between `PNG`, `JPG`, `WebP`, `BMP`, `TIFF`, and `GIF` with automatic alpha transparency handling.
```bash
python batch_convert.py <target_input> <target_format> [-q QUALITY] [-f]
```

### 4. `batch_webp.py` (WebP Size Optimizer)
Compresses images to modern WebP format or targets a strict maximum file size in kilobytes (`--target-kb`) via iterative quality scaling.
```bash
python batch_webp.py <target_input> [-q QUALITY] [--target-kb KB] [--lossless] [-f]
```

### 5. `batch_resize_pad.py` (Aspect-Ratio Padded Resizer)
Resizes images into exact target dimensions (`--width`, `--height`) without stretching by padding remaining borders with a chosen color or transparency.
```bash
python batch_resize_pad.py <target_input> [-w WIDTH] [-h HEIGHT] [-b BG] [-f]
```

### 6. `batch_resize_crop.py` (Center-Crop Square Resizer)
Resizes and center-crops images into exact square dimensions (`--size`) for avatars, thumbnails, and social media profiles.
```bash
python batch_resize_crop.py <target_input> [-s SIZE] [-f]
```

### 7. `batch_aspect_crop.py` (Aspect-Ratio Center Cropper)
Crops images from the center to match standard aspect ratios (`16:9`, `4:3`, `1:1`, `9:16`, `21:9`, or custom `W:H`).
```bash
python batch_aspect_crop.py <target_input> [-r RATIO] [-f]
```

### 8. `batch_trim.py` (Smart Object & Alpha Trimmer)
Automatically trims empty transparent margins or solid-colored borders around objects, with optional padding (`--pad`) and square centering (`--square`).
```bash
python batch_trim.py <target_input> [--auto] [-b BG] [-p PAD] [-t TOLERANCE] [-r] [-f]
```
### 9. `batch_watermark.py` (Text & Logo Watermarker)
Applies customizable semi-transparent text watermarks or PNG logo overlays to single or multiple images across 5 anchor positions.
```bash
python batch_watermark.py <target_input> [-t TEXT] [-l LOGO] [-p POSITION] [-o OPACITY] [-s SCALE] [-f]
```

### 10. `batch_border.py` (Decorative Frame & Border Adder)
Adds solid color frames or Polaroid-style bottom-weighted borders around images.
```bash
python batch_border.py <target_input> [-t THICKNESS] [-c COLOR] [--polaroid] [-f]
```

### 11. `batch_shadow.py` (Drop Shadow & Elevation Generator)
Generates soft, Gaussian-blurred drop shadows behind transparent objects (`PNG`/`WebP`) with configurable offset, blur radius, and background fill.
```bash
python batch_shadow.py <target_input> [--ox X] [--oy Y] [--blur RADIUS] [--opacity 0-255] [-b BG] [-f]
```

### 12. `batch_enhance.py` (Photo Auto-Enhancer)
Adjusts brightness, contrast, color saturation, and sharpness in a single pass.
```bash
python batch_enhance.py <target_input> [--brightness F] [--contrast F] [--color F] [--sharpness F] [-f]
```

### 13. `batch_color_filter.py` (Color Grading & Duotone Filter)
Applies custom color tints, sepia, noir, or cyberpunk duotone looks defined in `config/colors.json`.
```bash
python batch_color_filter.py <target_input> [-t TINT] [-i 0-100] [--list-colors] [-f]
```

### 14. `batch_grid.py` (Grid & Contact Sheet Builder)
Combines multiple images into a single uniform contact sheet or grid collage (`grid_collage.png`).
```bash
python batch_grid.py <target_input> [--cols N] [--size PX] [--gap PX] [-b BG] [-o OUTPUT] [-f]
```

### 15. `batch_strip_exif.py` (EXIF & GPS Privacy Stripper)
Inspects and strips hidden EXIF metadata, camera serial numbers, timestamps, and GPS coordinates while preserving proper image orientation.
```bash
python batch_strip_exif.py <target_input> [--inspect] [-f]
```

### 16. `batch_rename.py` (Pattern-Based Bulk Renamer)
Safely renames batches of files using sequential numbering, prefixes, suffixes, date stamps, and dry-run previews (`--dry-run`).
```bash
python batch_rename.py <target_input> [--prefix STR] [--suffix STR] [--start N] [--digits N] [--add-date] [--dry-run] [-f]
```
### 17. `batch_face_blur.py` (AI Face Blur & Pixelate)
Automatically detects human faces offline using OpenCV's YuNet neural network and anonymizes them with Gaussian blur or mosaic pixelation.
```bash
python batch_face_blur.py <target_input> [--pixelate] [--blocks N] [--strength F] [--confidence 0.0-1.0] [--pad F] [-f]
```

### 18. `batch_database_recovery.py` (SQLite Script Vault & Recovery)
Maintains a local SQLite backup vault (`database/scripts_backup.db`) with SHA-256 hash verification to detect modifications and restore corrupted or missing scripts.
```bash
python batch_database_recovery.py [--backup] [--status] [--restore TARGET]
```

### 19. `batch_rotate.py` (Image Rotator — 90° & Free Angle)
Rotates images clockwise or counter-clockwise by exact 90°/180°/270° multiples or any custom floating-point angle (e.g., `22.5°`) with 2x supersampled anti-aliasing and optional canvas expansion (`--expand`).
```bash
python batch_rotate.py <target_input> [-a ANGLE] [-d right|left] [--expand|--no-expand] [-b BG] [-f]
```

### 20. `batch_flip.py` (Horizontal & Vertical Image Flipper)
Mirrors images horizontally (left-to-right), vertically (top-to-bottom), or along both axes (`--mode both`) while preserving full resolution and alpha transparency.
```bash
python batch_flip.py <target_input> [-m horizontal|vertical|both] [-f]
```

### 21. `batch_vector_export.py` (SVG & PDF to Raster Exporter)
Renders scalable vector graphics (`.svg`) and PDF pages (`.pdf`) into crisp PNG, WebP, or JPG raster images via `resvg-py` and `PyMuPDF` with custom scaling (`--scale`), safe max-dimension clamping (`--max-dim`), and PDF page selection (`--pages`).
```bash
python batch_vector_export.py <target_input> [--format png|webp|jpg] [-s SCALE] [--max-dim MAX_DIM] [-p PAGES] [-b BG] [-f]
```

### 22. `batch_perspective.py` (Perspective & Screen Rectifier)
Automatically detects skewed rectangular surfaces (monitors, documents, signs) using OpenCV convex hull contour analysis and rectifies keystone perspective distortion into a straight, front-facing rectangle, or applies manual 4-corner (`--corners`) and synthetic 3D tilt (`--tilt-x`, `--tilt-y`) transformations.
```bash
python batch_perspective.py <target_input> [--auto-rect|--no-auto-rect] [-c CORNERS] [--inset PX] [--tilt-x F] [--tilt-y F] [-b BG] [-f]

# Examples:
python batch_perspective.py monitor.jpg --auto-rect --inset 8
python batch_perspective.py scan.png --corners "44,92 980,105 972,880 62,865"
python batch_perspective.py all --tilt-x 0.15 --bg transparent -f
```


---

## 🔗 Workflow Pipelines (`batch_pipeline.py`)

Chain multiple scripts together into reusable automated recipes stored in `config/pipelines.json`:

```bash
# List available workflows
python batch_pipeline.py --list

# Run a saved workflow on all images in the folder
python batch_pipeline.py all ico_prosessi -f
```

---

## 📂 Project Structure

```text
Useful-Scripts-for-Image-Manipulation/
├── main_gui.py                 # USIM Studio PyQt6 entry point (Single Instance)
├── launch_usim.bat             # Windows GUI launcher (no console window)
├── gui/                        # Modular PyQt6 interface, OOP engine facade, QThread workers & themes
├── scripts/                    # 22 Click CLI batch_*.py tools + batch_pipeline.py + paths.py
├── config/                     # JSON configs (tools_catalog, tool_presets, pipelines, colors, gui_settings)
├── models/                     # Bundled YuNet ONNX face detection model
├── database/                   # Local SQLite script backup vault (scripts_backup.db)
├── projects/                   # User project workspaces (project.json + output/)
├── assets/                     # Application icons & brand vector/raster assets (usim_logo.ico/.svg/.png)
└── docs/                       # Reference guides (Digital_Image_File_Formats_Guide.pdf)
```
