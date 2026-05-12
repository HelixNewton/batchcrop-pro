#!/usr/bin/env python3
"""
BatchCrop Pro – Command Line Interface

Usage examples:
  python cli.py crop --input ./photos --output ./out --ratio 16:9
  python cli.py crop -i img1.jpg img2.png -o ./out --width 800 --height 600
  python cli.py crop -i ./photos -o ./out --center 512 512
  python cli.py crop -i ./photos -o ./out --profile my_profile.json
  python cli.py list-profiles
"""

import sys
import json
import multiprocessing
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor, as_completed

try:
    import click
except ImportError:
    print("Install click: pip install click")
    sys.exit(1)

from batchcrop_pro.models.crop_profile import (
    CropSettings, CropType, OutputSettings, CropProfile, ASPECT_RATIOS,
)
from batchcrop_pro.core.image_processor import ImageProcessor
from batchcrop_pro.utils.config import SUPPORTED_FORMATS, get_config, LOG_FILE
from batchcrop_pro.utils.logger import setup_logger


@click.group()
@click.option("--verbose", "-v", is_flag=True, help="Verbose output")
def cli(verbose: bool):
    """BatchCrop Pro – batch image cropping from the command line."""
    import logging
    level = logging.DEBUG if verbose else logging.INFO
    setup_logger(log_file=LOG_FILE, level=level)


@cli.command()
@click.option("--input", "-i", "inputs", multiple=True, required=True,
              help="Input file(s) or folder(s)")
@click.option("--output", "-o", required=True, help="Output folder")
@click.option("--ratio", "-r", default=None,
              help=f"Aspect ratio key: {', '.join(ASPECT_RATIOS.keys())}")
@click.option("--width", "-W", type=int, default=None, help="Fixed crop width (px)")
@click.option("--height", "-H", type=int, default=None, help="Fixed crop height (px)")
@click.option("--center", is_flag=True, help="Centre-crop to --width x --height")
@click.option("--percent", nargs=4, type=float, metavar="L T R B",
              help="Trim percentage from left/top/right/bottom edges")
@click.option("--smart", is_flag=True, help="Smart auto-crop (face-aware)")
@click.option("--quality", "-q", type=int, default=90, help="Export quality 1-100")
@click.option("--format", "-f", "fmt", default="same",
              type=click.Choice(["same", "jpg", "png", "webp", "bmp", "tiff"]),
              help="Output format")
@click.option("--no-exif", is_flag=True, help="Strip EXIF metadata")
@click.option("--rename", "-n", default=None, help="Rename pattern (e.g. {stem}_crop{suffix})")
@click.option("--workers", "-j", type=int, default=None,
              help="Parallel workers (default: CPU count)")
@click.option("--profile", "-p", "profile_path", default=None,
              help="Load settings from a saved profile JSON")
@click.option("--dry-run", is_flag=True, help="Preview without saving")
def crop(inputs, output, ratio, width, height, center, percent, smart,
         quality, fmt, no_exif, rename, workers, profile_path, dry_run):
    """Batch crop images from files or folders."""

    # Resolve settings: profile first, then CLI overrides
    if profile_path:
        profile = CropProfile.load(Path(profile_path))
        crop_s = profile.crop
        out_s = profile.output
        click.echo(f"Loaded profile: {profile.name}")
    else:
        crop_s = CropSettings()
        out_s = OutputSettings()

    # Crop type resolution
    if smart:
        crop_s.crop_type = CropType.SMART
    elif center and width and height:
        crop_s.crop_type = CropType.CENTER
        crop_s.center_width = width
        crop_s.center_height = height
    elif width and height and not ratio:
        crop_s.crop_type = CropType.FIXED_SIZE
        crop_s.fixed_width = width
        crop_s.fixed_height = height
    elif ratio:
        if ratio not in ASPECT_RATIOS:
            click.echo(f"Unknown ratio '{ratio}'. Valid: {', '.join(ASPECT_RATIOS.keys())}")
            sys.exit(1)
        crop_s.crop_type = CropType.ASPECT_RATIO
        crop_s.aspect_ratio_key = ratio
    elif percent:
        crop_s.crop_type = CropType.PERCENTAGE
        crop_s.percent_left, crop_s.percent_top, crop_s.percent_right, crop_s.percent_bottom = percent

    # Output settings
    out_s.output_dir = output
    out_s.quality = quality
    out_s.format = fmt
    out_s.preserve_exif = not no_exif
    if rename:
        out_s.auto_rename = True
        out_s.rename_pattern = rename

    n_workers = workers or get_config().get("parallel_workers", 4)

    # Collect input files
    paths: list[Path] = []
    for inp in inputs:
        p = Path(inp)
        if p.is_dir():
            paths.extend(
                q for q in sorted(p.iterdir())
                if q.is_file() and q.suffix.lower() in SUPPORTED_FORMATS
            )
        elif p.is_file() and p.suffix.lower() in SUPPORTED_FORMATS:
            paths.append(p)
        else:
            click.echo(f"Skipping: {inp}")

    if not paths:
        click.echo("No supported images found.")
        sys.exit(1)

    click.echo(f"Found {len(paths)} image(s) | crop: {crop_s.crop_type.label} | "
               f"format: {out_s.format} | quality: {out_s.quality}%")

    if dry_run:
        for p in paths:
            click.echo(f"  [dry-run] {p.name}")
        return

    Path(output).mkdir(parents=True, exist_ok=True)

    # Process
    crop_dict = crop_s.to_dict()
    out_dict = out_s.to_dict()

    from batchcrop_pro.core.batch_processor import _process_one

    done = errors = 0
    with click.progressbar(length=len(paths), label="Processing") as bar:
        with ProcessPoolExecutor(max_workers=n_workers) as pool:
            futures = {
                pool.submit(_process_one, str(p), crop_dict, out_dict): p
                for p in paths
            }
            for future in as_completed(futures):
                src = futures[future]
                try:
                    result = future.result()
                    if result["error"]:
                        errors += 1
                        click.echo(f"\n  ERROR {src.name}: {result['error']}")
                    else:
                        done += 1
                except Exception as e:
                    errors += 1
                    click.echo(f"\n  EXCEPTION {src.name}: {e}")
                bar.update(1)

    click.echo(f"\nDone: {done} succeeded, {errors} failed")
    if errors:
        sys.exit(1)


@cli.command("list-profiles")
def list_profiles():
    """List saved crop profiles."""
    paths = CropProfile.list_saved()
    if not paths:
        click.echo("No saved profiles.")
        return
    click.echo(f"Profiles in {paths[0].parent}:")
    for p in paths:
        try:
            profile = CropProfile.load(p)
            click.echo(f"  {profile.name:25s}  ({p.name})")
        except Exception:
            click.echo(f"  [corrupt] {p.name}")


@cli.command("show-profile")
@click.argument("profile_path")
def show_profile(profile_path):
    """Show the contents of a saved profile."""
    p = Path(profile_path)
    if not p.exists():
        # Try by name in profiles dir
        from batchcrop_pro.utils.config import PROFILES_DIR
        p = PROFILES_DIR / f"{profile_path}.json"
    if not p.exists():
        click.echo(f"Profile not found: {profile_path}")
        sys.exit(1)
    with open(p) as f:
        click.echo(json.dumps(json.load(f), indent=2))


if __name__ == "__main__":
    multiprocessing.set_start_method("spawn", force=True)
    cli()
