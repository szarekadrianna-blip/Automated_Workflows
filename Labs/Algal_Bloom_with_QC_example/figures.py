"""Small charts for the LaTeX template and a map of the science product."""

import calendar
from datetime import date, datetime, timedelta

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import rasterio
from matplotlib.colors import ListedColormap, TwoSlopeNorm
from matplotlib.patches import Patch

from eo_processing.common import file_hash, read_json
from eo_processing.preparation import warp
from project import ROOT

INK, GOOD, BAD, NA, BLUE = "#143247", "#007667", "#C96031", "#899EAD", "#236788"
LIGHT = "#DDE7EA"
plt.rcParams.update(
    {
        "font.size": 9.5,
        "axes.labelcolor": INK,
        "text.color": INK,
        "xtick.color": INK,
        "ytick.color": INK,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.spines.left": False,
        "axes.edgecolor": LIGHT,
        "axes.axisbelow": True,
        "xtick.major.size": 0,
        "ytick.major.size": 0,
    }
)


def date_of(row):
    return date.fromisoformat(row["day"])


def daily_label(row):
    return date_of(row).strftime("%d %b") + "  /  " + row["item_id"][:3]


def plot_week(data):
    rows = data["rows"]
    colors = [GOOD, "#5C91B2", "#B6D7DF", "#9A7186", "#DB9959", "#EFF0EC"]
    labels = ["Usable", "Cloud", "Cirrus", "Shadow", "Snow or ice", "Other"]
    fig = plt.figure(figsize=(7.8, 2.45))
    if not rows:
        fig.text(0.5, 0.52, "No catalogued acquisitions in this week", ha="center", fontsize=12)
        return fig
    n = min(len(rows), 5)
    for i, row in enumerate(rows[:n]):
        ax = fig.add_axes([(i + 0.02) / n, 0.18, 0.96 / n, 0.67])
        ax.set_title(daily_label(row), fontsize=9.4)
        ax.axis("off")
        try:
            if not row["mask_path"]:
                raise FileNotFoundError
            # Map cloud classes onto the output footprint; the valid mask is authoritative.
            src_dir = ROOT / "data" / row["item_id"]
            scl = read_json(src_dir / "manifest.json")["members"][0]["bands"]["scl"]
            source = src_dir / scl["file"]
            if file_hash(source) != scl["sha256"]:
                raise ValueError("SCL checksum changed")
            with rasterio.open(ROOT / row["mask_path"]) as ds, rasterio.open(source) as s:
                mask = ds.read(1)
                grid = dict(
                    shape=list(mask.shape), transform=list(ds.transform)[:6], crs=str(ds.crs)
                )
                cls = warp(s.read(1), scl["plan"], grid, categorical=True)
            codes = np.full(mask.shape, 5.0)
            codes[np.isin(cls, [8, 9])] = 1
            codes[cls == 10] = 2
            codes[cls == 3] = 3
            codes[cls == 11] = 4
            codes[mask == 1] = 0
            codes[np.isnan(mask)] = np.nan
            ax.imshow(
                codes, cmap=ListedColormap(colors), vmin=-0.5, vmax=5.5, interpolation="nearest"
            )
        except (OSError, ValueError, KeyError, rasterio.errors.RasterioError):
            ax.text(0.5, 0.5, "Map unavailable", ha="center", va="center", color=BAD, fontsize=8)
    fig.legend(
        handles=[Patch(color=c, label=l) for c, l in zip(colors, labels)],
        ncol=6,
        loc="lower center",
        frameon=False,
        handlelength=1,
        columnspacing=1.5,
        fontsize=8.8,
    )
    return fig


def plot_month(data):
    rows = data["rows"]
    fig, ax = plt.subplots(figsize=(7.8, 2.38))
    fig.subplots_adjust(left=0.075, right=0.985, bottom=0.22, top=0.80)
    limit = data["policy"]["science"]["minimum_valid_fraction"] * 100
    ax.axhline(
        limit, color=INK, linewidth=1.1, linestyle=(0, (4, 3)), label=f"QC minimum  {limit:g}%"
    )
    for j, row in enumerate(rows):
        v = row["coverage"]
        if v is None:
            ax.scatter(j, 0, color=NA, marker="x", s=45)
        else:
            c = GOOD if row["state"] == "accepted" else BAD
            ax.bar(j, v * 100, width=0.63, color=c)
            ax.scatter(j, v * 100, color=c, marker="_", s=70, clip_on=False)
    ax.set_ylim(-2, 106)
    ax.set_xlim(-0.6, max(0.6, len(rows) - 0.4))
    ax.set_yticks([0, 25, 50, 75, 100], ["0%", "25%", "50%", "75%", "100%"])
    ax.grid(axis="y", color=LIGHT)
    ax.set_xticks(range(len(rows)), [date_of(r).strftime("%d") for r in rows])
    ax.set_xlabel(date.fromisoformat(data["start"]).strftime("Acquisition day in %B %Y"))
    if not rows:
        ax.text(0.5, 0.3, "No scene records", transform=ax.transAxes, ha="center")
    ax.legend(
        handles=[
            Patch(color=GOOD, label="Accepted"),
            Patch(color=BAD, label="Held"),
            plt.Line2D([], [], color=NA, marker="x", ls="", label="Unavailable"),
            ax.lines[0],
        ],
        loc="lower left",
        bbox_to_anchor=(0, 1.01),
        ncol=4,
        frameon=False,
        fontsize=8.8,
    )
    return fig


def plot_quarter(data):
    fig, ax = plt.subplots(figsize=(7.8, 2.45))
    fig.subplots_adjust(left=0.08, right=0.98, bottom=0.20, top=0.81)
    rows = data["rows"]
    first, end = date.fromisoformat(data["start"]), date.fromisoformat(data["end"])
    limit = 100 * data["policy"]["candidate_fraction"]
    ymax = min(105, max(20, limit * 1.25, 115 * (data["summary"]["peak_fraction"] or 0)))
    ax.set_ylim(-0.19 * ymax, ymax)
    ax.set_xlim(
        first - timedelta(days=1), datetime.combine(end, datetime.max.time()).replace(microsecond=0)
    )
    ax.axhline(
        limit, color=BLUE, linestyle=(0, (4, 3)), label=f"Review signal  {limit:g}%", linewidth=1.2
    )
    ax.axhline(0, color=LIGHT)
    for r in rows:
        x = datetime.fromisoformat(r["acquired_at"]).replace(tzinfo=None)
        if r["fraction"] is None:
            ax.scatter(
                x, -0.1 * ymax, s=23, marker="x", color=BAD if r["coverage"] is not None else NA
            )
        else:
            v = r["fraction"] * 100
            ax.vlines(x, 0, v, color=GOOD, linewidth=1.4)
            ax.scatter(x, v, s=28, color=GOOD)
    ax.set_yticks([k for k in ax.get_yticks() if 0 <= k <= ymax])
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(100, decimals=0))
    ax.grid(axis="y", color=LIGHT)
    ax.xaxis.set_major_locator(mdates.DayLocator(bymonthday=[1, 15]))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    ax.legend(
        handles=[
            plt.Line2D([], [], marker="o", color=GOOD, ls="", label="Accepted"),
            plt.Line2D([], [], marker="x", color=BAD, ls="", label="Held"),
            plt.Line2D([], [], marker="x", color=NA, ls="", label="Unavailable"),
            ax.lines[0],
        ],
        loc="lower left",
        bbox_to_anchor=(0, 1.01),
        ncol=4,
        frameon=False,
        fontsize=8.8,
    )
    return fig


def plot_year(data):
    fig, ax = plt.subplots(figsize=(7.8, 2.3))
    fig.subplots_adjust(left=0.055, right=0.99, top=0.8, bottom=0.18)
    months = data["months"]
    x = np.arange(12)
    total, valid, passed = (
        np.array([m[k] for m in months]) for k in ("expected", "verified", "accepted")
    )
    ax.bar(x, passed, color=GOOD, label="Accepted", width=0.7)
    ax.bar(x, valid - passed, bottom=passed, color="#DC9263", label="Held", width=0.7)
    ax.bar(x, total - valid, bottom=valid, color=NA, label="Unavailable", width=0.7)
    ax.legend(ncol=3, loc="lower left", bbox_to_anchor=(0, 1.01), frameon=False)
    ax.set_xticks(x, list(calendar.month_abbr)[1:])
    ax.yaxis.set_major_locator(matplotlib.ticker.MaxNLocator(nbins=5, integer=True))
    ax.set_ylim(0, max(1, max(total)) * 1.07)
    ax.set_xlim(-0.6, 11.6)
    ax.grid(axis="y", color=LIGHT)
    return fig


def draw(data, path):
    f = {
        "weekly": plot_week,
        "monthly": plot_month,
        "quarterly": plot_quarter,
        "yearly": plot_year,
    }[data["cadence"]](data)
    f.savefig(path, dpi=220)
    plt.close(f)


def science_figure(data, folder):
    """Show one accepted acquisition alongside the screened record for its year."""
    samples = [r for r in data["rows"] if r["fraction"] is not None]
    if not samples:
        return
    peak = max(samples, key=lambda x: x["fraction"])
    with rasterio.open(ROOT / peak["index_path"]) as src:
        grid, b = src.read(1), src.bounds
        extent = (b.left / 1000, b.right / 1000, b.bottom / 1000, b.top / 1000)
        crs = str(src.crs)
    fig = plt.figure(figsize=(11.8, 6.1))
    fig.text(
        0.055, 0.923, "Western Lake Erie   /   Algal bloom screening", fontsize=19, weight="bold"
    )
    fig.text(
        0.055,
        0.862,
        f"Sentinel-2  |  {data['start'][:4]}  |  {len(samples)} accepted scenes  |  Peak candidate share on {peak['day']}",
        fontsize=11,
    )
    ax = fig.add_axes([0.07, 0.235, 0.235, 0.52])
    im = ax.imshow(
        grid,
        extent=extent,
        cmap="BrBG_r",
        norm=TwoSlopeNorm(0, -0.12, 0.12),
        interpolation="nearest",
    )
    ax.set_facecolor("#DFE5E8")
    ax.set_title(f"NDCI on {peak['day']}", fontsize=11, pad=10)
    ax.set_xlabel("Easting (km)")
    ax.set_ylabel("Northing (km)")
    ax.ticklabel_format(useOffset=False, style="plain")
    ax.yaxis.set_major_locator(matplotlib.ticker.MaxNLocator(5))
    bar = fig.colorbar(im, cax=fig.add_axes([0.31, 0.245, 0.012, 0.50]), extend="both")
    bar.set_label("NDCI  /  unitless")
    ax = fig.add_axes([0.46, 0.255, 0.5, 0.49])
    x = [date_of(r) for r in samples]
    y = [100 * r["fraction"] for r in samples]
    ax.scatter(x, y, s=32, color=GOOD, label="Accepted scene")
    rule = 100 * data["policy"]["candidate_fraction"]
    ax.axhline(rule, color=BLUE, ls="--", lw=1, label=f"Review signal  {rule:g}%")
    other = [date_of(r) for r in data["rows"] if r["fraction"] is None]
    ax.scatter(
        other,
        [-0.10 * max(10, max(y), rule)] * len(other),
        marker="x",
        color=BAD,
        s=14,
        label="No estimate",
    )
    ax.set_ylim(-0.17 * max(10, max(y), rule), 1.18 * max(10, max(y), rule))
    ax.set_yticks([k for k in ax.get_yticks() if 0 <= k <= ax.get_ylim()[1]])
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(100, decimals=0))
    ax.set_xlim(
        date.fromisoformat(data["start"]) - timedelta(days=2),
        datetime.combine(date.fromisoformat(data["end"]), datetime.max.time()).replace(
            microsecond=0
        ),
    )
    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    ax.grid(axis="y", color=LIGHT)
    ax.set_title("Candidate share of usable water pixels", fontsize=11, pad=16)
    ax.legend(loc="upper left", frameon=False, fontsize=9)
    fig.text(
        0.055,
        0.12,
        f"{crs}  /  20 m  /  Gray pixels are masked.     {peak['item_id']}     {100 * peak['coverage']:.1f}% usable     {peak['area_km2']:.3f} km² above threshold.",
        fontsize=10,
    )
    t = data["settings"]["product"]["parameters"]["threshold"]
    fig.text(
        0.055,
        0.062,
        f"Trial screen   /   NDCI > {t:g}   /   Crosses mark held or missing estimates. Field observations are needed to identify a bloom or assess toxicity.",
        fontsize=9.5,
    )
    fig.text(
        0.055,
        0.019,
        "Contains modified Copernicus Sentinel data " + data["start"][:4] + " via Earth Search.",
        fontsize=8.5,
        color=NA,
    )
    fig.savefig(folder / "product.png", dpi=190)
    plt.close(fig)
