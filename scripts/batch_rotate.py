"""
Batch & Single Image Rotator (90°/180°/270° & Free-Angle via Click)
===================================================================
Rotates a single image or an entire directory ('all') clockwise/counter-clockwise 
by exact angles or any custom floating-point degree (e.g., 22.5, -15.0). 
Supports automatic canvas expansion (--expand) with transparent or solid 
background fill (--bg) to prevent corner clipping.

Supports all major raster formats: PNG, JPG, JPEG, WebP, BMP, TIFF, and GIF.

Prerequisites:
    pip install Pillow click

Usage:
    python batch_rotate.py <target_input> [options]

Examples:
    python batch_rotate.py photo.jpg --angle 90 --dir right
    python batch_rotate.py icon.png --angle 22.5 --expand --bg transparent
    python batch_rotate.py all -a 180 -f
"""

import os
import click
from PIL import Image, ImageColor

def resolve_fill_color(bg_spec):
    """Converts 'transparent' or any CSS/hex color into an RGBA tuple."""
    clean = bg_spec.strip().lower()
    if clean == "transparent":
        return (0, 0, 0, 0)
    try:
        rgb = ImageColor.getrgb(bg_spec.strip())
        return (rgb[0], rgb[1], rgb[2], 255)
    except ValueError:
        raise click.BadParameter(f"Invalid background color '{bg_spec}'. Use 'transparent', color name, or hex (e.g. '#000000').")

def rotate_single_image(img, angle, direction, expand, fill_rgba):
    """Rotates a Pillow image cleanly using 2x supersampled anti-aliasing for smooth diagonal edges."""
    rgba = img.convert("RGBA")
    effective_angle = -abs(angle) if direction == "right" else abs(angle)
    if angle < 0:
        effective_angle = -angle if direction == "left" else angle

    norm_deg = effective_angle % 360
    if norm_deg == 90:
        return rgba.transpose(Image.Transpose.ROTATE_90)
    elif norm_deg == 180:
        return rgba.transpose(Image.Transpose.ROTATE_180)
    elif norm_deg == 270:
        return rgba.transpose(Image.Transpose.ROTATE_270)
    elif norm_deg == 0:
        return rgba

    # 4x supersampling anti-aliasing to eliminate jagged staircase edges on angled borders
    ss_factor = 4
    hi_res = rgba.resize((rgba.width * ss_factor, rgba.height * ss_factor), Image.Resampling.BICUBIC)
    rotated_hi = hi_res.rotate(
        effective_angle,
        resample=Image.Resampling.BICUBIC,
        expand=expand,
        fillcolor=fill_rgba,
    )
    target_size = (
        max(1, rotated_hi.width // ss_factor),
        max(1, rotated_hi.height // ss_factor),
    )
    return rotated_hi.resize(target_size, Image.Resampling.LANCZOS)


# --- CLICK CLI CONFIGURATION ---

@click.command()
@click.argument("target_input")
@click.option("-a", "--angle", type=float, default=90.0, show_default=True, help="Rotation angle in degrees (e.g., 90, 180, 22.5).")
@click.option("-d", "--dir", "direction", type=click.Choice(["right", "left"], case_sensitive=False), default="right", show_default=True, help="Rotation direction: clockwise ('right') or counter-clockwise ('left').")
@click.option("--expand/--no-expand", default=True, show_default=True, help="Expand output canvas so rotated corners are not cropped.")
@click.option("-b", "--bg", default="transparent", show_default=True, help="Fill color for exposed corners ('transparent', 'black', 'white', or hex).")
@click.option("-f", "--force", is_flag=True, help="Bypass confirmation prompt for large batches (>5 files).")
def rotate_images(target_input, angle, direction, expand, bg, force):
    """Single & Bulk Image Rotator (Exact & Free-Angle).

    Rotates a single image or an entire folder ('all') clockwise or 
    counter-clockwise by any angle while preserving alpha transparency.
    """
    try:
        fill_rgba = resolve_fill_color(bg)
    except click.BadParameter as bp:
        click.secho(f"Error: {bp.format_message()}", fg="red", bold=True)
        return

    valid_extensions = (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tiff", ".tif", ".gif")
    current_dir = os.getcwd()
    files_to_process = tuple()
    dir_mode = direction.lower()

    if target_input.lower() == "all":
        files_to_process = tuple(
            f for f in os.listdir(current_dir)
            if f.lower().endswith(valid_extensions) and "_rotated." not in f.lower()
        )
        if not files_to_process:
            click.secho("No supported raster images found in this folder.", fg="yellow")
            return

        click.echo(f"Found {len(files_to_process)} image(s) to rotate.")
        if len(files_to_process) > 5 and not force:
            click.secho(f"\n[WARNING] You are about to rotate a large batch ({len(files_to_process)} files).", fg="yellow", bold=True)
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

    click.echo(f"\n--- Rotating Images ({angle}° {dir_mode.upper()} | Expand: {expand} | BG: {bg}) ---")
    success_count = 0

    for file_name in files_to_process:
        base_name, orig_ext = os.path.splitext(file_name)
        orig_ext_lower = orig_ext.lower()

        if orig_ext_lower in (".jpg", ".jpeg") and fill_rgba[3] == 255:
            out_ext = ".jpg"
            out_path = f"{base_name}_rotated{out_ext}"
        elif orig_ext_lower == ".webp":
            out_ext = ".webp"
            out_path = f"{base_name}_rotated{out_ext}"
        else:
            out_ext = ".png"
            out_path = f"{base_name}_rotated{out_ext}"

        try:
            click.echo(f"Rotating '{file_name}'...")
            with Image.open(file_name) as img:
                result_img = rotate_single_image(img, angle, dir_mode, expand, fill_rgba)

                if os.path.exists(out_path):
                    os.remove(out_path)

                if out_ext == ".jpg":
                    rgb_bg = Image.new("RGB", result_img.size, fill_rgba[:3])
                    rgb_bg.paste(result_img, (0, 0), result_img)
                    rgb_bg.save(out_path, format="JPEG", quality=95)
                elif out_ext == ".webp":
                    result_img.save(out_path, format="WEBP", quality=90, method=6)
                else:
                    result_img.save(out_path, format="PNG")

                click.secho(f"  -> Saved: {out_path} ({result_img.width}x{result_img.height} px)", fg="cyan")
                success_count += 1
        except Exception as e:
            click.secho(f"  -> Failed to rotate '{file_name}': {e}", fg="red", bold=True)

    click.secho(f"\nFinished! Successfully rotated {success_count}/{len(files_to_process)} image(s).", fg="green", bold=True)

if __name__ == "__main__":
    rotate_images()
