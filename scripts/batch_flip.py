"""
Batch & Single Image Mirror / Flipper (Horizontal & Vertical via Click)
=======================================================================
Mirrors a single image or an entire directory ('all') horizontally (left-to-right), 
vertically (top-to-bottom), or both while preserving full resolution and alpha 
transparency.

Supports all major raster formats: PNG, JPG, JPEG, WebP, BMP, TIFF, and GIF.

Prerequisites:
    pip install Pillow click

Usage:
    python batch_flip.py <target_input> [options]

Examples:
    python batch_flip.py cursor_left.png --mode horizontal
    python batch_flip.py reflection.jpg --mode vertical
    python batch_flip.py all -m horizontal -f
"""

import os
import click
from PIL import Image, ImageOps

def flip_single_image(img, mode):
    """Applies horizontal, vertical, or combined mirror transformation."""
    rgba = img.convert("RGBA")
    if mode == "vertical":
        return ImageOps.flip(rgba)
    elif mode == "both":
        return ImageOps.flip(ImageOps.mirror(rgba))
    else:
        return ImageOps.mirror(rgba)

# --- CLICK CLI CONFIGURATION ---

@click.command()
@click.argument("target_input")
@click.option("-m", "--mode", type=click.Choice(["horizontal", "vertical", "both"], case_sensitive=False), default="horizontal", show_default=True, help="Mirror axis: 'horizontal' (left-right), 'vertical' (top-bottom), or 'both'.")
@click.option("-f", "--force", is_flag=True, help="Bypass confirmation prompt for large batches (>5 files).")
def flip_images(target_input, mode, force):
    """Single & Bulk Horizontal / Vertical Image Flipper.

    Mirrors a single image or an entire folder ('all') horizontally, vertically, 
    or along both axes while preserving alpha transparency.
    """
    valid_extensions = (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tiff", ".tif", ".gif")
    current_dir = os.getcwd()
    files_to_process = tuple()
    flip_mode = mode.lower()

    if target_input.lower() == "all":
        files_to_process = tuple(
            f for f in os.listdir(current_dir)
            if f.lower().endswith(valid_extensions) and "_flipped." not in f.lower()
        )
        if not files_to_process:
            click.secho("No supported raster images found in this folder.", fg="yellow")
            return

        click.echo(f"Found {len(files_to_process)} image(s) to flip.")
        if len(files_to_process) > 5 and not force:
            click.secho(f"\n[WARNING] You are about to flip a large batch ({len(files_to_process)} files).", fg="yellow", bold=True)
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

    click.echo(f"\n--- Flipping Images (Axis: {flip_mode.upper()}) ---")
    success_count = 0

    for file_name in files_to_process:
        base_name, orig_ext = os.path.splitext(file_name)
        orig_ext_lower = orig_ext.lower()

        if orig_ext_lower in (".jpg", ".jpeg"):
            out_ext = ".jpg"
            out_path = f"{base_name}_flipped{out_ext}"
        elif orig_ext_lower == ".webp":
            out_ext = ".webp"
            out_path = f"{base_name}_flipped{out_ext}"
        elif orig_ext_lower == ".png":
            out_ext = ".png"
            out_path = f"{base_name}_flipped{out_ext}"
        else:
            out_ext = ".png"
            ext_tag = orig_ext_lower.lstrip(".")
            out_path = f"{base_name}_{ext_tag}_flipped{out_ext}"

        try:
            click.echo(f"Flipping '{file_name}'...")
            with Image.open(file_name) as img:
                result_img = flip_single_image(img, flip_mode)

                if os.path.exists(out_path):
                    os.remove(out_path)

                if out_ext == ".jpg":
                    result_img.convert("RGB").save(out_path, format="JPEG", quality=95)
                elif out_ext == ".webp":
                    result_img.save(out_path, format="WEBP", quality=90, method=6)
                else:
                    result_img.save(out_path, format="PNG")

                click.secho(f"  -> Saved: {out_path}", fg="cyan")
                success_count += 1
        except Exception as e:
            click.secho(f"  -> Failed to flip '{file_name}': {e}", fg="red", bold=True)

    click.secho(f"\nFinished! Successfully flipped {success_count}/{len(files_to_process)} image(s).", fg="green", bold=True)

if __name__ == "__main__":
    flip_images()
