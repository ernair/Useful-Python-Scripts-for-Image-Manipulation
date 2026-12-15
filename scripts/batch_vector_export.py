"""
Batch & Single SVG & PDF to Raster Exporter (via Click, resvg-py & PyMuPDF)
===========================================================================
Renders scalable vector graphics (.svg) using the high-precision Rust-based 
'resvg-py' engine (preserving complex gradients, filters, and masks) and PDF 
documents (.pdf) via 'PyMuPDF' into crisp PNG, WebP, or JPG raster images.

Prerequisites:
    pip install resvg-py pymupdf Pillow click

Usage:
    python batch_vector_export.py <target_input> [options]

Examples:
    python batch_vector_export.py logo.svg --scale 3.0 --format png
    python batch_vector_export.py manual.pdf --pages 1-3 --scale 2.0 --format jpg
    python batch_vector_export.py all --pages all --format webp -f
"""

import os
import io
import click
import pymupdf
from PIL import Image, ImageColor

try:
    import resvg_py
    HAS_RESVG = True
except ImportError:
    HAS_RESVG = False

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

def parse_page_selection(pages_spec, total_pages):
    """Parses 'all', '1', or '1-3,5' into a sorted tuple of 0-based page indices."""
    clean = pages_spec.strip().lower()
    if clean == "all":
        return tuple(range(total_pages))

    selected = set()
    for part in clean.split(","):
        token = part.strip()
        if not token:
            continue
        if "-" in token:
            bounds = token.split("-", 1)
            try:
                start_p = int(bounds[0].strip())
                end_p = int(bounds[1].strip())
            except ValueError:
                raise click.BadParameter(f"Invalid page range '{token}'.")
            if start_p < 1 or end_p < start_p:
                raise click.BadParameter(f"Invalid page range '{token}' (pages start at 1).")
            for p in range(start_p, min(end_p, total_pages) + 1):
                selected.add(p - 1)
        else:
            try:
                p_num = int(token)
            except ValueError:
                raise click.BadParameter(f"Invalid page number '{token}'.")
            if 1 <= p_num <= total_pages:
                selected.add(p_num - 1)

    return tuple(sorted(selected))

def save_rendered_rgba(rgba, out_name, out_format, bg_rgba):
    """Composites optional solid background and saves RGBA image in target format."""
    if bg_rgba[3] == 255:
        bg_canvas = Image.new("RGBA", rgba.size, bg_rgba)
        bg_canvas.paste(rgba, (0, 0), rgba)
        rgba = bg_canvas

    if os.path.exists(out_name):
        os.remove(out_name)

    if out_format == "jpg":
        rgb_final = Image.new("RGB", rgba.size, (255, 255, 255) if bg_rgba[3] == 0 else bg_rgba[:3])
        rgb_final.paste(rgba, (0, 0), rgba)
        rgb_final.save(out_name, format="JPEG", quality=95)
    elif out_format == "webp":
        rgba.save(out_name, format="WEBP", quality=92, method=6)
    else:
        rgba.save(out_name, format="PNG")

    click.secho(f"  -> Exported: {out_name} ({rgba.width}x{rgba.height} px)", fg="cyan")

def render_svg_with_resvg(file_path, out_format, scale, max_dim, bg_rgba):
    """Renders an SVG file with full gradient/filter fidelity using resvg-py."""
    base_name = os.path.splitext(os.path.basename(file_path))[0]
    out_name = f"{base_name}.{out_format}"

    # Render at 1x first to determine intrinsic SVG dimensions
    base_png = resvg_py.svg_to_bytes(svg_path=file_path)
    with Image.open(io.BytesIO(base_png)) as probe_img:
        orig_w, orig_h = probe_img.size

    effective_scale = scale
    max_side = max(orig_w * scale, orig_h * scale)
    if max_side > max_dim and max(orig_w, orig_h) > 0:
        effective_scale = float(max_dim) / max(orig_w, orig_h)
        click.secho(
            f"  -> Clamped scale from {scale}x to {effective_scale:.2f}x (max dimension: {max_dim} px).",
            fg="yellow",
        )

    target_w = max(1, int(round(orig_w * effective_scale)))
    rendered_bytes = resvg_py.svg_to_bytes(svg_path=file_path, width=target_w)
    with Image.open(io.BytesIO(rendered_bytes)) as rendered_img:
        save_rendered_rgba(rendered_img.convert("RGBA"), out_name, out_format, bg_rgba)
    return 1

def render_document_pages(file_path, out_format, scale, max_dim, pages_spec, bg_rgba):
    """Renders SVG (via resvg-py) or PDF pages (via PyMuPDF) to raster files."""
    base_name, orig_ext = os.path.splitext(os.path.basename(file_path))
    is_svg = orig_ext.lower() == ".svg"
    is_pdf = orig_ext.lower() == ".pdf"

    if is_svg and HAS_RESVG:
        return render_svg_with_resvg(file_path, out_format, scale, max_dim, bg_rgba)

    use_alpha = (bg_rgba[3] == 0) and (out_format in ("png", "webp"))
    doc = pymupdf.open(file_path)
    exported = 0
    try:
        total_pages = len(doc)
        if total_pages == 0:
            return 0

        page_indices = parse_page_selection(pages_spec, total_pages) if is_pdf else (0,)
        if not page_indices:
            click.secho(f"  -> Warning: Requested pages '{pages_spec}' out of range (1..{total_pages}).", fg="yellow")
            return 0

        for p_idx in page_indices:
            page = doc.load_page(p_idx)
            rect = page.rect
            effective_scale = scale
            max_side = max(rect.width * scale, rect.height * scale)

            if max_side > max_dim and max(rect.width, rect.height) > 0:
                effective_scale = float(max_dim) / max(rect.width, rect.height)
                click.secho(
                    f"  -> Clamped scale from {scale}x to {effective_scale:.2f}x (max dimension: {max_dim} px).",
                    fg="yellow",
                )

            matrix = pymupdf.Matrix(effective_scale, effective_scale)
            pix = page.get_pixmap(matrix=matrix, alpha=use_alpha)
            png_bytes = pix.tobytes("png")

            with Image.open(io.BytesIO(png_bytes)) as rendered_img:
                if is_pdf and (total_pages > 1 or len(page_indices) > 1 or pages_spec.strip().lower() != "1"):
                    out_name = f"{base_name}_page_{p_idx + 1:03d}.{out_format}"
                else:
                    out_name = f"{base_name}.{out_format}"

                save_rendered_rgba(rendered_img.convert("RGBA"), out_name, out_format, bg_rgba)
                exported += 1
    finally:
        doc.close()

    return exported

# --- CLICK CLI CONFIGURATION ---

@click.command()
@click.argument("target_input")
@click.option("--format", "out_format", type=click.Choice(["png", "webp", "jpg"], case_sensitive=False), default="png", show_default=True, help="Target raster output format.")
@click.option("-s", "--scale", type=click.FloatRange(0.25, 16.0), default=2.0, show_default=True, help="Render scale multiplier (e.g., 1.0 = 72 DPI, 2.0 = 144 DPI).")
@click.option("--max-dim", type=click.IntRange(256, 16384), default=4096, show_default=True, help="Maximum pixel width/height safety limit to prevent oversized renders.")
@click.option("-p", "--pages", default="all", show_default=True, help="PDF pages to export: 'all', '1', or ranges like '1-3,5' (ignored for SVG).")
@click.option("-b", "--bg", default="transparent", show_default=True, help="Background fill: 'transparent' (PNG/WebP) or solid color/hex (e.g., 'white', '#000000').")
@click.option("-f", "--force", is_flag=True, help="Bypass confirmation prompt for large batches (>5 files).")
def export_vectors(target_input, out_format, scale, max_dim, pages, bg, force):
    """Single & Bulk SVG and PDF to Raster Exporter.

    Renders scalable vector graphics (.svg) via resvg-py and PDF documents (.pdf) 
    via PyMuPDF into crisp PNG, WebP, or JPG images.
    """
    try:
        bg_rgba = resolve_bg_rgba(bg)
    except click.BadParameter as bp:
        click.secho(f"Error: {bp.format_message()}", fg="red", bold=True)
        return

    valid_extensions = (".svg", ".pdf")
    current_dir = os.getcwd()
    files_to_process = tuple()
    fmt = out_format.lower()

    if target_input.lower() == "all":
        files_to_process = tuple(
            sorted(f for f in os.listdir(current_dir) if f.lower().endswith(valid_extensions))
        )
        if not files_to_process:
            click.secho("No supported .svg or .pdf files found in this folder.", fg="yellow")
            return

        click.echo(f"Found {len(files_to_process)} vector/PDF file(s) to render.")
        if len(files_to_process) > 5 and not force:
            click.secho(f"\n[WARNING] You are about to render {len(files_to_process)} files.", fg="yellow", bold=True)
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

    engine_tag = "resvg-py + PyMuPDF" if HAS_RESVG else "PyMuPDF"
    click.echo(f"\n--- Rendering Vectors/PDFs [{engine_tag}] (Format: {fmt.upper()} | Scale: {scale}x | Max Dim: {max_dim}px) ---")
    total_exported = 0

    for file_name in files_to_process:
        try:
            click.echo(f"Rendering '{file_name}'...")
            total_exported += render_document_pages(file_name, fmt, scale, max_dim, pages, bg_rgba)
        except click.BadParameter as bp:
            click.secho(f"  -> {bp.format_message()}", fg="red", bold=True)
        except Exception as e:
            click.secho(f"  -> Failed to render '{file_name}': {e}", fg="red", bold=True)

    click.secho(f"\nFinished! Exported {total_exported} raster image(s).", fg="green", bold=True)

if __name__ == "__main__":
    export_vectors()
