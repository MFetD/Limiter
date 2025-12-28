"""
CAT.py
=======

High‑resolution, **annotated activity timelines** from *gatekeeper.log* with
three views:

* **Daily**  – 24‑hour vertical strip, shows *Daily* & *Weekly* hours below.
* **Weekly** – 7 vertical day‑strips side‑by‑side.  Each strip annotated with
  that day’s **Daily** hours; a big **Weekly** total shown beneath the chart.
* **Monthly** – ISO‑weeks stacked vertically.  Each week annotated with its
  **Weekly** total; per‑day *Daily* hours also marked under each strip.

Color legend (color‑blind friendly)
----------------------------------
* **🔵 Blue**   `running = True`
* **🟠 Orange** `running = False`
* **⚪ Grey**    no data

All figures are saved in **C:\limiter\CAT** at 300 DPI:
```
YYYY‑MM‑DD.png   ← each day
YYYY‑W##.png     ← each ISO week
YYYY‑MM.png      ← each month
```

Install requirement:
```
pip install matplotlib
```

Quick‑start:
```python
from CAT import VisualizeDaily, VisualizeWeek, VisualizeMonth
VisualizeDaily()   # vertical strips, annotated totals
VisualizeWeek()    # week panorama, per‑day + weekly totals
VisualizeMonth()   # month overview, weekly totals stacked
```
"""
from __future__ import annotations

import os
import re
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Dict, List, Tuple

import matplotlib.pyplot as plt
from matplotlib.patches import Patch

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
LOG_PATH: str = r"C:\limiter\gatekeeper.log"
OUTPUT_DIR: str = r"C:\limiter\CAT"
DPI: int = 300               # high‑resolution output
DAY_FIGSIZE = (3, 10)        # width × height in inches (vertical)

# Color‑blind‑friendly palette (modifiable by the user)
COLOR_RUNNING = "#0072B2"   # blue
COLOR_IDLE    = "#E69F00"   # orange
COLOR_GAP     = "#BDBDBD"   # grey

COLOR_MAP = {
    "running": COLOR_RUNNING,
    "idle":    COLOR_IDLE,
    "gap":     COLOR_GAP,
}

# ---------------------------------------------------------------------------
# Regular expression to parse log lines (captures daily & weekly hours)
# ---------------------------------------------------------------------------
_LINE_RE = re.compile(
    r"(?P<date>\d{4}-\d{2}-\d{2}) "
    r"(?P<time>\d{2}:\d{2}:\d{2}),\d+\s+"
    r"running=(?P<running>\w+)\s+"
    r"within=\w+\s+"               # ignored flag
    r"daily=(?P<daily>\d+\.\d+)\s+"
    r"weekly=(?P<weekly>\d+\.\d+)"
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _ensure_dirs():
    os.makedirs(OUTPUT_DIR, exist_ok=True)


def _parse_log(log_path: str = LOG_PATH):
    """Return per‑day structures:
    {
        date_str: {
            'timeline': {minute_idx: 'running'|'idle'},
            'daily': float,   # last recorded that day
            'weekly': float,  # last recorded that day
        }
    }
    """
    if not os.path.exists(log_path):
        raise FileNotFoundError(f"Log file not found: {log_path}")

    days: Dict[str, Dict] = defaultdict(lambda: {"timeline": {}, "daily": 0.0, "weekly": 0.0, "_ts": None})

    with open(log_path, "r", encoding="utf-8") as fp:
        for raw in fp:
            m = _LINE_RE.match(raw.strip())
            if not m:
                continue
            date_str = m.group("date")
            time_str = m.group("time")
            ts = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M:%S")
            minute_idx = ts.hour * 60 + ts.minute
            state = "running" if m.group("running").lower() == "true" else "idle"
            # timeline
            days[date_str]["timeline"][minute_idx] = state
            # overwrite daily/weekly – we keep the *last* encountered (latest timestamp)
            days[date_str]["daily"] = float(m.group("daily"))
            days[date_str]["weekly"] = float(m.group("weekly"))
            days[date_str]["_ts"] = ts

    if not days:
        raise ValueError("No usable entries found in log file.")
    return days


def _build_timeline(minute_map: Dict[int, str]) -> List[str]:
    timeline = ["gap"] * 1440
    for minute, state in minute_map.items():
        timeline[minute] = state
    return timeline


def _compress(timeline: List[str], scale: float = 1.0) -> List[Tuple[float, float, str]]:
    """Compress timeline into segments scaled by *scale* (minutes→units)."""
    segments: List[Tuple[float, float, str]] = []
    current_state = timeline[0]
    start_min = 0
    for minute in range(1, 1440):
        if timeline[minute] != current_state:
            segments.append(((start_min/scale), ((minute - start_min)/scale), COLOR_MAP[current_state]))
            current_state = timeline[minute]
            start_min = minute
    segments.append(((start_min/scale), ((1440 - start_min)/scale), COLOR_MAP[current_state]))
    return segments


def _legend(ax):
    ax.legend(
        handles=[
            Patch(facecolor=COLOR_RUNNING, label="running = True"),
            Patch(facecolor=COLOR_IDLE,    label="running = False"),
            Patch(facecolor=COLOR_GAP,     label="no data"),
        ],
        loc="center left",
        bbox_to_anchor=(1.02, 0.5),
        frameon=False,
    )

# ---------------------------------------------------------------------------
# DAILY VIEW
# ---------------------------------------------------------------------------

def VisualizeDaily(log_path: str = LOG_PATH, output_dir: str = OUTPUT_DIR):
    _ensure_dirs()
    day_data = _parse_log(log_path)
    scale = 60.0  # convert minutes→hours for y‑axis

    out_paths = []
    for date_str, info in sorted(day_data.items()):
        timeline = _build_timeline(info["timeline"])
        segments = _compress(timeline, scale=scale)

        plt.figure(figsize=DAY_FIGSIZE)
        ax = plt.gca()

        for start, dur, color in segments:
            ax.broken_barh([(0, 10)], (start, dur), facecolors=color)

        ax.set_xlim(0, 10)
        ax.set_xticks([])
        ax.set_ylim(0, 24)
        ax.invert_yaxis()
        hour_ticks = list(range(0, 25, 2))
        ax.set_yticks(hour_ticks)
        ax.set_yticklabels([f"{h:02d}:00" for h in hour_ticks])
        ax.set_ylabel("Time of day (hrs)")
        ax.set_title(f"Limiter activity – {date_str}")
        ax.grid(axis="y", linestyle=":", linewidth=0.4)

        _legend(ax)

        # Annotated totals (below chart, centered)
        plt.figtext(0.5, -0.08, f"Daily: {info['daily']:.2f} h    Weekly: {info['weekly']:.2f} h",
                    ha="center", va="top", fontsize=9)

        plt.tight_layout()
        out_path = os.path.join(output_dir, f"{date_str}.png")
        plt.savefig(out_path, dpi=DPI, bbox_inches="tight")
        plt.close()
        out_paths.append(out_path)
    return out_paths

# ---------------------------------------------------------------------------
# WEEKLY VIEW
# ---------------------------------------------------------------------------

def VisualizeWeek(log_path: str = LOG_PATH, output_dir: str = OUTPUT_DIR):
    _ensure_dirs()
    day_data = _parse_log(log_path)
    scale = 60.0

    # group by ISO week
    week_map: Dict[Tuple[int, int], Dict[int, Dict]] = defaultdict(dict)  # → weekday:info
    for date_str, info in day_data.items():
        dt = datetime.strptime(date_str, "%Y-%m-%d")
        year, week_no, weekday = dt.isocalendar()
        week_map[(year, week_no)][weekday] = info

    out_paths = []
    for (year, week_no), week_days in sorted(week_map.items()):
        fig_w, fig_h = (2 * 7 + 3), 7  # horizontal panorama, shorter height in hours scale
        plt.figure(figsize=(fig_w, fig_h))
        ax = plt.gca()

        # build weekly total: max of weekly values encountered (should equal last day)
        weekly_total = max(d["weekly"] for d in week_days.values())

        for day_idx in range(1, 8):
            info = week_days.get(day_idx)
            x_off = (day_idx - 1) * 2.5
            if info:
                timeline = _build_timeline(info["timeline"])
                segments = _compress(timeline, scale)
                for start, dur, color in segments:
                    ax.broken_barh([(x_off, 2)], (start, dur), facecolors=color)
                # Daily label under each column
                ax.text(x_off + 1, 24.3, f"{info['daily']:.1f}h", ha="center", va="bottom", fontsize=8)
            else:
                # no data column placeholder
                ax.broken_barh([(x_off, 2)], (0, 24), facecolors=COLOR_GAP, alpha=0.2)
                ax.text(x_off + 1, 24.3, "–", ha="center", va="bottom", fontsize=8)

        # Axis formatting (hours)
        ax.set_xlim(0, 7 * 2.5)
        ax.set_xticks([i * 2.5 + 1 for i in range(7)])
        ax.set_xticklabels(["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], rotation=45)
        ax.set_ylim(0, 24)
        ax.invert_yaxis()
        ax.set_yticks(range(0, 25, 4))
        ax.set_yticklabels([f"{h}" for h in range(0, 25, 4)])
        ax.set_ylabel("Hour of day")
        ax.set_title(f"Limiter activity – ISO Week {week_no}, {year}")
        ax.grid(axis="y", linestyle=":", linewidth=0.4)

        _legend(ax)

        # Weekly total annotation across bottom center
        plt.figtext(0.5, -0.06, f"Weekly total: {weekly_total:.2f} hours", ha="center", va="top", fontsize=10)

        plt.tight_layout()
        out_path = os.path.join(output_dir, f"{year}-W{week_no:02d}.png")
        plt.savefig(out_path, dpi=DPI, bbox_inches="tight")
        plt.close()
        out_paths.append(out_path)
    return out_paths

# ---------------------------------------------------------------------------
# MONTHLY VIEW
# ---------------------------------------------------------------------------

def VisualizeMonth(log_path: str = LOG_PATH, output_dir: str = OUTPUT_DIR):
    _ensure_dirs()
    day_data = _parse_log(log_path)
    scale = 60.0

    # group by (year, month) → nested weeks → weekdays
    month_map: Dict[Tuple[int, int], Dict[Tuple[int, int], Dict[int, Dict]]] = defaultdict(lambda: defaultdict(dict))
    for date_str, info in day_data.items():
        dt = datetime.strptime(date_str, "%Y-%m-%d")
        month_key = (dt.year, dt.month)
        iso_year, iso_week, weekday = dt.isocalendar()
        week_key = (iso_year, iso_week)
        month_map[month_key][week_key][weekday] = info

    out_paths = []
    for (year, month), weeks in sorted(month_map.items()):
        n_weeks = len(weeks)
        fig_w, fig_h = (2 * 7 + 3), 7 * n_weeks + 1
        plt.figure(figsize=(fig_w, fig_h))
        ax = plt.gca()

        for wk_idx, ((iso_year, iso_week), days) in enumerate(sorted(weeks.items())):
            y_off = wk_idx * 24  # each week block is 24 hrs tall after scaling
            # compute weekly total for annotation
            weekly_total = max(d["weekly"] for d in days.values())

            for day_idx in range(1, 8):
                info = days.get(day_idx)
                x_off = (day_idx - 1) * 2.5
                if info:
                    timeline = _build_timeline(info["timeline"])
                    segments = _compress(timeline, scale)
                    for start, dur, color in segments:
                        ax.broken_barh([(x_off, 2)], (y_off + start, dur), facecolors=color)
                    # daily label
                    ax.text(x_off + 1, y_off - 0.4, f"{info['daily']:.1f}h", ha="center", va="top", fontsize=7)
                else:
                    ax.broken_barh([(x_off, 2)], (y_off + 0, 24), facecolors=COLOR_GAP, alpha=0.2)
                    ax.text(x_off + 1, y_off - 0.4, "–", ha="center", va="top", fontsize=7)

            # weekly total label at right
            ax.text(7 * 2.5 + 0.5, y_off + 12, f"{weekly_total:.1f}h", ha="left", va="center", fontsize=9)

        # Axis & labels
        ax.set_xlim(0, 7 * 2.5 + 1.5)
        ax.set_xticks([i * 2.5 + 1 for i in range(7)])
        ax.set_xticklabels(["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], rotation=45)
        ax.set_ylim(0, max(1, n_weeks) * 24)
        ax.invert_yaxis()
        ax.set_ylabel("Hour of day (stacked weeks)")
        ax.set_yticks([wk * 24 for wk in range(n_weeks + 1)])
        ax.set_yticklabels([])
        month_name = datetime(year, month, 1).strftime("%B %Y")
        ax.set_title(f"Limiter activity – {month_name}")
        ax.grid(axis="y", linestyle=":", linewidth=0.4)

        _legend(ax)

        plt.tight_layout()
        out_path = os.path.join(OUTPUT_DIR, f"{year}-{month:02d}.png")
        plt.savefig(out_path, dpi=DPI, bbox_inches="tight")
        plt.close()
        out_paths.append(out_path)
    return out_paths

# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    print("Daily charts:")
    for p in VisualizeDaily():
        print("  →", p)

    print("Weekly charts:")
    for p in VisualizeWeek():
        print("  →", p)

    print("Monthly charts:")
    for p in VisualizeMonth():
        print("  →", p)
