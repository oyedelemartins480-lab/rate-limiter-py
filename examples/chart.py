"""Draw assets/comparison.svg from the scenario, with no plotting library."""
from pathlib import Path

from scenario import run

W, LEFT, ROW, T0, T1 = 980, 170, 64, 8.5, 27
x = lambda t: LEFT + (t - T0) / (T1 - T0) * (W - LEFT - 30)

out = []
rows = list(run())
height = ROW * len(rows) + 90
for i, (name, results) in enumerate(rows):
    y = 60 + i * ROW
    out.append(f'<text x="24" y="{y + 6}" font-size="17" font-weight="600" fill="#1f2937">{name}</text>'
               f'<line x1="{LEFT}" x2="{W - 30}" y1="{y}" y2="{y}" stroke="#e2e5ea"/>')
    for t, ok in results:
        out.append(f'<circle cx="{x(t):.1f}" cy="{y}" r="7" fill="#2563eb"/>' if ok else
                   f'<path d="M{x(t) - 5:.1f} {y - 5}l10 10m0-10l-10 10" stroke="#dc2626" stroke-width="2.5" stroke-linecap="round"/>')
base = 60 + ROW * len(rows) - 14
for t in range(10, 28, 5):
    out.append(f'<text x="{x(t):.1f}" y="{base}" font-size="14" fill="#6b7280" text-anchor="middle">{t}s</text>')
out.append(f'<line x1="{x(10):.1f}" x2="{x(10):.1f}" y1="30" y2="{base - 20}" stroke="#9ca3af" stroke-dasharray="4 4"/>'
           f'<circle cx="{LEFT + 8}" cy="{base + 24}" r="6" fill="#2563eb"/><text x="{LEFT + 22}" y="{base + 29}" font-size="14" fill="#4b5563">allowed</text>'
           f'<path d="M{LEFT + 100} {base + 19}l10 10m0-10l-10 10" stroke="#dc2626" stroke-width="2.5"/><text x="{LEFT + 120}" y="{base + 29}" font-size="14" fill="#4b5563">refused</text>')
svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {height}" font-family="Segoe UI,Helvetica,Arial,sans-serif" role="img" '
       f'aria-label="The same requests through four limiters"><rect width="{W}" height="{height}" rx="14" fill="#fbfbfa"/>{"".join(out)}</svg>\n')
Path(__file__).parent.parent.joinpath("assets/comparison.svg").write_text(svg, encoding="utf-8")
