import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INK, MUTE, GRID, BLUE, ORANGE = "#1b1b1a", "#5f5e5a", "#e6e4de", "#1c4f80", "#b0601a"
FONT = "Source Serif 4, Georgia, serif"
CLEAN = [(0, 1.2), (1, 1.8), (2, 3.1), (3, 4.0), (4, 4.9), (5, 6.1)]
OUTLIER = (2.5, 9.0)


def fit(points, weights=None):
    weights = weights or [1.0] * len(points)
    total = sum(weights)
    x_mean = sum(w * x for w, (x, _) in zip(weights, points)) / total
    y_mean = sum(w * y for w, (_, y) in zip(weights, points)) / total
    slope = sum(w * (x - x_mean) * (y - y_mean) for w, (x, y) in zip(weights, points)) / sum(w * (x - x_mean) ** 2 for w, (x, _) in zip(weights, points))
    return y_mean - slope * x_mean, slope


def huber(points, k, tolerance=1e-13, iterations=500):
    weights = [1.0] * len(points)
    for _ in range(iterations):
        a, b = fit(points, weights)
        updated = [1.0 if abs(y - a - b * x) <= k else k / abs(y - a - b * x) for x, y in points]
        if max(abs(u - v) for u, v in zip(weights, updated)) < tolerance:
            return a, b, updated
        weights = updated
    raise RuntimeError("IRLS did not converge")


class Plot:
    def __init__(self, xlim, ylim, width=640, height=420, xlabel="x", ylabel="y", ystep=2):
        self.xlim, self.ylim, self.width, self.height, self.ystep = xlim, ylim, width, height, ystep
        self.left, self.right, self.top, self.bottom = 62, 20, 20, 52
        self.parts = [f'<rect width="{width}" height="{height}" fill="#ffffff"/>']
        self.axes(xlabel, ylabel)

    def px(self, x):
        return self.left + (x - self.xlim[0]) / (self.xlim[1] - self.xlim[0]) * (self.width - self.left - self.right)

    def py(self, y):
        return self.height - self.bottom - (y - self.ylim[0]) / (self.ylim[1] - self.ylim[0]) * (self.height - self.top - self.bottom)

    def text(self, x, y, value, anchor="middle", size=14, color=MUTE, extra=""):
        self.parts.append(f'<text x="{x:.1f}" y="{y:.1f}" font-family="{FONT}" font-size="{size}" fill="{color}" text-anchor="{anchor}" {extra}>{value}</text>')

    def axes(self, xlabel, ylabel):
        x0, x1, y0, y1 = self.px(self.xlim[0]), self.px(self.xlim[1]), self.py(self.ylim[0]), self.py(self.ylim[1])
        for tick in range(math.ceil(self.xlim[0]), math.floor(self.xlim[1]) + 1):
            self.parts.append(f'<line x1="{self.px(tick):.1f}" y1="{y0:.1f}" x2="{self.px(tick):.1f}" y2="{y1:.1f}" stroke="{GRID}"/>')
            self.text(self.px(tick), y0 + 20, tick)
        for tick in range(math.ceil(self.ylim[0]), math.floor(self.ylim[1]) + 1, self.ystep):
            self.parts.append(f'<line x1="{x0:.1f}" y1="{self.py(tick):.1f}" x2="{x1:.1f}" y2="{self.py(tick):.1f}" stroke="{GRID}"/>')
            self.text(x0 - 10, self.py(tick) + 5, tick, anchor="end")
        self.parts.append(f'<path d="M{x0:.1f},{y1:.1f} V{y0:.1f} H{x1:.1f}" fill="none" stroke="{INK}" stroke-width="1.2"/>')
        self.text((x0 + x1) / 2, self.height - 10, xlabel, size=15, color=INK, extra='font-style="italic"')
        self.text(18, (y0 + y1) / 2, ylabel, size=15, color=INK, extra=f'font-style="italic" transform="rotate(-90 18 {(y0 + y1) / 2:.1f})"')

    def line(self, a, b, color, dash="", width=2.2):
        x0, x1 = self.xlim
        style = f' stroke-dasharray="{dash}"' if dash else ""
        self.parts.append(f'<line x1="{self.px(x0):.1f}" y1="{self.py(a + b * x0):.1f}" x2="{self.px(x1):.1f}" y2="{self.py(a + b * x1):.1f}" stroke="{color}" stroke-width="{width}"{style}/>')

    def segment(self, x, y0, y1, color=MUTE):
        self.parts.append(f'<line x1="{self.px(x):.1f}" y1="{self.py(y0):.1f}" x2="{self.px(x):.1f}" y2="{self.py(y1):.1f}" stroke="{color}" stroke-width="1.4" stroke-dasharray="3 3"/>')

    def point(self, x, y, color=INK, hollow=False):
        fill = "#ffffff" if hollow else color
        self.parts.append(f'<circle cx="{self.px(x):.1f}" cy="{self.py(y):.1f}" r="5" fill="{fill}" stroke="{color}" stroke-width="1.6"/>')

    def legend(self, entries, x, y):
        for i, (label, color, dash) in enumerate(entries):
            row = y + i * 22
            style = f' stroke-dasharray="{dash}"' if dash else ""
            self.parts.append(f'<line x1="{x}" y1="{row - 5}" x2="{x + 26}" y2="{row - 5}" stroke="{color}" stroke-width="2.2"{style}/>')
            self.text(x + 34, row, label, anchor="start", color=INK)

    def save(self, path, title):
        path.parent.mkdir(parents=True, exist_ok=True)
        body = "\n".join(self.parts)
        path.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.width} {self.height}" width="{self.width}" height="{self.height}" role="img" aria-label="{title}">\n<title>{title}</title>\n{body}\n</svg>\n')


def chapter_one():
    points = [(0, 1), (1, 3), (2, 4), (3, 4)]
    a, b = fit(points)
    plot = Plot((-0.4, 3.4), (0, 6), width=360, height=300)
    plot.line(a, b, BLUE)
    for x, y in points:
        plot.segment(x, y, a + b * x)
        plot.point(x, y)
    plot.save(ROOT / "chapters/01-fitting-a-line/figures/fit.svg", "Four points and the least-squares line y = 1.5 + x")
    plot = Plot((-0.4, 3.4), (-1, 1), width=360, height=300, ylabel="residual", ystep=1)
    plot.parts.append(f'<line x1="{plot.px(-0.4):.1f}" y1="{plot.py(0):.1f}" x2="{plot.px(3.4):.1f}" y2="{plot.py(0):.1f}" stroke="{INK}" stroke-width="1"/>')
    for x, y in points:
        plot.segment(x, 0, y - a - b * x, INK)
        plot.point(x, y - a - b * x)
    plot.save(ROOT / "chapters/01-fitting-a-line/figures/residuals.svg", "Residuals of the four points: -0.5, 0.5, 0.5, -0.5")


DARK = {"#ffffff": "#161616", INK: "#e4e2dd", MUTE: "#9d9a94", GRID: "#333333", BLUE: "#8eb7e0", ORANGE: "#d79458"}


def landing():
    a, b, _ = huber(CLEAN + [OUTLIER], 1.0)
    plot = Plot((-0.4, 5.4), (0, 10), height=280)
    plot.line(a, b, BLUE)
    for x, y in CLEAN:
        plot.point(x, y)
    plot.point(*OUTLIER, color=ORANGE, hollow=True)
    light, dark = ROOT / "figures/landing-light.svg", ROOT / "figures/landing-dark.svg"
    plot.save(light, "Six points near a line, one far from it, and the Huber fit that stays with the six")
    dark.write_text(re.sub("|".join(DARK), lambda match: DARK[match[0]], light.read_text()))


def chapter_two():
    points = CLEAN + [OUTLIER]
    clean, ordinary, robust = fit(CLEAN), fit(points), huber(points, 1.0)
    plot = Plot((-0.4, 5.4), (0, 10))
    plot.line(*clean, MUTE, dash="6 5", width=1.6)
    plot.line(*ordinary, ORANGE)
    plot.line(robust[0], robust[1], BLUE)
    for x, y in CLEAN:
        plot.point(x, y)
    plot.point(*OUTLIER, color=ORANGE, hollow=True)
    plot.legend([("without the outlier", MUTE, "6 5"), ("least squares", ORANGE, ""), ("Huber, k = 1", BLUE, "")], plot.px(-0.4) + 16, plot.top + 22)
    plot.save(ROOT / "chapters/02-weights-and-outliers/figures/outlier.svg", "One outlier shifts the least-squares line; the Huber fit stays close to the clean one")
    return clean, ordinary, robust


if __name__ == "__main__":
    landing()
    chapter_one()
    clean, ordinary, robust = chapter_two()
    print(f"clean a={clean[0]:.4f} b={clean[1]:.4f}; least squares a={ordinary[0]:.4f} b={ordinary[1]:.4f}; huber a={robust[0]:.4f} b={robust[1]:.4f} outlier weight={robust[2][-1]:.4f}")
