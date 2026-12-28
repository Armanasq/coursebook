# Coursebook

A Quarto book format for university-style courses: long chapters, numbered equations, figures, code, exercises and a
bibliography. The format is meant for reading and study. It is set like a printed textbook rather than a documentation site: one serif face for
text and interface, a running head instead of an application bar, the chapter's own sections in the left margin, notes and
citations in the right margin, hairline rules, a single blue accent for links, and numbering that readers can cite
("Equation 2.3", "Figure 1.1", "[4]").

The repository is the template and a sample course in one. The sample, *Least Squares*, uses every element the format
supports, and its appendix [The parts of a chapter](chapters/03-components/index.qmd) gives the markup for each one.

## What the format provides

| Area | Behaviour |
|---|---|
| Landing page | Display line, lede, action links and a row of facts |
| Road map | A page of its own, generated from `_quarto.yml`: parts, chapters with their descriptions, appendices |
| Page layout | Three columns on wide screens (sections 10 rem, text 36 rem, notes 14 rem); text and notes from 992 px; one column on phones with notes under their paragraph |
| Navigation | A running head with the course title, the current part, the road map, search, source and dark mode; the chapter's sections in the left margin, or as a list under the introduction on narrow screens; Previous/Next at the foot |
| Headings | Chapter and section numbers set before the title in the muted colour |
| Mathematics | MathJax, numbered display equations, cross-references with a preview on hover, horizontal scroll for wide equations on phones |
| Figures | Width fitted to the text column, one lightbox gallery per page, captions labelled "Figure N", white backgrounds kept in dark mode |
| Code | Syntax highlighting for light and dark, a file-name bar, a copy button, line numbers and numbered annotations |
| Citations | IEEE-style numbers assigned once for the whole book in author order, so a source has the same number in every chapter; citations link to the entry and preview it on hover |
| Notes | Callouts in five kinds, set as a coloured rule with a title and no box; margin notes; footnotes shown in a popup |
| Links | Underlined in the accent colour; links that leave the site carry ↗ and open in a new tab |
| GitHub | A Source link (and PDF, EPUB or other downloads, named by file type) in the running head, Edit / View source / Report an issue links on every page, a workflow that publishes to GitHub Pages, and one that keeps the course on the release it selects |
| Typography | Source Serif 4 for everything but code, Source Code Pro for code, served from the site itself, latin and latin-ext subsets |
| Print | Navigation and controls are removed; figures, tables, callouts and code are kept whole across page breaks |

## Start a new course

### From GitHub

1. Press **Use this template** on this repository and create the course repository.
2. In the new repository open **Settings → Pages** and set **Source** to **GitHub Actions**. Under **Settings → Actions →
   General**, give workflows read and write permission and allow them to create pull requests, which the updater needs.
3. Edit `_quarto.yml`: `title`, `author`, `repo-url`, `site-url`, `page-footer` and the chapter list.
4. Replace the chapters under `chapters/`, the bibliography `references.bib` and the landing text in `index.qmd`.
5. Push to `main`. The workflow in `.github/workflows/publish.yml` renders the book and deploys it to
   `https://<user>.github.io/<repository>/`.

### From the command line

```bash
quarto use template Armanasq/coursebook
```

Quarto asks for a directory and copies the extension, the sample course and the configuration. It does not copy hidden
files, so `.github/` (publishing, updates and the version file) and `.gitignore` are missing. Copy them from this repository
if the course will be published and updated with GitHub Actions.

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

To keep the course on the current release automatically, copy `.github/coursebook.yml` and
`.github/workflows/update.yml` from this repository into the course (see [Updates](#updates)). Commit `_extensions/`
with the course in either case.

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
with `.cb-start` is set as the primary link) and `.cb-facts`.

The road map is a page of its own, `roadmap.qmd`, listed in `book.chapters` after `index.qmd`. The running head links to
it when `_quarto.yml` names it:

```yaml
coursebook:
  roadmap: roadmap.qmd
```

The render stops with an error if the named file does not exist. Without the key the running head has no road-map link.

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

### Interactive figures

A figure with its own controls takes `.cb-interactive` (the frame), `.cb-controls` (a wrapping row of buttons and
sliders) and `.cb-panels` (side by side, stacked when the column is narrow). Appendix A of the sample course shows the
markup with a working example.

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
├── coursebook.html         places search and tools in the running head, section list, figure labels, maths in search results
├── coursebook.lua          running head; puts every image of a page in one gallery
├── roadmap.lua             the roadmap shortcode
├── numeric.csl             citation style
├── fonts.css, fonts/       self-hosted fonts and their licence
_quarto.yml                 book configuration
index.qmd                   landing page
roadmap.qmd                 road map
chapters/                   one folder per chapter
references.bib, .qmd        bibliography and its page
404.qmd                     page for unknown addresses
tools/figures.py            draws the sample figures
.github/coursebook.yml      release and Quarto version the course uses
.github/actions/update/     the updater: selects, verifies and installs a release
.github/workflows/          publish, update, and release (template only)
```

## Updates

A course keeps its own copy of the format in `_extensions/coursebook`, committed with the course. A release of
Coursebook reaches a course only through a commit in that course's repository, so every published version of the course
can be rebuilt exactly. The site never loads the format from elsewhere at run time.

### Choosing the version

Each course selects its release in `.github/coursebook.yml`:

```yaml
source: "https://github.com/Armanasq/coursebook"
version: "2"
quarto: "1.11.9"
mode: "pull-request"
```

| Key | Meaning |
|---|---|
| `version` | `"1"` follows every 1.x.y release; `"1.2"` takes fixes to 1.2 only; `"1.2.3"` stays on that release. The newest release matching the prefix is installed, so a lower value is a downgrade |
| `quarto` | The Quarto release used to render, both by the updater and by the publishing workflow |
| `mode` | `pull-request` opens a pull request with the change log for review; `commit` commits to `main` and publishes at once |
| `source` | The repository the releases come from |
| `render` | Optional. The command that renders the course to check a release, `quarto render` unless set; for example `quarto render --profile coursebook --to coursebook-html` for a course that also builds a PDF |

Every key except `render` is required. An unknown key, a malformed version or an unknown mode stops the update with an error.

### What the update workflow does

`.github/workflows/update.yml` runs every Monday, when it is started by hand, and on every push that changes
`.github/coursebook.yml`. Changing `version` and pushing is therefore enough to move a course to another release. The workflow then:

1. lists the release tags of `source` and selects the newest one matching `version`;
2. stops if that release is already installed;
3. compares `_extensions/coursebook` with the release it claims to be, and stops if any file was edited, added or removed;
4. replaces `_extensions/coursebook` with the selected release and runs the `render` command with the pinned Quarto;
5. if the render succeeds, commits and starts `publish.yml`, or opens a pull request titled, for example,
   "Update Coursebook 1.2.0 → 1.3.0" with the change-log entries in between. An open update pull request for an older release is closed.

Only `_extensions/coursebook` is changed. Chapters, `_quarto.yml` and course styles are never touched, and a failed render
leaves the repository as it was.

For the workflow to work, open the course repository's **Settings → Actions → General**:

- under **Workflow permissions**, allow **Read and write permissions**;
- for `pull-request` mode, also tick **Allow GitHub Actions to create and approve pull requests**.

`commit` mode cannot push to a protected `main` branch; use `pull-request` mode there. GitHub disables scheduled
workflows in a public repository after 60 days without activity. A course left that long then stops checking on Mondays,
but a push to `.github/coursebook.yml` or a manual run still updates it.

### What a version number promises

| Release | May change | Course action needed |
|---|---|---|
| Patch, 1.2.**3** | Fixes to the rendering of existing elements | None |
| Minor, 1.**3**.0 | New elements and options, refinements of spacing, colour and type | None |
| Major, **2**.0.0 | Renamed or removed classes, shortcode arguments or front-matter keys; changed defaults; a newer minimum Quarto | Read the change log; the course follows only after `version` is set to `"2"` |

The public interface covered by this promise is the format name `coursebook-html`, the `.cb-*` classes, the
`--cb-*` custom properties, the `roadmap` shortcode and its arguments, the `roadmap` and `description` front-matter keys,
the `coursebook.roadmap` project key, and the options set in `_extension.yml`. Anything else, such as the exact markup Quarto generates, is not covered.

### Adapting the look without editing the format

Files in `_extensions/coursebook` must stay as released, or the next update stops. A course changes its look in a
stylesheet of its own, which Quarto loads after the format's:

```yaml
format:
  coursebook-html:
    css: course.css
```

```css
body.quarto-light { --cb-accent: #7a2e2e; }
body.quarto-dark { --cb-accent: #d99a9a; }
```

A change that every course would want belongs in Coursebook itself, as a new release.

### Releasing a new version

In this repository, a pull request that changes `_extensions/` or `.github/actions/` must raise `version` in
`_extensions/coursebook/_extension.yml` and add a matching `## X.Y.Z` section to `CHANGELOG.md`. The release workflow
checks both. When the pull request is merged into `main`, the workflow renders the sample course, tags `vX.Y.Z`,
creates a GitHub release from the change-log section and moves the major tag `vX`. The courses' update workflows pick the release up on their next run.
These release steps run only in `Armanasq/coursebook`, and the update workflow runs everywhere else, so a course created from the template keeps the updater and never releases.
The workflow can also be started by hand from the Actions tab, which tags the current version of `main` if it has no tag yet.

## Notes

- Tested with Quarto 1.11. The extension declares `quarto-required: ">=1.7.0"`; releases from 1.7 to 1.10 have not been tested.
- `404.html` loads its styles from absolute paths under `site-url`. It works on the published site, and in a
  local preview only when the site is served from that same path.
- The hanging section numbers need a viewport of at least 1200 px; narrower screens show them inline.

## Licence

The extension and the sample course are released under the MIT licence (see `LICENSE`). Two files keep their own
licences: `numeric.csl` is derived from the IEEE style of the Citation Style Language project, CC BY-SA 3.0, and the fonts
in `_extensions/coursebook/fonts/` are by Adobe under the SIL Open Font License 1.1 (`fonts/OFL.txt`).
