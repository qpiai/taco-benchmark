"""Draw the images shown in README.md, from the files in results/ and docs/.

Writes three images into docs/images/:
  banner.png      title, logo and the headline numbers
  examples.jpg    the three example frames with their action and error
  comparison.png  our hand-pose errors next to the published TACO results

Run tools/label_examples.py first, so the example frames carry their object labels.

Needs Pillow and matplotlib (the website builder does not; only this script does).
Run from the repository root:  python3 tools/readme_figures.py
"""
import csv
import json
from pathlib import Path

import matplotlib
from PIL import Image, ImageDraw, ImageFont

# Draw to files only; there is no screen on a build machine. Must be set before pyplot loads.
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
ASSETS = ROOT / "docs" / "images"
OUTPUT = ROOT / "docs" / "images"

# The same colours as the QpiAI Pro website.
SIGNAL = "#4C00FE"
INK = "#1E1D22"
MUTED_TEXT = "#4A4653"
MUTED_BAR = "#C9C7CF"
RULE = "#DBDADD"
CANVAS = "#FBFBFC"
BAND = "#F4F0FF"

FONT_REGULAR = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def load_json(name):
    """Read one JSON file from results/ and return its contents."""
    with open(RESULTS / name) as file:
        return json.load(file)


def load_csv(name):
    """Read one CSV file from results/ and return a list of row dictionaries."""
    with open(RESULTS / name, newline="") as file:
        return list(csv.DictReader(file))


def font(size, bold=False):
    """Return a DejaVu font of the given pixel size."""
    if bold:
        return ImageFont.truetype(FONT_BOLD, size)
    return ImageFont.truetype(FONT_REGULAR, size)


def metric_mean(summary, metric_id):
    """Return the mean value of one metric in summary.json, looked up by its id."""
    for metric in summary["metrics"]:
        if metric["id"] == metric_id:
            return metric["mean"]
    raise KeyError(metric_id)


def draw_banner(summary):
    """Draw the wide title image: logo, title, subtitle and four headline numbers."""
    width = 1600
    height = 520
    image = Image.new("RGB", (width, height), BAND)
    draw = ImageDraw.Draw(image)

    # Logo in the top-left corner, scaled to a fixed height.
    logo = Image.open(ASSETS / "qpiai-pro.png").convert("RGBA")
    logo_height = 64
    logo_width = round(logo.width * logo_height / logo.height)
    logo = logo.resize((logo_width, logo_height), Image.LANCZOS)
    image.paste(logo, (80, 60), logo)

    draw.text((80, 160), "TACO Hand-Object Benchmark", font=font(64, bold=True), fill=INK)
    subtitle = "QpiAI Pro on all 2,311 TACO egocentric sequences, scored against motion capture"
    draw.text((80, 245), subtitle, font=font(28), fill=MUTED_TEXT)

    coverage = summary["coverage"]
    headline_numbers = [
        (f"{metric_mean(summary, 'pa_mpjpe'):.1f} mm", "PA-MPJPE"),
        (f"{metric_mean(summary, 'hands_found'):.1f}%", "hands found"),
        (f"{metric_mean(summary, 'name_acc'):.1f}%", "object names correct"),
        (f"{coverage['scored_clips']:,}", "clips scored"),
    ]

    # Four equal white cards along the bottom.
    card_top = 330
    card_height = 130
    gap = 24
    card_width = (width - 2 * 80 - 3 * gap) // 4
    for index, (value, label) in enumerate(headline_numbers):
        left = 80 + index * (card_width + gap)
        box = (left, card_top, left + card_width, card_top + card_height)
        draw.rounded_rectangle(box, radius=16, fill="white", outline=RULE, width=2)
        draw.text((left + 28, card_top + 18), value, font=font(48, bold=True), fill=SIGNAL)
        draw.text((left + 28, card_top + 84), label, font=font(24), fill=MUTED_TEXT)

    image.save(OUTPUT / "banner.png", optimize=True)


def draw_example_grid(examples):
    """Put the example frames in a grid three wide, each with a caption bar underneath."""
    tile_width = 640
    tile_height = 360
    caption_height = 64
    gap = 12
    columns = 3
    rows = (len(examples) + columns - 1) // columns

    width = columns * tile_width + (columns + 1) * gap
    height = rows * (tile_height + caption_height) + (rows + 1) * gap
    grid = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(grid)

    for index, example in enumerate(examples):
        column = index % columns
        row = index // columns
        left = gap + column * (tile_width + gap)
        top = gap + row * (tile_height + caption_height + gap)

        frame = Image.open(ROOT / example["image"]).convert("RGB")
        frame = frame.resize((tile_width, tile_height), Image.LANCZOS)
        grid.paste(frame, (left, top))

        # Caption: the TACO action on the first line, the clip's errors on the second.
        caption_top = top + tile_height
        draw.rectangle((left, caption_top, left + tile_width, caption_top + caption_height), fill=CANVAS)
        draw.text((left + 14, caption_top + 8), example["action"], font=font(20, bold=True), fill=INK)
        errors = (f"PA-MPJPE {example['pa_mpjpe_mm']:.1f} mm  ·  "
                  f"trajectory error {example['path_err_mm']:.1f} mm  ·  "
                  f"{example['percentile']}th percentile clip")
        draw.text((left + 14, caption_top + 36), errors, font=font(16), fill=MUTED_TEXT)

    grid.save(OUTPUT / "examples.jpg", quality=88, optimize=True)


def style_axes(axes):
    """Give a matplotlib chart the plain look of the website: no box, light grid."""
    for side in ["top", "right", "left"]:
        axes.spines[side].set_visible(False)
    axes.spines["bottom"].set_color(RULE)
    axes.tick_params(colors=MUTED_TEXT, length=0)
    axes.xaxis.grid(True, color=RULE, linewidth=0.8)
    axes.set_axisbelow(True)


def pa_mpjpe_of(row):
    """Return the PA-MPJPE of one comparison row as a number, for sorting."""
    return float(row["pa_mpjpe_mm"])


def draw_comparison(comparison_rows):
    """Two side-by-side bar charts: PA-MPJPE and root-relative MPJPE for every method."""
    # Best (lowest PA-MPJPE) at the top of the chart.
    rows = sorted(comparison_rows, key=pa_mpjpe_of, reverse=True)

    labels = []
    colours = []
    for row in rows:
        labels.append(row["method"])
        if row["source"] == "this benchmark":
            colours.append(SIGNAL)
        else:
            colours.append(MUTED_BAR)

    columns = [("pa_mpjpe_mm", "PA-MPJPE (mm, lower is better)"),
               ("mpjpe_rootrel_mm", "Root-relative MPJPE (mm, lower is better)")]

    figure, all_axes = plt.subplots(1, 2, figsize=(13, 3.8), sharey=True)
    for axes, (column, title) in zip(all_axes, columns):
        values = []
        for row in rows:
            values.append(float(row[column]))
        bars = axes.barh(labels, values, color=colours, height=0.62)
        axes.bar_label(bars, labels=[f"{value:g}" for value in values], padding=4,
                       color=INK, fontsize=10)
        axes.set_title(title, loc="left", color=INK, fontsize=12, fontweight="bold")
        axes.set_xlim(0, max(values) * 1.15)
        style_axes(axes)

    figure.text(0.01, 0.01, "Published numbers: Liu et al., CVPR 2024, Table 2 (40-sequence test split, "
                "right hand, single images). QpiAI Pro: all scored clips, both hands, full videos.",
                fontsize=8.5, color=MUTED_TEXT)
    figure.tight_layout(rect=(0, 0.05, 1, 1))
    figure.savefig(OUTPUT / "comparison.png", dpi=150, facecolor="white")
    plt.close(figure)


def main():
    """Load the results and write all three README images."""
    OUTPUT.mkdir(parents=True, exist_ok=True)
    summary = load_json("summary.json")
    draw_banner(summary)
    draw_example_grid(load_json("examples.json"))
    draw_comparison(load_csv("published_comparison.csv"))
    print(f"Wrote README images to {OUTPUT}")


if __name__ == "__main__":
    main()
