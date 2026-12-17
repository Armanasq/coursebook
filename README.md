# Coursebook

A Quarto book format for university-style courses: long chapters, numbered equations, figures, code, exercises and a
bibliography. The format is meant for reading and study. It avoids decoration: one serif text face, a single
blue accent, hairline rules, and numbering that readers can cite ("Equation 2.3", "Figure 1.1", "[4]").

The repository is the template and a sample course in one. The sample, *Least Squares*, uses every element the format
supports, and its appendix [The parts of a chapter](chapters/03-components/index.qmd) gives the markup for each one.

## What the format provides

| Area | Behaviour |
|---|---|
| Landing page | Display line, lede, action links, a row of facts and a road map generated from `_quarto.yml` |
| Navigation | Docked sidebar with parts and appendices, an "In this chapter" list, Previous/Next links, a reading-progress rule and a back-to-top button |
| Headings | Chapter label above the title; section numbers hang in the left margin on wide screens |
| Mathematics | MathJax, numbered display equations, cross-references with a preview on hover, horizontal scroll for wide equations on phones |
| Figures | Width fitted to the text column, one lightbox gallery per page, captions labelled "Figure N", white backgrounds kept in dark mode |
| Code | Syntax highlighting for light and dark, a file-name bar, a copy button, line numbers and numbered annotations |
| Citations | IEEE-style numbers assigned once for the whole book in author order, so a source has the same number in every chapter; citations link to the entry and preview it on hover |
| Notes | Callouts in five kinds, margin notes, footnotes shown in a popup |
| Links | Underlined in the accent colour; links that leave the site carry ↗ and open in a new tab |
| GitHub | Repository icon, Edit / View source / Report an issue links on every page, and a workflow that publishes to GitHub Pages |
| Typography | Source Serif 4, Source Sans 3 and Source Code Pro, served from the site itself, latin and latin-ext subsets |
| Print | Navigation and controls are removed; figures, tables, callouts and code are kept whole across page breaks |

## Start a new course

### From GitHub

1. Press **Use this template** on this repository and create the course repository.
2. In the new repository open **Settings → Pages** and set **Source** to **GitHub Actions**.
3. Edit `_quarto.yml`: `title`, `author`, `repo-url`, `site-url`, `page-footer` and the chapter list.
4. Replace the chapters under `chapters/`, the bibliography `references.bib` and the landing text in `index.qmd`.
5. Push to `main`. The workflow in `.github/workflows/publish.yml` renders the book and deploys it to
   `https://<user>.github.io/<repository>/`.

### From the command line

```bash
quarto use template Armanasq/coursebook
```

Quarto asks for a directory and copies the extension, the sample course and the configuration. It does not copy hidden
files, so the publishing workflow and `.gitignore` are missing. Copy them from this repository if the course will be published with GitHub Actions.

## Add the format to an existing course

Install the extension in the root of the book project:

```bash
quarto add Armanasq/coursebook
```

and change the output format in `_quarto.yml`:

```yaml
format:
  coursebook-html: default
```

Remove any `theme`, `css` or `include-after-body` the project sets for HTML, or the course will mix both
styles. Options under `coursebook-html` override the format's defaults, for example `toc-depth: 3` or `number-depth: 3`.
A PDF format can sit next to it unchanged.

To pin a release, and later to update:

```bash
quarto add Armanasq/coursebook@v1.0.0
```

```bash
quarto update extension Armanasq/coursebook
```

Commit `_extensions/` with the course. The extension is then part of the repository, and a later release changes the course only when it is updated.

## Writing a chapter

A chapter is a folder with an `index.qmd`, its figures and its data:

```
chapters/02-weights-and-outliers/
├── index.qmd
├── figures/outlier.svg
└── data/
```

The first heading is the chapter title and carries the label used to cite the chapter. The `description` field is the
line the road map shows under the title:

```markdown
---
description: "Weights from measurement noise, and the Huber loss solved by reweighting"
---

# Weights and outliers {#sec-weights}
```

Every element (callouts, margin notes, equations, annotated code, figure panels, tabsets, diagrams and interactive
figures) is shown with its markup in appendix A of the sample course.

### Landing page and road map

The landing block in `index.qmd` uses these classes: `.cb-landing`, `.cb-display`, `.cb-lede`, `.cb-actions` (a link
with `.cb-start` becomes the primary button) and `.cb-facts`.

The `roadmap` shortcode reads the parts, chapters and appendices from `_quarto.yml`:

| Shortcode | Output |
|---|---|
| `{{< roadmap >}}` | The road map: parts numbered I, II…, chapters with their descriptions, appendices lettered A, B… |
| `{{< roadmap chapters >}}` | The number of numbered chapters, appendices excluded |
| `{{< roadmap parts >}}` | The number of parts |

A one-line note for each part comes from the front matter of the page that holds the shortcode, keyed by the part title:

```yaml
roadmap:
  Fitting: "From a line through four points to a fit that ignores a bad one"
```

The shortcode stops the render with an error if a chapter file is missing or has no title. It never writes a road map with entries missing.

### Citations

Sources go in `references.bib` and are cited with `[@key]`. The format sets `nocite: "@*"`, so every entry in the
bibliography is numbered and listed on the References page. This gives each source one number for the
whole book. Keep the `.bib` file to the sources the course actually cites.

Numbering follows `numeric.csl`, the IEEE style sorted by author, then editor, then title.

### Figures

Images take the width of the text column and open in the page's gallery when clicked. Add `.nolightbox` to an image that
should not open, and `.column-page` or `.column-margin` to change where it sits. SVG figures keep a white background in dark mode
so that plots drawn for paper stay legible.

The sample figures are drawn by `tools/figures.py`, which needs only the Python standard library:

```bash
python3 tools/figures.py
```

## Preview and render

```bash
quarto preview
```

```bash
quarto render
```

The site is written to `_book/`. The sample course needs only Quarto: its code blocks are displayed rather than
executed, and the interactive figure runs in the reader's browser through Observable JS. A course that executes code
with `{python}` or `{r}` cells needs that language in the workflow; add the setup step before `quarto render`.

## Files

```
_extensions/coursebook/
├── _extension.yml          format options
├── coursebook-light.scss   colours, fonts and Bootstrap variables, light
├── coursebook-dark.scss    the same, dark
├── coursebook.css          layout and components
├── coursebook.html         progress rule, back-to-top, figure labels
├── coursebook.lua          puts every image of a page in one gallery
├── roadmap.lua             the roadmap shortcode
├── numeric.csl             citation style
├── fonts.css, fonts/       self-hosted fonts and their licence
_quarto.yml                 book configuration
index.qmd                   landing page and road map
chapters/                   one folder per chapter
references.bib, .qmd        bibliography and its page
404.qmd                     page for unknown addresses
tools/figures.py            draws the sample figures
.github/workflows/          render and deploy to GitHub Pages
```

## Notes

- Tested with Quarto 1.11. The extension declares `quarto-required: ">=1.7.0"`; releases from 1.7 to 1.10 have not been tested.
- `404.html` loads its styles from absolute paths under `site-url`. It works on the published site, and in a
  local preview only when the site is served from that same path.
- The hanging section numbers need a viewport of at least 1200 px; narrower screens show them inline.

## Licence

The extension and the sample course are released under the MIT licence (see `LICENSE`). Two files keep their own
licences: `numeric.csl` is derived from the IEEE style of the Citation Style Language project, CC BY-SA 3.0, and the fonts
in `_extensions/coursebook/fonts/` are by Adobe under the SIL Open Font License 1.1 (`fonts/OFL.txt`).
