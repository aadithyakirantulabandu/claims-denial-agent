import json
from pathlib import Path

REPORTS = Path(__file__).resolve().parent

CATEGORY_COLOR = {
    "resubmit": "#2a78d6",
    "appeal": "#1baf7a",
    "write_off": "#eda100",
    "escalate_human": "#008300",
}
CATEGORY_LABEL = {
    "resubmit": "Resubmit",
    "appeal": "Appeal",
    "write_off": "Write off",
    "escalate_human": "Escalate human",
}
CRITICAL = "#d03b3b"
INK_PRIMARY = "#0b0b0b"
INK_MUTED = "#898781"
SURFACE = "#fcfcfb"
BORDER = "rgba(11,11,11,0.10)"

TILE, GAP, PAD_X, PAD_TOP, PAD_BOTTOM = 44, 12, 32, 78, 46


def render(log_path: Path, out_path: Path) -> None:
    claims = [json.loads(line) for line in log_path.read_text().splitlines()]
    n = len(claims)
    row_width = n * TILE + (n - 1) * GAP
    width = row_width + 2 * PAD_X
    height = PAD_TOP + TILE + PAD_BOTTOM

    parts = [
        f'<svg viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg" '
        f'font-family="system-ui, -apple-system, Segoe UI, sans-serif">',
        f'<rect x="0" y="0" width="{width}" height="{height}" rx="10" '
        f'fill="{SURFACE}" stroke="{BORDER}"/>',
        f'<text x="{PAD_X}" y="24" font-size="13" font-weight="600" fill="{INK_PRIMARY}">'
        f"Agent decisions over the simulated claim stream</text>",
        f'<text x="{PAD_X}" y="40" font-size="11" fill="{INK_MUTED}">'
        f"13 new claims, stream order &#8594; tile color = decision path, red ring = guardrail-blocked</text>",
    ]

    # legend
    legend_y = 60
    lx = PAD_X
    for path, color in CATEGORY_COLOR.items():
        label = CATEGORY_LABEL[path]
        parts.append(f'<rect x="{lx}" y="{legend_y - 10}" width="12" height="12" rx="3" fill="{color}"/>')
        parts.append(f'<text x="{lx + 18}" y="{legend_y}" font-size="11" fill="{INK_PRIMARY}">{label}</text>')
        lx += 18 + 9 * len(label) + 22
    parts.append(f'<circle cx="{lx + 6}" cy="{legend_y - 4}" r="7" fill="{CRITICAL}"/>')
    parts.append(
        f'<text x="{lx + 6}" y="{legend_y - 1}" font-size="9" font-weight="700" '
        f'fill="white" text-anchor="middle">!</text>'
    )
    parts.append(f'<text x="{lx + 18}" y="{legend_y}" font-size="11" fill="{INK_PRIMARY}">Guardrail-blocked</text>')

    for i, claim in enumerate(claims):
        x = PAD_X + i * (TILE + GAP)
        y = PAD_TOP
        color = CATEGORY_COLOR[claim["decision_path"]]
        blocked = not claim["guardrail_approved"]

        if blocked:
            parts.append(
                f'<rect x="{x - 3}" y="{y - 3}" width="{TILE + 6}" height="{TILE + 6}" rx="8" '
                f'fill="none" stroke="{CRITICAL}" stroke-width="2"/>'
            )
        parts.append(f'<rect x="{x}" y="{y}" width="{TILE}" height="{TILE}" rx="5" fill="{color}"/>')
        if blocked:
            cx, cy = x + TILE + 2, y - 2
            parts.append(f'<circle cx="{cx}" cy="{cy}" r="7" fill="{CRITICAL}" stroke="{SURFACE}" stroke-width="1.5"/>')
            parts.append(
                f'<text x="{cx}" y="{cy + 3}" font-size="9" font-weight="700" fill="white" '
                f'text-anchor="middle">!</text>'
            )

        label = f"{i + 1:02d}"
        parts.append(
            f'<text x="{x + TILE / 2}" y="{y + TILE + 18}" font-size="11" fill="{INK_MUTED}" '
            f'text-anchor="middle">{label}</text>'
        )

    parts.append("</svg>")
    out_path.write_text("\n".join(parts) + "\n")


if __name__ == "__main__":
    render(REPORTS / "monitor_log.jsonl", REPORTS / "decision_stream_chart.svg")
    print("wrote", REPORTS / "decision_stream_chart.svg")
