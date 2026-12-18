"""
Batch & Single Perspective Corrector & 3D Tilt Transformer (via Click & OpenCV)
===============================================================================
Automatically detects rectangular surfaces (monitors, documents, signs) and 
rectifies perspective keystone distortion into a flat, front-facing rectangle, 
or applies manual 4-corner homography / 3D tilt transformations.

Supports all major raster formats: PNG, JPG, JPEG, WebP, BMP, TIFF, and GIF.

Prerequisites:
    pip install opencv-python numpy Pillow click

Usage:
    python batch_perspective.py <target_input> [options]

Examples:
    python batch_perspective.py monitor.jpg --auto-rect --inset 6
    python batch_perspective.py scan.png --corners "44,92 980,105 972,880 62,865"
    python batch_perspective.py all --tilt-x 0.15 --bg transparent -f
"""

import os
import click
import cv2
import numpy as np
from PIL import Image, ImageColor

def resolve_bg_rgba(bg_spec):
    """Converts 'transparent' or any CSS/hex color into an RGBA tuple."""
    clean = bg_spec.strip().lower()
    if clean == "transparent":
        return (0, 0, 0, 0)
    try:
        rgb = ImageColor.getrgb(bg_spec.strip())
        return (rgb[0], rgb[1], rgb[2], 255)
    except ValueError:
        raise click.BadParameter(f"Invalid background color '{bg_spec}'. Use 'transparent', color name, or hex.")

def order_quad_points(pts):
    """Orders 4 (x, y) points deterministically: top-left, top-right, bottom-right, bottom-left."""
    rect = np.zeros((4, 2), dtype="float32")
    s = pts.sum(axis=1)
    rect[0] = pts[np.argmin(s)]   # Top-left has smallest x + y
    rect[2] = pts[np.argmax(s)]   # Bottom-right has largest x + y

    diff = np.diff(pts, axis=1)
    rect[1] = pts[np.argmin(diff)]  # Top-right has smallest y - x
    rect[3] = pts[np.argmax(diff)]  # Bottom-left has largest y - x
    return rect

def parse_manual_corners(corners_str):
    """Parses 'x1,y1 x2,y2 x3,y3 x4,y4' into an ordered (4, 2) float32 numpy array."""
    tokens = corners_str.strip().split()
    if len(tokens) != 4:
        raise click.BadParameter("Provide exactly 4 coordinate pairs separated by spaces, e.g. '45,90 980,105 970,875 60,860'.")
    pts = []
    for tok in tokens:
        parts = tok.split(",")
        if len(parts) != 2:
            raise click.BadParameter(f"Invalid coordinate pair '{tok}'. Expected 'x,y'.")
        try:
            pts.append([float(parts[0].strip()), float(parts[1].strip())])
        except ValueError:
            raise click.BadParameter(f"Non-numeric coordinate in '{tok}'.")
    return order_quad_points(np.array(pts, dtype="float32"))

def detect_largest_quadrilateral(bgra_img):
    """Detects the largest 4-corner polygon using convex hull to ignore monitor stands or notches."""
    h, w = bgra_img.shape[:2]
    img_area = float(w * h)
    gray = cv2.cvtColor(bgra_img, cv2.COLOR_BGRA2GRAY)
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)

    edge_maps = [
        cv2.Canny(blurred, 25, 100),
        cv2.Canny(blurred, 50, 160),
        cv2.adaptiveThreshold(blurred, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 25, 6),
    ]

    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7))
    best_quad = None
    best_area = 0.0

    for edges in edge_maps:
        closed = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel, iterations=2)
        contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        contours = sorted(contours, key=cv2.contourArea, reverse=True)[:10]

        for cnt in contours:
            hull = cv2.convexHull(cnt)
            area = cv2.contourArea(hull)
            if area < img_area * 0.15 or area > img_area * 0.96:
                continue
            peri = cv2.arcLength(hull, True)
            for eps in (0.015, 0.025, 0.035, 0.05):
                approx = cv2.approxPolyDP(hull, eps * peri, True)
                if len(approx) == 4:
                    if area > best_area:
                        best_area = area
                        best_quad = approx.reshape(4, 2).astype("float32")
                    break

    return order_quad_points(best_quad) if best_quad is not None else None


def rectify_from_quad(bgra_img, ordered_pts, inset_px=0):
    """Warps a 4-point quadrilateral into a straight, front-facing rectangle."""
    tl, tr, br, bl = ordered_pts

    width_top = np.linalg.norm(tr - tl)
    width_bot = np.linalg.norm(br - bl)
    max_w = max(1, int(round(max(width_top, width_bot))))

    height_left = np.linalg.norm(bl - tl)
    height_right = np.linalg.norm(br - tr)
    max_h = max(1, int(round(max(height_left, height_right))))

    dst_pts = np.array(
        [[0, 0], [max_w - 1, 0], [max_w - 1, max_h - 1], [0, max_h - 1]],
        dtype="float32",
    )

    matrix = cv2.getPerspectiveTransform(ordered_pts, dst_pts)
    warped = cv2.warpPerspective(
        bgra_img,
        matrix,
        (max_w, max_h),
        flags=cv2.INTER_LANCZOS4,
        borderMode=cv2.BORDER_REPLICATE,
    )

    if inset_px > 0 and max_w > inset_px * 2 + 10 and max_h > inset_px * 2 + 10:
        warped = warped[inset_px : max_h - inset_px, inset_px : max_w - inset_px]

    return warped

def apply_3d_tilt(bgra_img, tilt_x, tilt_y, fill_rgba):
    """Applies synthetic horizontal/vertical perspective tilt to an image."""
    h, w = bgra_img.shape[:2]
    dx = w * max(-0.4, min(0.4, tilt_x))
    dy = h * max(-0.4, min(0.4, tilt_y))

    src = np.array([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]], dtype="float32")
    dst = np.array(
        [
            [max(0.0, dx), max(0.0, dy)],
            [w - 1 - max(0.0, -dx), max(0.0, -dy)],
            [w - 1 - max(0.0, -dx), h - 1 - max(0.0, -dy)],
            [max(0.0, dx), h - 1 - max(0.0, dy)],
        ],
        dtype="float32",
    )

    matrix = cv2.getPerspectiveTransform(src, dst)
    border_bgra = (fill_rgba[2], fill_rgba[1], fill_rgba[0], fill_rgba[3])
    return cv2.warpPerspective(
        bgra_img,
        matrix,
        (w, h),
        flags=cv2.INTER_LANCZOS4,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=border_bgra,
    )

# --- CLICK CLI CONFIGURATION ---

@click.command()
@click.argument("target_input")
@click.option("--auto-rect/--no-auto-rect", default=True, show_default=True, help="Automatically detect the largest 4-corner surface (monitor, page, frame) and rectify it.")
@click.option("-c", "--corners", default="", help="Manual 4 corners as 'x1,y1 x2,y2 x3,y3 x4,y4' (overrides --auto-rect).")
@click.option("--inset", type=click.IntRange(0, 200), default=0, show_default=True, help="Trim N pixels inward after rectifying (useful for removing monitor bezels).")
@click.option("--tilt-x", type=click.FloatRange(-0.4, 0.4), default=0.0, show_default=True, help="Synthetic horizontal 3D perspective tilt (-0.4 to 0.4) when not rectifying.")
@click.option("--tilt-y", type=click.FloatRange(-0.4, 0.4), default=0.0, show_default=True, help="Synthetic vertical 3D perspective tilt (-0.4 to 0.4) when not rectifying.")
@click.option("-b", "--bg", default="transparent", show_default=True, help="Background fill color for 3D tilt mode ('transparent', 'black', 'white', or hex).")
@click.option("-f", "--force", is_flag=True, help="Bypass confirmation prompt for large batches (>5 files).")
def perspective_transform(target_input, auto_rect, corners, inset, tilt_x, tilt_y, bg, force):
    """Single & Bulk Perspective Corrector & 3D Tilt Transformer.

    Detects skewed rectangular screens/documents and warps them into straight, 
    front-facing images, or applies manual 4-corner / 3D tilt transformations.
    """
    try:
        fill_rgba = resolve_bg_rgba(bg)
        manual_quad = parse_manual_corners(corners) if corners.strip() else None
    except click.BadParameter as bp:
        click.secho(f"Error: {bp.format_message()}", fg="red", bold=True)
        return

    valid_extensions = (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tiff", ".tif", ".gif")
    current_dir = os.getcwd()
    files_to_process = tuple()

    if target_input.lower() == "all":
        files_to_process = tuple(
            f for f in os.listdir(current_dir)
            if f.lower().endswith(valid_extensions) and "_perspective." not in f.lower()
        )
        if not files_to_process:
            click.secho("No supported raster images found in this folder.", fg="yellow")
            return

        click.echo(f"Found {len(files_to_process)} image(s) for perspective processing.")
        if len(files_to_process) > 5 and not force:
            click.secho(f"\n[WARNING] You are about to process {len(files_to_process)} files.", fg="yellow", bold=True)
            if not click.confirm("Are you sure you want to proceed?"):
                click.echo("Operation cancelled by user.")
                return
    else:
        if not os.path.exists(target_input):
            click.secho(f"Error: The file '{target_input}' was not found.", fg="red", bold=True)
            return
        if not target_input.lower().endswith(valid_extensions):
            click.secho(f"Error: Unsupported file format. Supported: {', '.join(valid_extensions)}", fg="red", bold=True)
            return
        files_to_process = (target_input,)

    mode_desc = "Manual 4-Corner" if manual_quad is not None else ("Auto-Rectify" if auto_rect else f"3D Tilt ({tilt_x}, {tilt_y})")
    click.echo(f"\n--- Perspective Transform (Mode: {mode_desc} | Inset: {inset}px) ---")
    success_count = 0

    for file_name in files_to_process:
        base_name, orig_ext = os.path.splitext(file_name)
        orig_ext_lower = orig_ext.lower()

        if orig_ext_lower in (".jpg", ".jpeg") and (manual_quad is not None or auto_rect or fill_rgba[3] == 255):
            out_ext = ".jpg"
            out_path = f"{base_name}_perspective{out_ext}"
        elif orig_ext_lower == ".webp":
            out_ext = ".webp"
            out_path = f"{base_name}_perspective{out_ext}"
        else:
            out_ext = ".png"
            out_path = f"{base_name}_perspective{out_ext}"

        try:
            click.echo(f"Processing '{file_name}'...")
            with Image.open(file_name) as pil_img:
                rgba_np = np.array(pil_img.convert("RGBA"))
                bgra_np = cv2.cvtColor(rgba_np, cv2.COLOR_RGBA2BGRA)

                if manual_quad is not None:
                    warped_bgra = rectify_from_quad(bgra_np, manual_quad, inset_px=inset)
                elif auto_rect:
                    detected = detect_largest_quadrilateral(bgra_np)
                    if detected is None:
                        click.secho(f"  -> Warning: No clear 4-corner rectangle detected in '{file_name}'. Try --corners.", fg="yellow")
                        continue
                    warped_bgra = rectify_from_quad(bgra_np, detected, inset_px=inset)
                else:
                    if abs(tilt_x) < 1e-4 and abs(tilt_y) < 1e-4:
                        click.secho("  -> Warning: Both --tilt-x and --tilt-y are 0.0; skipping.", fg="yellow")
                        continue
                    warped_bgra = apply_3d_tilt(bgra_np, tilt_x, tilt_y, fill_rgba)

                out_rgba = cv2.cvtColor(warped_bgra, cv2.COLOR_BGRA2RGBA)
                result_pil = Image.fromarray(out_rgba, mode="RGBA")

                if os.path.exists(out_path):
                    os.remove(out_path)

                if out_ext == ".jpg":
                    rgb_bg = Image.new("RGB", result_pil.size, fill_rgba[:3])
                    rgb_bg.paste(result_pil, (0, 0), result_pil)
                    rgb_bg.save(out_path, format="JPEG", quality=95)
                elif out_ext == ".webp":
                    result_pil.save(out_path, format="WEBP", quality=92, method=6)
                else:
                    result_pil.save(out_path, format="PNG")

                click.secho(f"  -> Saved: {out_path} ({result_pil.width}x{result_pil.height} px)", fg="cyan")
                success_count += 1
        except Exception as e:
            click.secho(f"  -> Failed to transform '{file_name}': {e}", fg="red", bold=True)

    click.secho(f"\nFinished! Successfully transformed {success_count}/{len(files_to_process)} image(s).", fg="green", bold=True)

if __name__ == "__main__":
    perspective_transform()
