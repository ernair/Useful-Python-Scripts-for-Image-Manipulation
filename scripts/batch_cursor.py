"""
Batch & Single Windows Cursor (.cur) & Theme Installer Generator (via Click)
============================================================================
Converts a single image or an entire folder of cursor graphics into Windows 
.cur cursor files with automatic hotspot detection, optional Color-to-Alpha 
background removal, auto-trimming, and automatic Windows theme 'install.inf' 
generation when run in 'all' mode.

Supports all major raster formats: JPG, JPEG, PNG, WebP, BMP, TIFF, and GIF.

Prerequisites:
    pip install Pillow click

Usage:
    python batch_cursor.py <target_input> [options]

Examples:
    python batch_cursor.py arrow.jpg
    python batch_cursor.py custom_crosshair.png --size 48 --hotspot 24 24
    python batch_cursor.py all --theme "Neon Cyber" --size 32 -b black
"""

import os
import io
import struct
import click
from PIL import Image, ImageChops

# Mapping of filename keywords to Windows .inf cursor roles and hotspot rules
# Roles order in Windows [Strings] / [Scheme.Cur]:
# pointer, help, work, busy, cross, text, hand, unavailiable, vert, horz, dgn1, dgn2, move, alternate, link
CURSOR_ROLE_RULES = (
    # (role_key, keywords_tuple, hotspot_mode)
    ("dgn1", ("diagonal resize 1", "dgn1", "nwse", "diagonal_1"), "center"),
    ("dgn2", ("diagonal resize 2", "dgn2", "nesw", "diagonal_2"), "center"),
    ("vert", ("vertical", "vert", "ns", "up_down"), "center"),
    ("horz", ("horizontal", "horz", "ew", "left_right"), "center"),
    ("move", ("move", "fleur", "all_scroll", "pan"), "center"),
    ("text", ("text", "ibeam", "beam"), "center"),
    ("busy", ("busy", "wait", "loading", "spinner"), "center"),
    ("unavailiable", ("unavailable", "unavailiable", "no", "forbidden", "block"), "center"),
    ("cross", ("cross", "precision", "crosshair"), "center"),
    ("work", ("working", "appstarting", "background"), "topleft"),
    ("help", ("help", "question"), "topleft"),
    ("link", ("link", "hand", "finger"), "link_finger"),
    ("pointer", ("arrow", "pointer", "normal", "default", "select"), "topleft"),
)

def remove_color_background(img, bg_color):
    """Applies Color-to-Alpha to cleanly remove solid black or white backgrounds."""
    rgba_img = img.convert("RGBA")
    pixels = rgba_img.getdata()
    new_pixels = []

    if bg_color == 'black':
        for r, g, b, a in pixels:
            max_c = max(r, g, b)
            if max_c == 0:
                new_pixels.append((0, 0, 0, 0))
            else:
                new_pixels.append((
                    int((r / max_c) * 255),
                    int((g / max_c) * 255),
                    int((b / max_c) * 255),
                    max_c
                ))
    elif bg_color == 'white':
        for r, g, b, a in pixels:
            min_c = min(r, g, b)
            if min_c == 255:
                new_pixels.append((0, 0, 0, 0))
            else:
                alpha = 255 - min_c
                new_pixels.append((
                    int(((r - min_c) / alpha) * 255),
                    int(((g - min_c) / alpha) * 255),
                    int(((b - min_c) / alpha) * 255),
                    alpha
                ))

    rgba_img.putdata(new_pixels)
    return rgba_img

def trim_and_fit_cursor(img, size, bg_mode, no_trim):
    """Removes background, trims empty transparent margins, and fits into a size x size square."""
    if bg_mode in ('black', 'white'):
        rgba = remove_color_background(img, bg_mode)
    else:
        rgba = img.convert("RGBA")

    if not no_trim:
        alpha = rgba.getchannel('A')
        mask = alpha.point(lambda p: 255 if p > 12 else 0)
        bbox = mask.getbbox()
        if bbox:
            rgba = rgba.crop(bbox)

    # Scale proportionally so the cursor fills the target size cleanly
    rgba.thumbnail((size, size), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    
    # Center symmetric cursors, or align top-left for pointers if needed
    offset_x = (size - rgba.width) // 2
    offset_y = (size - rgba.height) // 2
    canvas.paste(rgba, (offset_x, offset_y), rgba)
    return canvas

def detect_role_and_hotspot(filename, size, manual_hotspot):
    """Determines Windows cursor role and (hotspot_x, hotspot_y) from filename or manual override."""
    lower_name = os.path.splitext(os.path.basename(filename))[0].lower()
    matched_role = None
    hs_mode = "topleft"

    for role_key, keywords, mode in CURSOR_ROLE_RULES:
        if any(kw in lower_name for kw in keywords):
            matched_role = role_key
            hs_mode = mode
            break

    if manual_hotspot is not None:
        hx = max(0, min(size - 1, manual_hotspot[0]))
        hy = max(0, min(size - 1, manual_hotspot[1]))
        return matched_role, (hx, hy)

    if hs_mode == "center":
        return matched_role, (size // 2, size // 2)
    elif hs_mode == "link_finger":
        # Index finger tip is typically near upper-center-left
        return matched_role, (max(0, int(size * 0.35)), max(0, int(size * 0.1)))
    else:
        # Top-left arrow tip
        return matched_role, (max(0, int(size * 0.12)), max(0, int(size * 0.08)))

def find_actual_tip_hotspot(rgba_img, default_hs, hs_mode):
    """Refines top-left hotspot by finding the topmost-leftmost visible pixel of the pointer."""
    if hs_mode == "center":
        return default_hs
    w, h = rgba_img.size
    alpha = rgba_img.getchannel('A')
    pixels = alpha.load()
    # Scan top-to-bottom, left-to-right for the first opaque tip pixel
    for y in range(h):
        for x in range(w):
            if pixels[x, y] > 80:
                return (x, y)
    return default_hs

def save_as_cur(rgba_img, out_path, hotspot):
    """Encodes a Pillow RGBA image into a valid binary Windows .cur file with embedded PNG."""
    png_buffer = io.BytesIO()
    rgba_img.save(png_buffer, format="PNG")
    png_bytes = png_buffer.getvalue()

    w, h = rgba_img.size
    width_byte = 0 if w >= 256 else w
    height_byte = 0 if h >= 256 else h
    hx, hy = hotspot

    # ICONDIR header (6 bytes): Reserved=0, Type=2 (.CUR), Count=1
    icondir = struct.pack("<HHH", 0, 2, 1)
    # ICONDIRENTRY (16 bytes): Width, Height, ColorCount=0, Reserved=0, HotspotX, HotspotY, SizeInBytes, ImageOffset=22
    icondirentry = struct.pack("<BBBBHHII", width_byte, height_byte, 0, 0, hx, hy, len(png_bytes), 22)

    with open(out_path, "wb") as f:
        f.write(icondir)
        f.write(icondirentry)
        f.write(png_bytes)

def write_windows_inf(out_dir, theme_name, role_to_filename):
    """Generates a Windows right-click 'Install' .inf file bundling all mapped .cur files."""
    inf_path = os.path.join(out_dir, "install.inf")
    
    # Standard Windows 15-slot cursor scheme order
    scheme_order = (
        "pointer", "help", "work", "busy", "cross", "text", "hand",
        "unavailiable", "vert", "horz", "dgn1", "dgn2", "move", "alternate", "link"
    )
    
    cur_list_lines = []
    strings_lines = [f'SCHEME_NAME = "{theme_name}"']
    
    for role in scheme_order:
        if role in role_to_filename:
            fname = role_to_filename[role]
            cur_list_lines.append(f'"{fname}"')
            strings_lines.append(f'{role} = "{fname}"')

    # Build the HKCU registry scheme string using %10%\Cursors\<ThemeName>\<file.cur>
    reg_entries = []
    for role in scheme_order:
        if role in role_to_filename:
            reg_entries.append(f'%10%\\Cursors\\%SCHEME_NAME%\\{role_to_filename[role]}')
        else:
            reg_entries.append("")

    scheme_reg_value = ",".join(reg_entries)

    inf_content = f"""; Windows Mouse Cursor Theme Installer
; Right-click this file and select 'Install' to apply the cursor scheme.

[Version]
signature="$CHICAGO$"

[DefaultInstall]
CopyFiles = Scheme.Cur
AddReg    = Scheme.Reg

[DestinationDirs]
Scheme.Cur = 10,"Cursors\\%SCHEME_NAME%"

[Scheme.Reg]
HKCU,"Control Panel\\Cursors\\Schemes","%SCHEME_NAME%",,"{scheme_reg_value}"

[Scheme.Cur]
{chr(10).join(cur_list_lines)}

[Strings]
{chr(10).join(strings_lines)}
"""
    with open(inf_path, "w", encoding="utf-8") as f:
        f.write(inf_content)
    return inf_path

# --- CLICK CLI CONFIGURATION ---

@click.command()
@click.argument('target_input')
@click.option('-s', '--size', type=click.IntRange(16, 128), default=32, show_default=True, help='Cursor width and height in pixels (e.g., 32, 48, 64).')
@click.option('-b', '--bg', type=click.Choice(['black', 'white', 'none'], case_sensitive=False), default='black', show_default=True, help='Background color to remove via Color-to-Alpha.')
@click.option('--no-trim', is_flag=True, help='Do not auto-crop empty transparent margins before scaling.')
@click.option('--hotspot', nargs=2, type=int, default=None, help='Manual click hotspot X Y coordinates (e.g., --hotspot 0 0).')
@click.option('--theme', default='Custom Neon Theme', show_default=True, help="Theme name used in 'install.inf' when running in 'all' mode.")
@click.option('-f', '--force', is_flag=True, help='Bypass confirmation prompt for large batches (more than 15 files).')
def build_cursors(target_input, size, bg, no_trim, hotspot, theme, force):
    """Single & Bulk Windows Cursor (.cur) & Theme Installer Generator.
    
    Converts raster images into Windows .cur cursor files with automatic click 
    hotspot detection. When run with 'all', also generates a Windows 'install.inf' 
    installer file so you can install the entire cursor theme with one right-click.
    """
    valid_extensions = ('.jpg', '.jpeg', '.png', '.webp', '.bmp', '.tiff', '.tif', '.gif')
    current_dir = os.getcwd()
    files_to_process = tuple()
    bg_mode = bg.lower()
    is_batch_all = target_input.lower() == 'all'

    if is_batch_all:
        files_to_process = tuple(
            sorted(f for f in os.listdir(current_dir) if f.lower().endswith(valid_extensions))
        )
        if not files_to_process:
            click.secho("No supported raster images found in this folder.", fg='yellow')
            return

        click.echo(f"Found {len(files_to_process)} image(s) to convert into {size}x{size} .cur cursors.")
        CRITICAL_LIMIT = 15
        if len(files_to_process) > CRITICAL_LIMIT and not force:
            click.secho(f"\n[WARNING] You are about to convert {len(files_to_process)} files into cursors.", fg='yellow', bold=True)
            if not click.confirm("Are you sure you want to proceed?"):
                click.echo("Operation cancelled by user.")
                return
    else:
        if not os.path.exists(target_input):
            click.secho(f"Error: The file '{target_input}' was not found.", fg='red', bold=True)
            return
        if not target_input.lower().endswith(valid_extensions):
            click.secho(f"Error: Unsupported file format. Supported: {', '.join(valid_extensions)}", fg='red', bold=True)
            return
        files_to_process = (target_input,)

    click.echo(f"\n--- Generating Windows Cursors ({size}x{size} px | BG Removal: {bg_mode.upper()}) ---")
    success_count = 0
    role_map = {}

    for file_name in files_to_process:
        base_name, _ = os.path.splitext(os.path.basename(file_name))
        out_cur_name = f"{base_name}.cur"

        try:
            with Image.open(file_name) as img:
                cursor_rgba = trim_and_fit_cursor(img, size, bg_mode, no_trim)
                role, default_hs = detect_role_and_hotspot(file_name, size, hotspot)

                if hotspot is None:
                    # Determine whether this role uses center or tip hotspot
                    hs_mode = "center" if default_hs == (size // 2, size // 2) else "tip"
                    final_hs = find_actual_tip_hotspot(cursor_rgba, default_hs, hs_mode)
                else:
                    final_hs = default_hs

                save_as_cur(cursor_rgba, out_cur_name, final_hs)
                role_label = f"Role: {role}" if role else "Standalone cursor"
                click.secho(f"  -> Saved: {out_cur_name} (Hotspot: {final_hs[0]},{final_hs[1]} | {role_label})", fg='cyan')

                if role and role not in role_map:
                    role_map[role] = out_cur_name
                success_count += 1
        except Exception as e:
            click.secho(f"  -> Failed to convert '{file_name}': {e}", fg='red', bold=True)

    if is_batch_all and role_map:
        inf_path = write_windows_inf(current_dir, theme, role_map)
        click.secho(f"\nTheme Package Created! Generated '{os.path.basename(inf_path)}' for theme '{theme}' ({len(role_map)} mapped roles).", fg='green', bold=True)
        click.echo("Tip: Right-click 'install.inf' in Windows Explorer and select 'Install' to activate your cursor theme!")
    else:
        click.secho(f"\nFinished! Successfully created {success_count}/{len(files_to_process)} .cur file(s).", fg='green', bold=True)

if __name__ == "__main__":
    build_cursors()
