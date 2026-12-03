"""Generate report charts from measured benchmark/concurrency JSON."""
from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "docs" / "figures"
BENCH = json.loads((ROOT / "docs" / "benchmarks.json").read_text(encoding="utf-8"))
CONC = json.loads((ROOT / "docs" / "concurrency.json").read_text(encoding="utf-8"))

INK = "#12211f"
MUTED = "#6b7a75"
GRID = "#e7ece6"
TEAL = "#0f766e"
TEAL_SOFT = "#8ac9bb"
AMBER = "#c97a1a"
GRAY = "#9aa8a2"


def esc(text):
    return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# ---------------------------------------------------------------------------
# Figure: indexed vs unindexed, large dataset (log latency axis)
# ---------------------------------------------------------------------------

large = BENCH["scales"]["large"]["queries"]
rows = []
for qid in ["Q1", "Q2", "Q3", "Q4", "Q5", "Q6", "Q7", "Q8"]:
    q = large[qid]
    rows.append((qid, q["label"], q["no_index"]["median_ms"], q["indexed"]["median_ms"], q["speedup"]))

width, height = 1400, 650
plot_l, plot_r, plot_t, plot_b = 258, 1220, 124, 566
lo, hi = -2.0, 3.0  # 0.01 ms .. 1000 ms, log10


def lx(ms):
    return plot_l + (math.log10(max(0.01, ms)) - lo) / (hi - lo) * (plot_r - plot_l)


parts = []
parts.append(f'<svg viewBox="0 0 {width} {height}" width="{width}" height="{height}" xmlns="http://www.w3.org/2000/svg">')
parts.append(f'<rect width="{width}" height="{height}" fill="#f7f9f5"/>')
parts.append(f'<text x="40" y="48" font-family="Georgia,serif" font-size="27" fill="{INK}">Indexed vs unindexed query latency</text>')
parts.append(f'<text x="40" y="72" font-family="Segoe UI,Arial" font-size="11.5" fill="{MUTED}">Large dataset · 411,974 total rows / 337,737 enrollments · median of 5 timed runs (log scale)</text>')
for exponent in range(-2, 4):
    x = lx(10 ** exponent)
    parts.append(f'<line x1="{x:.1f}" y1="{plot_t}" x2="{x:.1f}" y2="{plot_b}" stroke="{GRID}" stroke-width="1"/>')
    label = f"{10 ** exponent:g} ms"
    parts.append(f'<text x="{x:.1f}" y="{plot_b + 18}" text-anchor="middle" font-family="Segoe UI,Arial" font-size="9" fill="{MUTED}">{label}</text>')

group_h = (plot_b - plot_t) / len(rows)
for i, (qid, label, noidx, idx, speedup) in enumerate(rows):
    center = plot_t + i * group_h + group_h / 2
    parts.append(f'<text x="{plot_l - 14}" y="{center - 1}" text-anchor="end" font-family="Cascadia Code,Consolas,monospace" font-size="10.5" font-weight="700" fill="{TEAL}">{qid}</text>')
    parts.append(f'<text x="{plot_l - 50}" y="{center - 1}" text-anchor="end" font-family="Segoe UI,Arial" font-size="9" fill="{MUTED}">{esc(label[:30])}</text>')
    # no-index
    x0 = lx(noidx)
    parts.append(f'<rect x="{plot_l}" y="{center - 13}" width="{max(2, x0 - plot_l):.1f}" height="10" rx="2" fill="#e7d6bf"/>')
    parts.append(f'<text x="{x0 + 6:.1f}" y="{center - 4}" font-family="Segoe UI,Arial" font-size="8" fill="#8a6329">{noidx:,.3f} ms</text>')
    # indexed
    x1 = lx(idx)
    parts.append(f'<rect x="{plot_l}" y="{center + 1}" width="{max(2, x1 - plot_l):.1f}" height="10" rx="2" fill="{TEAL}"/>')
    parts.append(f'<text x="{x1 + 6:.1f}" y="{center + 10}" font-family="Segoe UI,Arial" font-size="8" fill="{TEAL}">{idx:,.3f} ms</text>')
    colour = AMBER if speedup < 1 else TEAL
    parts.append(f'<text x="{plot_r + 34}" y="{center + 2}" font-family="Segoe UI,Arial" font-size="9.5" font-weight="700" fill="{colour}">{speedup:.2f}×</text>')

parts.append(f'<rect x="930" y="36" width="12" height="8" rx="2" fill="#e7d6bf"/><text x="948" y="44" font-family="Segoe UI,Arial" font-size="9" fill="{MUTED}">no secondary indexes</text>')
parts.append(f'<rect x="1080" y="36" width="12" height="8" rx="2" fill="{TEAL}"/><text x="1098" y="44" font-family="Segoe UI,Arial" font-size="9" fill="{MUTED}">indexed schema</text>')
parts.append(f'<text x="{plot_r + 20}" y="{plot_t - 12}" font-family="Segoe UI,Arial" font-size="9" fill="{MUTED}">speedup</text>')
parts.append(f'<text x="40" y="{height - 18}" font-family="Segoe UI,Arial" font-size="9" fill="{MUTED}">Protocol: 1 warm-up + 5 timed executions per query; PRAGMA automatic_index=OFF in both modes. Q2’s 2,060× gain reflects 20 correlated waitlist probes eliminated by idx_enrollments_offering_status.</text>')
parts.append("</svg>")
(FIG / "fig-query-latency.html").write_text(
    f'<!doctype html><html><head><meta charset="utf-8"><style>html,body{{margin:0;width:{width}px;height:{height}px;overflow:hidden}}svg{{display:block}}</style></head><body>{''.join(parts)}</body></html>',
    encoding="utf-8",
)

# ---------------------------------------------------------------------------
# Figure: scaling across small / medium / large
# ---------------------------------------------------------------------------

series = [("Q1", "Weekly schedule", TEAL), ("Q3", "Velocity range", "#3c6e9e"), ("Q5", "Waitlist pressure", AMBER), ("Q7", "Audit trail", "#8a5a8f")]
scales = [("small", "10,563", BENCH["scales"]["small"]), ("medium", "103,445", BENCH["scales"]["medium"]), ("large", "411,974", BENCH["scales"]["large"])]

width, height = 1400, 640
parts = [f'<svg viewBox="0 0 {width} {height}" width="{width}" height="{height}" xmlns="http://www.w3.org/2000/svg">']
parts.append(f'<rect width="{width}" height="{height}" fill="#f7f9f5"/>')
parts.append(f'<text x="40" y="48" font-family="Georgia,serif" font-size="27" fill="{INK}">Latency scaling across three dataset sizes</text>')
parts.append(f'<text x="40" y="72" font-family="Segoe UI,Arial" font-size="11.5" fill="{MUTED}">Operational queries remain interactive as the ledger grows 39×; analytical scans still grow with N. Log latency axis.</text>')

panels = [(60, "No secondary indexes", False), (730, "With composite / partial indexes", True)]
panel_w, panel_h = 590, 410
for panel_index, (px, title, indexed) in enumerate(panels):
    py = 120
    parts.append(f'<rect x="{px}" y="{py}" width="{panel_w}" height="{panel_h}" rx="12" fill="#ffffff" stroke="#dce5dd"/>')
    parts.append(f'<text x="{px + 20}" y="{py + 26}" font-family="Segoe UI,Arial" font-size="12" font-weight="700" fill="{INK}">{title}</text>')
    left, right = px + 58, px + panel_w - 24
    top, bottom = py + 62, py + panel_h - 44
    for exponent in range(-2, 4):
        y = bottom - (exponent - (-2)) / 5 * (bottom - top)
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{right}" y2="{y:.1f}" stroke="{GRID}" stroke-width="1"/>')
        parts.append(f'<text x="{left - 8}" y="{y + 3:.1f}" text-anchor="end" font-family="Segoe UI,Arial" font-size="8" fill="{MUTED}">{10 ** exponent:g}</text>')
    xs = [left + i * (right - left) / 2 for i in range(3)]
    for i, (scale_key, rows_label, payload) in enumerate(scales):
        parts.append(f'<text x="{xs[i]:.1f}" y="{bottom + 18}" text-anchor="middle" font-family="Segoe UI,Arial" font-size="9" fill="{MUTED}">{scale_key} · {rows_label}</text>')
    for qid, label, colour in series:
        points = []
        for i, (scale_key, _, payload) in enumerate(scales):
            q = payload["queries"][qid]
            value = q["indexed" if indexed else "no_index"]["median_ms"]
            points.append((xs[i], bottom - (math.log10(max(0.01, value)) + 2) / 5 * (bottom - top), value))
        path = " ".join(f"{'M' if i == 0 else 'L'}{x:.1f},{y:.1f}" for i, (x, y, _) in enumerate(points))
        parts.append(f'<path d="{path}" fill="none" stroke="{colour}" stroke-width="2"/>')
        for x, y, value in points:
            parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.2" fill="{colour}" stroke="#fff" stroke-width="1.2"/>')
        # Exact medians are reported in Table 6-3; endpoint labels would collide
        # at the large scale where Q1, Q5, and Q7 converge below 0.05 ms.
    if panel_index == 0:
        parts.append(f'<text x="{px + panel_w - 18}" y="{py + 26}" text-anchor="end" font-family="Segoe UI,Arial" font-size="9" fill="{AMBER}">baseline</text>')
    else:
        parts.append(f'<text x="{px + panel_w - 18}" y="{py + 26}" text-anchor="end" font-family="Segoe UI,Arial" font-size="9" fill="{TEAL}">optimised</text>')

legend_x = 90
for i, (qid, label, colour) in enumerate(series):
    x = legend_x + i * 230
    parts.append(f'<line x1="{x}" y1="592" x2="{x + 24}" y2="592" stroke="{colour}" stroke-width="2.5"/>')
    parts.append(f'<circle cx="{x + 12}" cy="592" r="3" fill="{colour}"/>')
    parts.append(f'<text x="{x + 32}" y="596" font-family="Segoe UI,Arial" font-size="10" fill="{MUTED}">{qid} · {label}</text>')
parts.append(f'<text x="40" y="{height - 12}" font-family="Segoe UI,Arial" font-size="9" fill="{MUTED}">Each point is the median of five timed runs after one warm-up. Q2 is omitted from this panel because its 2,060× speedup would compress the other series.</text>')
parts.append("</svg>")
(FIG / "fig-scaling.html").write_text(
    f'<!doctype html><html><head><meta charset="utf-8"><style>html,body{{margin:0;width:{width}px;height:{height}px;overflow:hidden}}svg{{display:block}}</style></head><body>{''.join(parts)}</body></html>',
    encoding="utf-8",
)

# ---------------------------------------------------------------------------
# Concurrency infographic
# ---------------------------------------------------------------------------

c = CONC
width, height = 1200, 520
p50 = c["latency_ms"]["median"]
p95 = c["latency_ms"]["p95"]
p99 = c["latency_ms"]["p99"]
mx = c["latency_ms"]["max"]
parts = [f'<svg viewBox="0 0 {width} {height}" width="{width}" height="{height}" xmlns="http://www.w3.org/2000/svg">']
parts.append(f'<rect width="{width}" height="{height}" fill="#f7f9f5"/>')
parts.append(f'<text x="40" y="46" font-family="Georgia,serif" font-size="26" fill="{INK}">Last-seat stress test: correctness under 32-way contention</text>')
parts.append(f'<text x="40" y="68" font-family="Segoe UI,Arial" font-size="11" fill="{MUTED}">20 rounds · 640 requests · SQLite 3.53.1 · BEGIN IMMEDIATE + conditional counter update</text>')

parts.append(f'<rect x="40" y="96" width="420" height="356" rx="12" fill="#0b3d3a"/>')
parts.append(f'<text x="64" y="132" font-family="Segoe UI,Arial" font-size="9" letter-spacing="2" fill="#8ecfc1">CORRECTNESS OUTCOME</text>')
for i, (value, label) in enumerate([("0", "oversold rounds"), ("0", "request errors"), ("20 / 20", "waitlist promotions"), ("640", "concurrent requests")]):
    y = 178 + i * 62
    parts.append(f'<text x="64" y="{y}" font-family="Georgia,serif" font-size="28" fill="#ffffff">{value}</text>')
    parts.append(f'<text x="64" y="{y + 18}" font-family="Segoe UI,Arial" font-size="9" fill="#a9cdc3">{label}</text>')

parts.append(f'<text x="510" y="126" font-family="Segoe UI,Arial" font-size="12" font-weight="700" fill="{INK}">Request latency during the stampede</text>')
parts.append(f'<text x="510" y="145" font-family="Segoe UI,Arial" font-size="9.5" fill="{MUTED}">All 32 threads released by a barrier; each request is a full registration transaction.</text>')
labels = [("p50", p50), ("p95", p95), ("p99", p99), ("max", mx)]
base_y = 430
bar_w = 110
for i, (label, value) in enumerate(labels):
    x = 520 + i * 160
    h = (value / mx) * 230
    parts.append(f'<rect x="{x}" y="{base_y - h}" width="{bar_w}" height="{h}" rx="5" fill="{"#c97a1a" if i >= 2 else "#0f766e"}"/>')
    parts.append(f'<text x="{x + bar_w / 2}" y="{base_y - h - 9}" text-anchor="middle" font-family="Segoe UI,Arial" font-size="10" font-weight="700" fill="{INK}">{value:.0f} ms</text>')
    parts.append(f'<text x="{x + bar_w / 2}" y="{base_y + 17}" text-anchor="middle" font-family="Segoe UI,Arial" font-size="9" fill="{MUTED}">{label}</text>')
parts.append(f'<line x1="510" y1="{base_y}" x2="1150" y2="{base_y}" stroke="#dce5dd"/>')
parts.append(f'<text x="510" y="492" font-family="Segoe UI,Arial" font-size="9" fill="{MUTED}">SQLite serialises writers, so p95 latency reflects queueing behind earlier transactions — the price of an exact, oversell-free counter.</text>')
parts.append("</svg>")
(FIG / "fig-concurrency.html").write_text(
    f'<!doctype html><html><head><meta charset="utf-8"><style>html,body{{margin:0;width:{width}px;height:{height}px;overflow:hidden}}svg{{display:block}}</style></head><body>{''.join(parts)}</body></html>',
    encoding="utf-8",
)
print("wrote chart HTML files")

