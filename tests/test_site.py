"""Renders the sample course, the same course without the navigator, one numbered from zero, a small website and a small
book with coursebook.math: local, and checks them in a browser.

    pip install playwright && playwright install chromium
    python3 tests/test_site.py

CB_CHANNEL=chrome uses an installed Chrome instead of the browser that playwright downloads. CB_SHOTS=folder keeps screenshots.
"""
import functools
import http.server
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from playwright.sync_api import Error as PlaywrightError, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SHOTS = os.environ.get("CB_SHOTS")
ONE, TWO, PARTS = "chapters/01-fitting-a-line/index.html", "chapters/02-weights-and-outliers/index.html", "chapters/03-components/index.html"
WIDTHS, THEMES = (1440, 1024, 390, 320), ("light", "dark")
KEY = "Object.keys(localStorage).filter(k => k.startsWith('coursebook:'))"
failures = []

WEBSITE = """project: {type: website}
website:
  title: Small site
  page-navigation: true
  sidebar:
    style: docked
    contents:
      - index.qmd
      - section: "First part"
        contents:
          - section: "Chapter one"
            href: one/index.qmd
            contents: [one/a.qmd, one/b.qmd]
          - section: "Chapter two"
            href: two/index.qmd
            contents: [two/a.qmd]
coursebook: {navigator: true}
format: {coursebook-html: default}
"""
SAMPLES = """
```python
# a comment
x = "text" + str(12)
```

```
plain block
```

| Setting | One | Two | Three | Four | Five |
|---|---|---|---|---|---|
| step size | 0.1000000 | 0.2000000 | 0.3000000 | 0.4000000 | 0.5000000 |

| A first column that takes more than its share of the width | Two | Three |
|---|---|---|
| averyverylongword_withoutabreak | 0.200000000000000 | 0.300000000000000 |

```{mermaid}
flowchart LR
  A[Start] --> B[Choose a value] --> C[End]
  style C fill:#ffee00
```
"""
MATH_BOOK = """project: {type: book, output-dir: _book}
book:
  title: Small book
  chapters: [index.qmd, chapters/one/index.qmd, chapters/two/index.qmd]
coursebook: {math: local}
format:
  coursebook-html:
    include-in-header: {text: '<script>window.MathJax = {tex: {macros: {RR: "{\\mathbb{R}}"}}}</script>'}
"""
# fraktur, script, mhchem and cancel are each loaded by MathJax only when a page needs them
MATH_PAGES = {
    "index": "# Preface {.unnumbered}\n\nInline $a^2$ and a display\n\n$$\nb = \\int_0^1 x\\,dx\n$$\n\nSee @eq-wide.\n",
    "chapters/one/index": "# One\n\n$\\mathfrak{g}$, $\\mathscr{L}$, $\\RR$, $\\boldsymbol{\\beta}$, $\\cancel{x}$ and $\\ce{H2O}$.\n\n"
    "$$\ny = " + " + ".join(f"a_{{{n}}} x_{{{n}}}" for n in range(1, 15)) + "\n$$ {#eq-wide}\n\n$$\nE = m c^2\n$$ {#eq-short}\n\nSee @eq-short.\n",
    "chapters/two/index": "# Two\n\nA page without formulas, see @eq-short.\n",
}


def check(name, value, expected=True):
    ok = value == expected
    print("ok  " if ok else "FAIL", name, "" if ok else f"got {value!r}, expected {expected!r}")
    if not ok:
        failures.append(name)


def render(folder, name, *changes, ok=True):
    target = folder / name
    shutil.copytree(ROOT, target, ignore=shutil.ignore_patterns(".git", ".quarto", "_book", "tests"))
    for file, pattern, replacement in changes:
        text, count = re.subn(pattern, replacement, (target / file).read_text(), flags=re.M)
        assert count, f"{pattern} is not in {file}"
        (target / file).write_text(text)
    return quarto(target, ok)


def quarto(target, ok=True):
    result = subprocess.run(["quarto", "render"], cwd=target, capture_output=True, text=True)
    if ok and result.returncode:
        sys.exit(result.stderr)
    return result


def website(folder):
    target = folder / "web"
    for page in ("one/index", "one/a", "one/b", "two/index", "two/a", "index"):
        (target / page).parent.mkdir(parents=True, exist_ok=True)
        (target / f"{page}.qmd").write_text(f"---\ntitle: Page {page}\n---\n\n## One\n\nText\n\n## Two\n\n" + (SAMPLES if page == "one/a" else "Text\n"))
    shutil.copytree(ROOT / "_extensions", target / "_extensions")
    (target / "_quarto.yml").write_text(WEBSITE)
    quarto(target)


def math_book(folder):
    target = folder / "math"
    for page, text in MATH_PAGES.items():
        (target / page).parent.mkdir(parents=True, exist_ok=True)
        (target / f"{page}.qmd").write_text(text)
    shutil.copytree(ROOT / "_extensions", target / "_extensions")
    (target / "_quarto.yml").write_text(MATH_BOOK)
    quarto(target)
    pages = "".join(file.read_text() for file in (target / "_book").rglob("*.html"))
    check("math: local: no CDN and no polyfill in any page", ("cdn.jsdelivr.net" in pages, "polyfill" in pages), (False, False))


class Site:
    def __init__(self, browser, base, folder):
        self.browser, self.base, self.folder = browser, base, folder

    def open(self, address, width=1440, theme="light", script=None, **options):
        context = self.browser.new_context(viewport={"width": width, "height": 900}, color_scheme=theme, **options)
        if script:
            context.add_init_script(script)
        page = context.new_page()
        if not script:
            page.on("pageerror", lambda error: check(f"no script error on {address} at {width}", str(error), None))
        self.go(page, address)
        return page

    def go(self, page, address):
        page.goto(self.base + address.replace("index.html", ""))  # the form that Quarto gives every link; with index.html its section links load the page again
        page.evaluate("document.fonts.ready")
        page.wait_for_timeout(600)


def settle(page):
    page.wait_for_timeout(250)


def layout(site):
    for theme in THEMES:
        for width in WIDTHS:
            for address in ("index.html", "roadmap.html", TWO, PARTS):
                page, name = site.open("on/_book/" + address, width, theme), f"{address} {width} {theme}"
                check(f"nothing scrolls sideways: {name}", page.evaluate("document.documentElement.scrollWidth"), width)
                check(f"one-row head, all of it inside: {name}", page.evaluate("""() => { const head = document.querySelector('.cb-head'), box = head.getBoundingClientRect();
                    return head.scrollWidth <= head.clientWidth && box.height < 56 && [...head.querySelectorAll('a, button, span')].every(n => { const r = n.getBoundingClientRect(); return !r.width || (r.top >= 0 && r.bottom <= box.bottom && r.right <= innerWidth); }) }"""))
                check(f"navigator is a column from 1200 px only: {name}", page.locator(".cb-nav").is_visible(), width >= 1200)
                check(f"section list is folded below 1200 px: {name}", page.locator(".cb-contents summary").is_visible(), width < 1200 and address != "roadmap.html")
                page.evaluate("scrollTo(0, 900)")
                settle(page)
                check(f"head stays: {name}", page.evaluate("document.querySelector('.cb-head').getBoundingClientRect().top"), 0)
                if SHOTS:
                    page.evaluate("scrollTo(0, 0)")
                    settle(page)
                    page.screenshot(path=f"{SHOTS}/{address.split('/')[-2] if '/' in address else address[:-5]}-{width}-{theme}.png", full_page=True)
                page.context.close()
    for width, low, high in ((1440, 640, 660), (1200, 560, 660)):
        page = site.open("on/_book/" + PARTS, width)
        text, note = page.evaluate("[document.querySelector('main section p').getBoundingClientRect().width, document.querySelector('main .column-margin').getBoundingClientRect().left - document.querySelector('main section p').getBoundingClientRect().right]")
        check(f"text of {low} to {high} px at {width}, notes beside it", low <= text <= high and note > 0)
        page.context.close()


def navigator(site):
    page = site.open("on/_book/" + TWO)
    check("list", page.locator(".cb-nav-name").all_inner_texts(), ["Preface", "Road map", "Fitting", "1\nFitting a line", "2\nWeights and outliers", "Appendices", "A\nThe parts of a chapter", "References"])
    check("this page is marked", page.locator(".cb-nav [aria-current=page]").inner_text(), "2\nWeights and outliers")
    page.locator(".cb-nav-sections a", has_text="A loss that grows").click()
    settle(page)
    check("section is marked", page.locator(".cb-nav [aria-current=location]").all_inner_texts(), ["2.3\nA loss that grows more slowly"])
    check("heading is below the head", 50 < page.evaluate("document.querySelector('#a-loss-that-grows-more-slowly h2').getBoundingClientRect().top") < 160)
    page.evaluate("scrollTo(0, 0)")
    settle(page)
    check("no section is marked above the first", page.locator(".cb-nav [aria-current=location]").count(), 0)
    check("cards", page.locator(".page-navigation a").all_inner_texts(), ["1\xa0 Fitting a line", "A\xa0 The parts of a chapter"])
    check("cards are framed", page.locator(".page-navigation a").first.evaluate("a => getComputedStyle(a).borderTopWidth"), "1px")
    page.context.close()

    page = site.open("on/_book/" + PARTS + "#tables", 390)
    check("heading reached from another page is below the head", 50 < page.evaluate("document.querySelector('#tables h2').getBoundingClientRect().top") < 160)
    page.context.close()

    for width in (1024, 320):
        page = site.open("on/_book/" + TWO, width)
        button, nav = page.locator(".cb-head-open"), page.locator(".cb-nav")
        inside = "document.querySelector('.cb-nav').contains(document.activeElement)"
        on_button = "document.activeElement === document.querySelector('.cb-head-open')"
        button.focus()
        page.keyboard.press("Enter")
        check(f"panel opens with focus inside, {width}", (nav.is_visible(), page.evaluate(inside), button.get_attribute("aria-expanded")), (True, True, "true"))
        page.keyboard.press("Escape")
        check(f"Escape closes it and returns the focus, {width}", (nav.is_visible(), page.evaluate(on_button)), (False, True))
        if width == 1024:
            button.click()
            page.mouse.click(900, 600)
            check("click outside closes it and returns the focus", (nav.is_visible(), page.evaluate(on_button)), (False, True))
        button.click()
        page.locator(".cb-nav-sections a", has_text="Explore the fit").click()
        settle(page)
        check(f"choosing a link closes it, {width}", (nav.is_visible(), page.url.endswith("#explore-the-fit")), (False, True))
        page.context.close()


def step_bar(site):
    page = site.open("on/_book/" + PARTS, 390)
    check("the page is long enough for the bar", page.evaluate("document.querySelector('main').scrollHeight > 10000"))
    count = page.locator("main section.level2").count()
    say = lambda: page.locator(".cb-steps p").inner_text()
    page.evaluate("document.getElementById('cross-references').scrollIntoView()")
    settle(page)
    check("bar names the section", say(), f"Section 3 of {count}Cross-references")
    page.get_by_role("button", name="Next section").click()
    settle(page)
    check("next", say(), f"Section 4 of {count}Equations")
    page.get_by_role("button", name="Previous section").click()
    settle(page)
    check("previous", say(), f"Section 3 of {count}Cross-references")
    page.set_viewport_size({"width": 1440, "height": 900})
    check("no bar on wide screens", page.locator(".cb-steps").is_visible(), False)
    page.context.close()
    page = site.open("on/_book/" + TWO, 390)
    check("no bar on a short page", page.locator(".cb-steps").is_visible(), False)
    page.context.close()


def progress(site):
    page = site.open("on/_book/index.html")
    first = page.locator(".cb-actions a").first
    check("no Continue link for a new reader", first.inner_text(), "Start with the first chapter")
    site.go(page, "on/_book/" + PARTS)
    check("no button on an appendix", page.locator(".cb-done").count(), 0)
    site.go(page, "on/_book/" + TWO)
    check("nothing done", page.locator(".cb-nav-count").inner_text(), "0 of 2 done")
    page.locator(".cb-done").click()
    page.evaluate("document.getElementById('sec-outlier').scrollIntoView()")
    settle(page)
    page.reload()
    settle(page)
    check("mark survives a reload", (page.locator(".cb-nav-count").inner_text(), page.locator(".cb-nav-done").all_inner_texts(), page.locator(".cb-done").get_attribute("aria-pressed")), ("1 of 2 done", ["2\nWeights and outliers"], "true"))
    site.go(page, "on/_book/index.html")
    check("Continue link", (first.inner_text(), "02-weights-and-outliers/#sec-outlier" in first.evaluate("a => a.href")), ("Continue: Weights and outliers, One bad point", True))
    first.click()
    page.wait_for_timeout(1000)
    check("it leads to the section", page.locator(".cb-nav [aria-current=location]").inner_text(), "2.2\nOne bad point")
    check("one key for the course", page.evaluate(KEY), ["coursebook:/on/_book/"])
    page.locator(".cb-done").click()
    check("mark can be taken back", page.locator(".cb-nav-count").inner_text(), "0 of 2 done")
    site.go(page, "zero/_book/index.html")
    check("another course on the same host starts empty", (page.locator(".cb-nav-count").inner_text(), first.inner_text()), ("0 of 2 done", "Start with the first chapter"))
    page.evaluate("localStorage.setItem('coursebook:/on/_book/', '[broken')")
    site.go(page, "on/_book/" + TWO)
    check("damaged record is ignored", page.locator(".cb-nav-count").inner_text(), "0 of 2 done")
    page.context.close()

    # Quarto's own scripts raise errors here with or without Coursebook, so the check is that everything after the refusal still runs
    refused = "Object.defineProperty(window, 'localStorage', { get() { throw new DOMException('refused', 'SecurityError'); } })"
    page = site.open("on/_book/" + TWO, 390, script=refused)
    check("storage refused: no button, no count", (page.locator(".cb-done").count(), page.locator(".cb-nav-count").count()), (0, 0))
    page.locator(".cb-head-open").click()
    page.locator(".cb-nav-sections a").last.click()
    settle(page)
    check("storage refused: the navigator works", (page.locator(".cb-nav").is_visible(), page.locator(".cb-nav-sections [aria-current=location]").count()), (False, 1))
    page.context.close()


def without_option(site):
    for width in (1440, 390):
        page = site.open("off/_book/" + TWO, width)
        check(f"no navigator, {width}", page.locator(".cb-nav, .cb-head-open, .cb-done, .cb-steps, .cb-nav-count, .cb-contents details, .cb-navigator").count(), 0)
        check(f"section list as before, {width}", (page.locator("#TOC").is_visible(), page.locator(".cb-contents").is_visible()), (width == 1440, width == 390))
        check(f"nothing stored, {width}", page.evaluate(KEY), [])
        page.context.close()
    page = site.browser.new_context(java_script_enabled=False, viewport={"width": 1440, "height": 900}).new_page()
    page.goto(site.base + "on/_book/" + TWO)
    check("without scripts the text and the section list are there", (page.locator("#weighted-least-squares p").first.is_visible(), page.locator("#TOC").is_visible(), page.locator(".cb-head-title").is_visible()), (True, True, True))
    page.context.close()


def numbers(site):
    page = site.open("on/_book/index.html")
    check("overview", page.locator(".cb-overview .cb-part").evaluate_all("rows => rows.map(r => [...r.querySelectorAll('[class]')].map(n => n.textContent))"),
          [["Part I", "Fitting", "From a line through four points to a fit that ignores a bad one", "Chapters 1 to 2"]])
    check("overview links to the first chapter", page.locator(".cb-overview a").evaluate("a => a.href.replace('index.html', '')").endswith("chapters/01-fitting-a-line/"))
    visible = "['light', 'dark'].map(t => getComputedStyle(document.querySelector(`main .${t}-content`)).display !== 'none')"
    check("light figure", page.evaluate(visible), [True, False])
    page.context.close()
    page = site.open("on/_book/index.html", theme="dark")
    check("dark figure", page.evaluate(visible), [False, True])
    page.context.close()

    page = site.open("zero/_book/" + ONE)
    check("from zero: title", page.locator("h1.title").inner_text().split(), ["00", "Fitting", "a", "line"])
    check("from zero: navigator", page.locator(".cb-nav .chapter-number").all_inner_texts(), ["00", "01", "A"])
    check("from zero: card", page.locator(".nav-page-next .chapter-number").inner_text(), "01")
    site.go(page, "zero/_book/roadmap.html")
    check("from zero: road map", page.locator(".cb-ch-n").all_inner_texts()[:3], ["00", "01", "A"])
    site.go(page, "zero/_book/index.html")
    check("from zero: overview", page.locator(".cb-part-range").all_inner_texts(), ["Chapters 00 to 01"])
    page.context.close()


def websites(site):
    page = site.open("web/_site/one/a.html")
    check("website: title and part in the head", page.locator(".cb-head > :is(a, span)").all_inner_texts(), ["Small site", "First part"])
    check("website: only the open chapter shows its pages", page.locator(".cb-nav-name:visible").all_inner_texts(), ["Page index", "First part", "Chapter one", "Page one/a", "Page one/b", "Chapter two"])
    check("website: every page in a section counts", page.locator(".cb-nav-count").inner_text(), "0 of 5 done")
    check("website: the card names the chapter", page.locator(".nav-page-next a").get_attribute("data-chapter"), "Chapter one")
    page.context.close()


def local_math(site):
    outside, missing = [], []
    for width in (1440, 390):
        context = site.browser.new_context(viewport={"width": width, "height": 900})
        if width == 390:  # a reader who once chose the SVG renderer, which is not shipped
            context.add_init_script("localStorage.setItem('MathJax-Menu-Settings', JSON.stringify({renderer: 'SVG'}))")
        context.route("**/*", lambda route: route.continue_() if route.request.url.startswith(site.base) else route.abort())
        context.on("request", lambda request: None if request.url.startswith((site.base, "data:", "blob:")) else outside.append(request.url))
        context.on("response", lambda response: missing.append(response.url) if response.status >= 400 and not response.url.endswith("/favicon.ico") else None)
        page = context.new_page()
        page.on("pageerror", lambda error: check("math: local: no script error", str(error), None))
        for address, formulas in (("", 2), ("chapters/one/", 8), ("chapters/two/", 0)):
            site.go(page, "math/_book/" + address)
            name = f"math: local: {address or 'preface'} {width}"
            # speech is added by a worker that MathJax starts after the page is set
            page.wait_for_function("window.MathJax && MathJax.startup && document.querySelectorAll('mjx-container[has-speech]').length === document.querySelectorAll('span.math').length")
            check(f"{name}: every formula is set", page.evaluate("[document.querySelectorAll('span.math').length, document.querySelectorAll('span.math > mjx-container').length, document.querySelectorAll('mjx-merror, [data-mjx-error]').length]"), [formulas, formulas, 0])
            if address == "chapters/one/":
                check(f"{name}: equations are numbered", page.evaluate("[...document.querySelectorAll('mjx-container[display=true]')].map(n => /1\\.[12]/.exec(n.getAttribute('data-semantic-speech-none'))[0])"), ["1.1", "1.2"])
                if width == 390:
                    wide = page.locator("#eq-wide mjx-container")
                    check(f"{name}: a wide equation scrolls in its box", (page.evaluate("document.documentElement.scrollWidth"), wide.evaluate("n => { n.scrollLeft = 100; return n.scrollLeft > 0 }")), (390, True))
            if address and width == 1440:
                # on page two the preview comes from another page
                page.locator("main a.quarto-xref").hover()
                preview = page.locator(".tippy-content mjx-container")
                preview.wait_for()
                check(f"{name}: the preview holds the equation", preview.is_visible())
        context.close()
    check("math: local: no request to another host", outside, [])
    check("math: local: no file is missing", missing, [])

    page = site.browser.new_page()
    page.goto((site.folder / "math/_book/chapters/one/index.html").as_uri())
    page.wait_for_function("document.querySelectorAll('mjx-assistive-mml').length === 8")
    check("math: local: opened from disk, every formula is set", page.locator("span.math > mjx-container").count(), 8)
    page.close()


CONTRAST = """selector => { const light = c => { const v = c.match(/[\\d.]+/g).slice(0, 3).map(x => { x /= 255; return x <= .03928 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4; }); return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]; };
  const node = document.querySelector(selector); let back = node; while (/, 0\\)$|transparent/.test(getComputedStyle(back).backgroundColor)) back = back.parentElement;
  const a = light(getComputedStyle(node).color), b = light(getComputedStyle(back).backgroundColor); return (Math.max(a, b) + .05) / (Math.min(a, b) + .05); }"""


def elements(site):
    for theme in THEMES:
        page = site.open("web/_site/one/a.html", 390, theme)
        contrast = lambda selector: page.evaluate(CONTRAST, selector)
        check(f"plain block at 7:1, {theme}", contrast("main pre:not(.sourceCode) code") >= 7)
        code = min(contrast(f"main pre.sourceCode span.{kind}") for kind in ("st", "bu", "op"))
        check(f"comment at 4.5:1, {theme}", contrast("main pre.sourceCode span.co") >= 4.5)
        if theme == "dark":
            check("comment quieter than the code", contrast("main pre.sourceCode span.co") < contrast("main pre.sourceCode code > span"))
            check("comment quieter than every token", contrast("main pre.sourceCode span.co") < code)
        page.locator("svg .nodeLabel").first.wait_for()
        ink = page.evaluate("getComputedStyle(document.body).color")
        nodes = page.evaluate("[...document.querySelectorAll('svg .node')].map(n => [getComputedStyle(n.querySelector('rect')).fill, getComputedStyle(n.querySelector('.nodeLabel')).color, getComputedStyle(n.querySelector('.nodeLabel')).fontFamily.split(',')[0]])")
        font = '"Source Serif 4"'
        check(f"flowchart in page colours, {theme}", sorted(map(tuple, nodes))[0 if theme == "dark" else -1][:2], (page.evaluate("getComputedStyle(document.body).backgroundColor"), ink))
        check(f"flowchart in the page font, {theme}", {node[2] for node in nodes}, {font})
        check(f"filled box keeps its fill, {theme}", "rgb(255, 238, 0)" in [node[0] for node in nodes])
        check(f"labels fit their boxes, {theme}", page.evaluate("[...document.querySelectorAll('svg .node foreignObject')].every(f => f.firstElementChild.scrollWidth <= +f.getAttribute('width') + 1)"))
        page.context.close()

        page = site.open("on/_book/" + PARTS, 390, theme)
        output = "main .cell-output-stdout pre"
        check(f"printed output at 7:1, {theme}", page.evaluate(CONTRAST, output + " code") >= 7)
        check(f"printed output: rule, no fill, size of code, {theme}", page.evaluate(f"""() => {{ const a = getComputedStyle(document.querySelector('{output}')), c = getComputedStyle(document.querySelector('{output} code'));
            return [a.borderLeftWidth, a.backgroundColor, c.backgroundColor, c.fontSize === getComputedStyle(document.querySelector('main pre.sourceCode code')).fontSize] }}"""), ["2px", "rgba(0, 0, 0, 0)", "rgba(0, 0, 0, 0)", True])
        page.context.close()

    page = site.open("web/_site/one/a.html", 390)
    tables = page.locator("main table")
    tables.first.focus()
    before = tables.first.evaluate("t => [t.classList.contains('cb-more-left'), t.classList.contains('cb-more-right')]")
    for _ in range(3):
        page.keyboard.press("ArrowRight")
        page.wait_for_timeout(150)
    settle(page)
    moved, left, kept = tables.first.evaluate("t => [t.scrollLeft, t.classList.contains('cb-more-left'), Math.abs(t.rows[1].cells[0].getBoundingClientRect().left - t.getBoundingClientRect().left) < 1]")
    check("a wide table fades at the right, scrolls by keyboard, fades at the left and keeps its first column", (before, moved > 0, left, kept), ([False, True], True, True, True))
    check("a table with a wide first column does not keep it", tables.nth(1).evaluate("t => [t.classList.contains('cb-scrolls'), t.classList.contains('cb-keep-first')]"), [True, False])
    page.context.close()

    page = site.open("on/_book/" + PARTS, 390)
    check("code that scrolls can be reached", page.evaluate("[...document.querySelectorAll('main div.sourceCode, main pre')].filter(n => n.scrollWidth > n.clientWidth + 1 && getComputedStyle(n).overflowX !== 'visible').every(n => n.tabIndex === 0 && n.classList.contains('cb-more-right') && n.getAttribute('aria-label'))"))
    check("interactive figures are left alone", page.locator(".cb-interactive :is(.cb-scrolls, [aria-label*='scrolls'])").count(), 0)
    row = page.locator(".cb-rows tbody tr").first
    check("one block per row, a heading before each value", (row.locator("td").first.inner_text().split(), row.locator(".cb-row-name").count(), page.locator(".cb-rows thead").is_visible()), (["Loss", "squared"], 4, False))
    header = page.get_by_role("button", name="Solution")
    header.focus()
    for key, state in (("Enter", "true"), ("Space", "false")):
        page.keyboard.press(key)
        page.wait_for_timeout(600)
        check(f"folded callout, {key}", header.get_attribute("aria-expanded"), state)
    page.set_viewport_size({"width": 1440, "height": 900})
    check("a table again on a wide screen", (page.locator(".cb-rows thead").is_visible(), page.locator(".cb-row-name:visible").count()), (True, 0))
    page.context.close()

    page = site.open("on/_book/" + TWO, theme="dark")
    page.emulate_media(media="print", color_scheme="dark")
    check("print from the dark theme", page.evaluate("[getComputedStyle(document.body).backgroundColor, getComputedStyle(document.querySelector('main div.sourceCode')).backgroundColor, getComputedStyle(document.querySelector('main code.sourceCode span.kw, main code.sourceCode span.im')).color]"), ["rgb(255, 255, 255)", "rgb(244, 244, 242)", "rgb(0, 0, 0)"])
    site.go(page, "on/_book/" + PARTS)
    check("printed output wraps on paper instead of being cut", page.locator("main .cell-output > pre").evaluate("p => p.scrollWidth <= p.clientWidth"))
    check("print has no navigator", page.locator(".cb-nav, .cb-done, .cb-steps, .page-navigation").evaluate_all("list => list.filter(n => n.getClientRects().length).length"), 0)
    page.context.close()


def main():
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        render(folder, "on")
        render(folder, "off", ("_quarto.yml", r"^  navigator: true\n", ""))
        render(folder, "zero", ("_quarto.yml", r"^  navigator: true\n", '  navigator: true\n  chapters-from: "00"\n'),
               (ONE.replace("html", "qmd"), r"\{#sec-line\}", "{#sec-line .unnumbered}"), (TWO.replace("html", "qmd"), r"\{#sec-weights\}", "{#sec-weights .unnumbered}"))
        website(folder)
        math_book(folder)
        for name, message, change in (
            ("numbered", "needs {.unnumbered}", ("_quarto.yml", r"^  navigator: true\n", '  chapters-from: "00"\n')),
            ("cdn", "coursebook.math must be", ("_quarto.yml", r"^  navigator: true\n", "  math: cdn\n")),
            ("embed", "cannot be used with embed-resources", ("_quarto.yml", r"^  navigator: true\n((?s:.*))coursebook-html: default", "  math: local\n\\1coursebook-html: {embed-resources: true}")),
            ("word", "must be a number", ("_quarto.yml", r"^  navigator: true\n", "  chapters-from: zero\n")),
            ("argument", "unknown argument", ("index.qmd", "roadmap overview", "roadmap overviews")),
        ):
            result = render(folder, name, change, ok=False)
            # Quarto writes the pages one by one, and 404.html is the last
            check(f"a wrong setting stops the render: {name}", (result.returncode != 0, message in result.stderr, (folder / name / "_book/404.html").exists()), (True, True, False))

        class Handler(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *args):
                pass
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=folder))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel=os.environ.get("CB_CHANNEL"))
            site = Site(browser, f"http://127.0.0.1:{server.server_port}/", folder)
            for run in (local_math, navigator, step_bar, progress, without_option, numbers, websites, elements, layout):
                try:
                    run(site)
                except PlaywrightError as error:
                    check(f"{run.__name__} runs to its end", str(error).splitlines()[0])
            browser.close()
        server.shutdown()
    print(f"{len(failures)} failed" if failures else "all passed")
    sys.exit(bool(failures))


if __name__ == "__main__":
    main()
