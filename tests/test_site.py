"""Renders the sample course, the same course without the navigator, one numbered from zero, a small website and a small
book with coursebook.math: local, and checks them in a browser.

    pip install playwright && playwright install chromium
    python3 tests/test_site.py [GROUP ...]

The groups of checks (navigator, progress, layout and so on, see GROUPS) run side by side. Names on the command line choose some of them.
Behind a proxy set HTTPS_PROXY: the pages load MathJax from a CDN.

CB_CHANNEL=chrome uses an installed Chrome instead of the browser that playwright downloads. CB_SHOTS=folder keeps screenshots.
"""
import concurrent.futures
import functools
import hashlib
import http.server
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import Error as PlaywrightError, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SHOTS = os.environ.get("CB_SHOTS")
ONE, TWO, PARTS = "chapters/01-fitting-a-line/index.html", "chapters/02-weights-and-outliers/index.html", "chapters/03-components/index.html"
WIDTHS, THEMES = (1440, 1024, 390, 320), ("light", "dark")
# what the running head shows, with the slash and the dot that the stylesheet draws
HEAD = """() => { const drawn = (n, p) => { const c = getComputedStyle(n, p).content; return c === 'none' || c === 'normal' ? '' : c.slice(1, -1); };
  const read = n => n.nodeType === 3 ? n.textContent : getComputedStyle(n).display === 'none' ? '' : ' ' + drawn(n, '::before') + ' ' + [...n.childNodes].map(read).join('') + drawn(n, '::after') + ' ';
  return [...document.querySelectorAll('.cb-head > :is(a, span)')].map(n => read(n).replace(/\\s+/g, ' ').trim()).filter(Boolean).join(' | ') }"""
DOTS = "list => list.map(n => getComputedStyle(n, '::after').content)"
# the text that the button to the top lies on
UNDER = """() => { const b = document.querySelector('.cb-top').getBoundingClientRect(), found = [], walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT), range = document.createRange();
  for (let node; (node = walker.nextNode());) {
    if (!node.textContent.trim() || node.parentElement.closest('.cb-foot, .cb-nav, .cb-head, script, style') || !node.parentElement.checkVisibility({ visibilityProperty: true })) continue;
    range.selectNodeContents(node);
    const over = [...range.getClientRects()].filter(r => r.width > 1 && r.left < b.right && r.right > b.left && r.top < b.bottom && r.bottom > b.top);
    if (!over.length) continue;
    let from = b.left, to = b.right;  // what a box that scrolls sideways cuts off lies under nothing
    for (let box = node.parentElement; box; box = box.parentElement) if (getComputedStyle(box).overflowX !== 'visible') { const r = box.getBoundingClientRect(); from = Math.max(from, r.left); to = Math.min(to, r.right); }
    if (over.some(r => Math.max(r.left, from) < Math.min(r.right, to))) found.push(node.textContent.trim().slice(0, 40));
  }
  return found }"""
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
          - section: "2. Chapter two, with a title that takes more than one line"
            href: two/index.qmd
            contents:
              - text: "2.1 A numbered page"
                href: two/a.qmd
              - text: "3 ways to fit"
                href: two/b.qmd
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
  chapters: [index.qmd, chapters/one/index.qmd, chapters/two/index.qmd, chapters/three/index.qmd]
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
    # `import` makes Quarto's runtime load marked and highlight.js; of the three languages, highlight.js holds javascript
    # itself, fetches python when it is wanted, and arduino brings cpp with it
    "chapters/three/index": '# Three\n\n```{ojs}\n//| echo: false\nimport {twice} from "./double.js"\ntwice(21)\n```\n\n'
    "```{ojs}\n//| echo: false\nmd`\n~~~javascript\nconst a = 1\n~~~\n\n~~~python\nimport os\n~~~\n\n~~~arduino\nint a = 1;\n~~~\n`\n```\n",
}


def unbroken(value):  # WebKit ends what inner_text returns for some elements with a line break
    if isinstance(value, str):
        return value.removesuffix("\n")
    return type(value)(map(unbroken, value)) if isinstance(value, (list, tuple)) else value


def check(name, value, expected=True):
    value = unbroken(value)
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
        raise RuntimeError(result.stderr)  # sys.exit would only end the thread
    return result


def website(folder):
    target = folder / "web"
    for page in ("one/index", "one/a", "one/b", "two/index", "two/a", "two/b", "index"):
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
    (target / "chapters/three/double.js").write_text("export const twice = n => 2 * n;\n")
    shutil.copytree(ROOT / "_extensions", target / "_extensions")
    (target / "_quarto.yml").write_text(MATH_BOOK)
    quarto(target)
    pages = "".join(file.read_text() for file in (target / "_book").rglob("*.html"))
    check("math: local: no CDN and no polyfill in any page", ("cdn.jsdelivr.net" in pages, "polyfill" in pages), (False, False))


fetched, fetching = {}, threading.Lock()
KEPT = Path(tempfile.gettempdir()) / "coursebook-tests-cdn"


def download(url):
    """A file from a CDN, kept for the next run; its address names the version."""
    file = KEPT / hashlib.sha256(url.encode()).hexdigest()
    if not file.exists():
        KEPT.mkdir(exist_ok=True)
        for last in (False, False, True):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=8) as response:
                    part = file.with_suffix(f".{os.getpid()}")
                    part.write_bytes(response.headers.get_content_type().encode() + b"\n" + response.read())
                part.replace(file)
                break
            except OSError:
                if last:
                    raise
    kind, _, body = file.read_bytes().partition(b"\n")
    return kind.decode(), body


def once(route):
    """Every page has an empty cache, and still each file from a CDN is fetched one time."""
    url = route.request.url
    with fetching:  # not with route.fetch(), which would serve other requests of this thread while it holds the lock
        if url not in fetched:
            fetched[url] = download(url)
    kind, body = fetched[url]
    route.fulfill(content_type=kind, headers={"access-control-allow-origin": "*"}, body=body)


class Site:
    def __init__(self, browser, base, folder):
        self.browser, self.base, self.folder = browser, base, folder

    def open(self, address, width=1440, theme="light", script=None, **options):
        context = self.browser.new_context(viewport={"width": width, "height": 900}, color_scheme=theme, **options)
        context.route(re.compile(r"^https://cdn"), once)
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


def layout(theme, width):
    def run(site):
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
    run.__name__ = f"layout_{width}_{theme}"
    return run


def measure_of_text(site):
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


def reload(page):  # as a reader does: in Firefox Playwright's own reload is a new visit, not a reload
    with page.expect_navigation():
        page.evaluate("location.reload()")
    page.evaluate("document.fonts.ready")
    settle(page)


def offered(site, page):  # the link on the landing page after leaving the page that is open
    site.go(page, "on/_book/index.html")
    return page.locator(".cb-actions a").first.inner_text()


def wheel(page, by):  # a scroll by the reader, with the pointer on the text
    page.mouse.move(720, 450)
    page.mouse.wheel(0, by)
    page.wait_for_timeout(600)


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
    reload(page)
    check("mark survives a reload", (page.locator(".cb-nav-count").inner_text(), page.locator(".cb-nav-done").all_inner_texts(), page.locator(".cb-done").get_attribute("aria-pressed")), ("1 of 2 done", ["2\nWeights and outliers"], "true"))
    site.go(page, "on/_book/index.html")
    check("Continue link", (first.inner_text(), "02-weights-and-outliers/#sec-outlier" in first.evaluate("a => a.href")), ("Continue: Weights and outliers, One bad point", True))
    with page.expect_navigation():
        first.click()
    page.evaluate("document.fonts.ready")
    page.wait_for_timeout(1000)
    check("it leads to the section", page.locator(".cb-nav [aria-current=location]").all_inner_texts(), ["2.2\nOne bad point"])
    check("one key for the course", page.evaluate(KEY), ["coursebook:/on/_book/"])
    page.locator(".cb-done").click()
    check("mark can be taken back", page.locator(".cb-nav-count").inner_text(), "0 of 2 done")
    chapter, section = "Continue: Weights and outliers", "Continue: Weights and outliers, One bad point"

    def from_the_list(name):
        site.go(page, "on/_book/index.html")
        with page.expect_navigation():
            page.locator(".cb-nav-name", has_text=name).click()
        page.evaluate("document.fonts.ready")
        page.wait_for_timeout(600)

    site.go(page, "on/_book/" + TWO + "#sec-outlier")
    check("an address with a section stores it", offered(site, page), section)
    from_the_list("Weights and outliers")
    check("opening the same chapter at the top keeps the section", (page.evaluate("scrollY"), offered(site, page)), (0, section))
    from_the_list("Weights and outliers")
    wheel(page, 50)
    check("a move above the first section stores the chapter alone", offered(site, page), chapter)
    site.go(page, "on/_book/" + TWO + "#sec-outlier")
    check("an address with a section of the stored chapter stores it", offered(site, page), section)
    from_the_list("Fitting a line")
    check("another chapter is stored at once", offered(site, page), "Continue: Fitting a line")
    site.go(page, "on/_book/" + TWO + "#sec-outlier")
    wheel(page, -20000)
    check("back at the top the chapter is stored alone", offered(site, page), chapter)
    site.go(page, "zero/_book/index.html")
    check("another course on the same host starts empty", (page.locator(".cb-nav-count").inner_text(), first.inner_text()), ("0 of 2 done", "Start with the first chapter"))
    page.evaluate("localStorage.setItem('coursebook:/on/_book/', '[broken')")
    site.go(page, "on/_book/" + TWO)
    check("damaged record is ignored", page.locator(".cb-nav-count").inner_text(), "0 of 2 done")
    page.context.close()


def late_figures(site):
    section = "Continue: Weights and outliers, One bad point"
    # A block above the section that gets its height late, as an interactive figure does. The browser's own scroll
    # anchoring is off: it keeps the place in some cases only
    block = """addEventListener('DOMContentLoaded', () => { const block = Object.assign(document.createElement('div'), { id: 'late' });
        document.documentElement.style.overflowAnchor = 'none'; document.getElementById('sec-outlier')?.before(block); });"""
    grow = "document.getElementById('late')?.style.setProperty('height', '800px')"
    below = "document.getElementById('sec-outlier').getBoundingClientRect().top - parseFloat(getComputedStyle(document.documentElement).scrollPaddingTop)"
    address = "on/_book/" + TWO + "#sec-outlier"
    page = site.open(address, script=block + f"addEventListener('load', () => setTimeout(() => {grow}, 500));")
    page.wait_for_function("document.getElementById('late').offsetHeight === 800")
    settle(page)
    check("the section of an address stays at the upper edge while the page grows", abs(page.evaluate(below)) < 2)
    check("and it is the section stored", offered(site, page), section)
    page.context.close()

    page = site.open(address, script=block)
    wheel(page, 100)
    y = page.evaluate("scrollY")
    page.evaluate(grow)
    settle(page)
    check("nothing moves after the reader has", page.evaluate("scrollY"), y)
    page.context.close()

    page = site.open(address)
    reload(page)
    # where a browser can restore it: a little too high
    page.evaluate("document.getElementById('sec-outlier').scrollIntoView({ behavior: 'instant' }); scrollBy({ top: -30, behavior: 'instant' })")
    settle(page)
    check("a position restored a little high after a reload is not stored", offered(site, page), section)
    site.go(page, address)
    page.evaluate("""localStorage.setItem('coursebook:/on/_book/', JSON.stringify({ last: { page: 'chapters/01-fitting-a-line/index.html' } }));
        dispatchEvent(new PageTransitionEvent('pageshow', { persisted: true }))""")
    settle(page)
    check("a page shown again from the back/forward cache is stored again", offered(site, page), section)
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


def head_of(course, one, two, width):
    def run(site):
        for theme in THEMES:
            for address, number, name, left in ((ONE, one, "Fitting a line", "1 chapter left"), (TWO, two, "Weights and outliers", "last chapter")):
                page, at = site.open(f"{course}/_book/{address}", width, theme), f"{course} {number} {width} {theme}"
                phone = width < 600
                check(f"head of a chapter: {at}", page.evaluate(HEAD), f"{number}. {name}" if phone else f"Least Squares | / {number}. {name} | {left}")
                check(f"dot after the number of the title: {at}", page.locator("h1.title .chapter-number").evaluate_all(DOTS), ['"."'])
                check(f"nothing scrolls sideways: {at}", page.evaluate("document.documentElement.scrollWidth"), width)
                if width < 1200:
                    page.locator(".cb-head-open").click()
                top = page.locator(".cb-nav > :first-child")
                check(f"number left at the top of the panel on a phone: {at}", (page.locator(".cb-nav-left").is_visible(), top.inner_text() if phone else left), (phone, left))
                check(f"no dot in the chapter list: {at}", set(page.locator(".cb-nav .chapter-number").evaluate_all(DOTS)), {"none"})
                page.context.close()
        for address, head in (("index.html", "Least Squares"), ("roadmap.html", "Least Squares"), (PARTS, "Least Squares | Appendices" if width >= 992 else "Least Squares")):
            page = site.open(f"{course}/_book/{address}", width)
            check(f"a page that is no chapter keeps its head: {course} {address} {width}", (page.evaluate(HEAD), page.locator(".cb-nav-left").count()), (head, 0))
            page.context.close()
    run.__name__ = f"head_{course}_{width}"
    return run


def chapter_in_head(site):
    for width in (1440, 1200, 768, 390):
        page = site.open("on/_book/" + TWO, width)
        page.evaluate("document.querySelector('.cb-head-chapter').append(' and a title that goes on'.repeat(9))")
        check(f"a long title is cut and stays on one row: {width}", page.evaluate("""() => { const head = document.querySelector('.cb-head'), name = head.querySelector('.cb-head-chapter'), box = name.getBoundingClientRect();
            const others = [...head.querySelectorAll(':scope > :not(.cb-head-chapter)')].map(n => n.getBoundingClientRect()).filter(r => r.width);
            return [name.scrollWidth > name.clientWidth, getComputedStyle(name).textOverflow, head.scrollWidth <= head.clientWidth, box.height < 30, others.every(r => r.right <= box.left + 1 || r.left >= box.right - 1)] }"""), [True, "ellipsis", True, True, True])
        page.context.close()

    page = site.open("on/_book/" + TWO, 390)
    page.set_viewport_size({"width": 390, "height": 300})
    page.locator(".cb-head-open").click()
    check("the number left stays in view while the list is scrolled", page.evaluate("""() => { const nav = document.querySelector('.cb-nav'); nav.scrollTop = nav.scrollHeight;
        const panel = nav.getBoundingClientRect(), line = nav.querySelector('.cb-nav-left').getBoundingClientRect(); return [nav.scrollTop > 0, Math.abs(line.top - panel.top) < 1] }"""), [True, True])
    page.context.close()

    page = site.open("on/_book/" + TWO)
    check("cards: a dot after a chapter, none after an appendix", page.locator(".page-navigation .chapter-number").evaluate_all(DOTS), ['"."', "none"])
    check("the tab title has no dot", page.title(), "2\xa0 Weights and outliers \u2013 Least Squares")
    titles = [[entry["title"] for entry in page.request.get(f"{site.base}{course}/_book/search.json").json()] for course in ("on", "off")]
    check("the search index has the titles it had", titles[0], titles[1])
    site.go(page, "on/_book/roadmap.html")
    check("no dot on the road map", set(page.locator(".cb-ch-n").evaluate_all(DOTS)), {"none"})
    page.context.close()


def top_button(width):
    def run(site):
        for theme in THEMES if width in (1440, 768, 390) else THEMES[:1]:
            for address in (PARTS, TWO):
                page, at = site.open("on/_book/" + address, width, theme), f"{address.split('/')[1]} {width} {theme}"
                up = page.locator(".cb-top")
                bar = page.locator(".cb-steps").is_visible()
                check(f"no button at the top: {at}", up.is_visible(), False)
                page.evaluate("scrollTo(0, innerHeight)")
                settle(page)
                check(f"no button after one window height: {at}", up.is_visible(), False)
                arrow = page.locator(".cb-steps button").last
                before = arrow.bounding_box() if bar else None
                page.evaluate("scrollTo(0, innerHeight + 100)")
                settle(page)
                check(f"button further down: {at}", page.get_by_role("button", name="Back to top").is_visible())
                if bar:
                    check(f"the arrows of the bar stay where they were: {at}", arrow.bounding_box(), before)
                    check(f"button clear of the bar's controls: {at}", up.bounding_box()["x"] >= arrow.bounding_box()["x"] + arrow.bounding_box()["width"])
                box = up.bounding_box()
                check(f"button of 40 px or more at the bottom right: {at}", box["width"] >= 40 and box["height"] >= 40 and width - 20 <= box["x"] + box["width"] <= width and 880 <= box["y"] + box["height"] <= 900)
                check(f"hairline border and page background: {at}", up.evaluate("b => [getComputedStyle(b).borderTopWidth, getComputedStyle(b).backgroundColor === getComputedStyle(document.body).backgroundColor, b.textContent]"), ["1px", True, "\u2191"])
                end = page.evaluate("document.documentElement.scrollHeight - innerHeight")
                if width < 768:
                    check(f"a strip across the window lies under the button: {at}", page.evaluate("""() => { const foot = document.querySelector('.cb-foot'), r = foot.getBoundingClientRect();
                        return [r.left, r.width === innerWidth, getComputedStyle(foot).backgroundColor === getComputedStyle(document.body).backgroundColor] }"""), [0, True, True])
                else:
                    covered = []
                    for y in (*range(901, end, 450), *(end - short for short in (60, 40, 20) if end - short > 900)):  # the footer comes up last
                        page.evaluate(f"scrollTo(0, {y})")
                        page.wait_for_timeout(60)
                        covered += page.evaluate(UNDER)
                    check(f"the button lies on no text: {at}", covered, [])
                page.evaluate("scrollTo(0, document.documentElement.scrollHeight)")
                settle(page)
                if up.is_visible():
                    check(f"at the end of the page no text is under the button: {at}", page.evaluate(UNDER), [])
                    check(f"at the end of the page the footer is above the button: {at}", page.evaluate("document.querySelector('.nav-footer').getBoundingClientRect().bottom <= document.querySelector('.cb-foot').getBoundingClientRect().top + 1"))
                    page.evaluate("scrollBy(0, -200)")
                    settle(page)
                    check(f"button while scrolling up: {at}", up.is_visible())
                    up.click()
                    settle(page)
                    check(f"to the top, with the focus: {at}", page.evaluate("[scrollY, document.activeElement === document.querySelector('main')]"), [0, True])
                    check(f"and gone there: {at}", up.is_visible(), False)
                page.context.close()
    run.__name__ = f"top_button_{width}"
    return run


def to_the_top(site):
    page = site.open("on/_book/" + PARTS, 390, reduced_motion="reduce")
    page.evaluate("scrollTo(0, 3000)")
    settle(page)
    check("no animation with reduced motion", page.evaluate("document.querySelector('.cb-top').click(), scrollY"), 0)
    page.evaluate("scrollTo(0, 3000)")
    settle(page)
    page.locator(".cb-top").focus()
    page.keyboard.press("Enter")
    check("the button works from the keyboard", page.evaluate("[scrollY, document.activeElement.tagName]"), [0, "MAIN"])
    page.evaluate("scrollTo(0, 3000)")
    settle(page)
    page.emulate_media(media="print")
    check("no button in print", page.locator(".cb-top").is_visible(), False)
    page.context.close()


def without_option(site):
    for width in (1440, 390):
        page = site.open("off/_book/" + TWO, width)
        check(f"no navigator, {width}", page.locator(".cb-nav, .cb-head-open, .cb-done, .cb-steps, .cb-nav-count, .cb-contents details, .cb-navigator, .cb-top, .cb-head-chapter, .cb-head-left").count(), 0)
        check(f"no dot after a chapter number, {width}", set(page.locator(".chapter-number").evaluate_all(DOTS)), {"none"})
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
    head = ".cb-head > :is(a, span)"
    page = site.open("web/_site/one/a.html")
    check("website: title, chapter, page and number left in the head", page.evaluate(HEAD), "Small site | / Chapter one | / Page one/a | 1 chapter left")
    check("website: the chapter in the head is a link", page.locator(".cb-head-chapter").get_attribute("href").endswith("/one/"))
    check("website: the tab names the chapter", page.title(), "Page one/a, Chapter one \u2013 Small site")
    check("website: only the open chapter shows its pages", page.locator(".cb-nav-name:visible").all_inner_texts(),
          ["Page index", "First part", "Chapter one", "Page one/a", "Page one/b", "2\nChapter two, with a title that takes more than one line"])
    check("website: pages are counted as pages", page.locator(".cb-nav-count").inner_text(), "0 of 6 pages done")
    check("website: the card names the chapter", page.locator(".nav-page-next a").get_attribute("data-chapter"), "Chapter one")
    begun = page.locator(".cb-nav-name[data-done]")
    page.locator(".cb-done").click()
    check("website: a chapter that has been begun says how far", begun.evaluate_all("list => list.map(a => [a.innerText, a.dataset.done])"), [["Chapter one", "1 of 3"]])
    for address in ("one/", "one/b.html"):
        site.go(page, "web/_site/" + address)
        page.locator(".cb-done").click()
    check("website: a finished chapter has its tick", (begun.count(), page.locator(".cb-nav-done").all_inner_texts()), (0, ["Chapter one", "Page one/a", "Page one/b"]))

    site.go(page, "web/_site/two/a.html")
    check("website: the last chapter, a page with a number", (page.evaluate(HEAD), page.title()), ("Small site | / 2. Chapter two, with a title that takes more than one line | / 2.1 A numbered page | last chapter", "Page two/a \u2013 Small site"))
    check("website: typed numbers stand in a column", page.locator(".cb-nav-name:has(:is(.chapter-number, .header-section-number))").evaluate_all("list => list.map(a => [a.firstChild.textContent, getComputedStyle(a).display])"), [["2", "grid"], ["2.1", "grid"]])
    check("website: a title that begins with a figure is no number", page.locator(".cb-nav-name", has_text="3 ways to fit").inner_text(), "3 ways to fit")
    site.go(page, "web/_site/index.html")
    check("website: a page outside the sections keeps its head", page.locator(head).all_inner_texts(), ["Small site"])
    check("website: what the reader has left open is offered with its chapter", page.evaluate("JSON.parse(localStorage.getItem('coursebook:/web/_site/')).last.page"), "two/a.html")
    page.context.close()

    for width, theme in ((390, "light"), (320, "dark"), (1024, "light"), (1200, "dark")):
        page = site.open("web/_site/two/b.html", width, theme)
        if width < 600:
            check(f"website: on a phone the page, with the number of its chapter, {width}", page.evaluate(HEAD), "2/ 3 ways to fit")
        check(f"website: one-row head, nothing cut off, {width}", page.evaluate("""() => { const head = document.querySelector('.cb-head');
            return [document.documentElement.scrollWidth, head.scrollWidth <= head.clientWidth, head.getBoundingClientRect().height < 56] }"""), [width, True, True])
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
        for address, formulas in (("", 2), ("chapters/one/", 8), ("chapters/two/", 0), ("chapters/three/", 0)):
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
            if address == "chapters/three/":
                # the second cell: the first also holds a hidden, highlighted copy of its `import` line
                page.wait_for_function("document.querySelectorAll('[id^=ojs-cell-2] pre code:has([class^=hljs-])').length === 3")
                check(f"{name}: the {{ojs}} cells run", page.evaluate("[document.querySelectorAll('.callout-important, .observablehq--error').length, document.querySelector('[id^=ojs-cell-1-]').closest('.cell').innerText.trim()]"), [0, "42"])
            if address in ("chapters/one/", "chapters/two/") and width == 1440:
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

    paper = """() => [getComputedStyle(document.body).backgroundColor, getComputedStyle(document.querySelector('main div.sourceCode')).backgroundColor,
        [...new Set([...document.querySelectorAll('main pre.sourceCode code, main pre.sourceCode code *')].map(n => getComputedStyle(n).color))]]"""
    dark = "document.body.classList.contains('quarto-dark')"
    for system in THEMES:
        for pressed in (False, True):
            page = site.open("on/_book/" + PARTS, theme=system)
            at = f"system {system}{', after the theme button' if pressed else ''}"
            if pressed:
                page.locator(".quarto-color-scheme-toggle:visible").first.click()
                settle(page)
            before = page.evaluate(dark)
            page.emulate_media(media="print")
            settle(page)
            check(f"all code prints black on light grey, {at}", page.evaluate(paper), ["rgb(255, 255, 255)", "rgb(244, 244, 242)", ["rgb(0, 0, 0)"]])
            page.emulate_media(media="screen")
            settle(page)
            check(f"the theme is as before after printing, {at}", page.evaluate(dark), before)
            page.context.close()


# the long ones first
GROUPS = [progress, elements, late_figures, chapter_in_head, navigator, numbers, without_option, to_the_top, step_bar, local_math, websites, measure_of_text]
GROUPS += [layout(theme, width) for theme in THEMES for width in WIDTHS]
GROUPS += [top_button(width) for width in (1440, 1280, 1200, 992, 768, 390)]
GROUPS += [head_of(*course, width) for course in (("on", "1", "2"), ("zero", "00", "01")) for width in (1440, 768, 390)]


def sites(folder):
    """The sites that are checked, and settings that must stop the render; each is a job of its own."""
    wrong = (
        ("numbered", "needs {.unnumbered}", ("_quarto.yml", r"^  navigator: true\n", '  chapters-from: "00"\n')),
        ("cdn", "coursebook.math must be", ("_quarto.yml", r"^  navigator: true\n", "  math: cdn\n")),
        ("embed", "cannot be used with embed-resources", ("_quarto.yml", r"^  navigator: true\n((?s:.*))coursebook-html: default", "  math: local\n\\1coursebook-html: {embed-resources: true}")),
        ("word", "must be a number", ("_quarto.yml", r"^  navigator: true\n", "  chapters-from: zero\n")),
        ("argument", "unknown argument", ("index.qmd", "roadmap overview", "roadmap overviews")),
    )

    def refused(name, message, change):
        result = render(folder, name, change, ok=False)
        # Quarto writes the pages one by one, and 404.html is the last
        check(f"a wrong setting stops the render: {name}", (result.returncode != 0, message in result.stderr, (folder / name / "_book/404.html").exists()), (True, True, False))

    yield lambda: render(folder, "on")
    yield lambda: render(folder, "off", ("_quarto.yml", r"^  navigator: true\n", ""))
    yield lambda: render(folder, "zero", ("_quarto.yml", r"^  navigator: true\n", '  navigator: true\n  chapters-from: "00"\n'),
                         (ONE.replace("html", "qmd"), r"\{#sec-line\}", "{#sec-line .unnumbered}"), (TWO.replace("html", "qmd"), r"\{#sec-weights\}", "{#sec-weights .unnumbered}"))
    yield lambda: website(folder)
    yield lambda: math_book(folder)
    for case in wrong:
        yield functools.partial(refused, *case)


def main():
    unknown = set(sys.argv[1:]) - {group.__name__ for group in GROUPS}
    if unknown:
        sys.exit(f"no group {', '.join(sorted(unknown))}; there are: {' '.join(group.__name__ for group in GROUPS)}")
    jobs = max(2, min(8, os.cpu_count() or 2))
    proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
    with tempfile.TemporaryDirectory() as folder, concurrent.futures.ThreadPoolExecutor(jobs) as pool:
        folder = Path(folder)
        start = time.monotonic()
        for site in [pool.submit(site) for site in sites(folder)]:
            site.result()
        print(f"rendered in {time.monotonic() - start:.0f} s")

        class Handler(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *args):
                pass
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=folder))
        threading.Thread(target=server.serve_forever, daemon=True).start()

        def run(group):
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(channel=os.environ.get("CB_CHANNEL"), proxy={"server": proxy, "bypass": "127.0.0.1"} if proxy else None)
                began = time.monotonic()
                try:
                    group(Site(browser, f"http://127.0.0.1:{server.server_port}/", folder))
                except PlaywrightError as error:
                    check(f"{group.__name__} runs to its end", str(error).splitlines()[0])
                browser.close()
                print(f"{group.__name__}: {time.monotonic() - began:.0f} s")

        for done in [pool.submit(run, group) for group in GROUPS if not sys.argv[1:] or group.__name__ in sys.argv[1:]]:
            done.result()
        server.shutdown()
        print(f"all in {time.monotonic() - start:.0f} s")
    print(f"{len(failures)} failed: " + "; ".join(failures) if failures else "all passed")
    sys.exit(bool(failures))


if __name__ == "__main__":
    main()
