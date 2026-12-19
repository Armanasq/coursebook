# Changelog

## 2.0.0

The page is now set as a book page rather than a documentation site.

- Layout: a running head (course title, current part, road map, search, source, dark mode) replaces the docked chapter
  sidebar; the chapter's sections sit in the left margin on wide screens and as a list under the introduction below
  1200 px; the text column is 36 rem with a 14 rem note margin
- Type: Source Serif 4 for all text and interface; Source Sans 3 is removed. Chapter and section numbers are set before
  the title in the muted colour; the uppercase chapter label is gone
- Callouts: a coloured rule with icon and title, without box or tint
- Road map: moves to a page of its own. New project key `coursebook.roadmap` names it for the running head
- Removed: the reading-progress rule (`.cb-progress`) and the back-to-top button (`.cb-top`)

Moving a course to 2: add `roadmap.qmd` with the `{{< roadmap >}}` shortcode and the part notes, list it in
`book.chapters` after `index.qmd`, add `coursebook: roadmap: roadmap.qmd` to `_quarto.yml`, then set `version: "2"`.

## 1.1.0

- Update action: an optional `render` key in `.github/coursebook.yml` sets the command that checks a release before it is
  installed, for courses whose plain `quarto render` also builds formats CI cannot, such as PDF
- Update action: `publish-workflow` is required only in `commit` mode

## 1.0.0

First release.

- `coursebook-html` book format: light and dark themes, self-hosted Source Serif 4, Source Sans 3 and Source Code Pro
- Landing-page classes and the `roadmap` shortcode, which builds the road map and counts from `_quarto.yml`
- Book-wide IEEE numbering of citations in author order, with links and hover previews
- One lightbox gallery per page, with captions taken from the rendered figure
- Code blocks with a file-name bar, copy button, line numbers and annotations
- Reading-progress rule, back-to-top button and print styles
- Sample course *Least Squares*, a components appendix and a GitHub Pages workflow
- Update action and workflow: a course selects a release line in `.github/coursebook.yml`, and the release is verified,
  rendered and committed or proposed as a pull request
- Release workflow: a version raised on `main` is tagged, released and moves the major tag
- Quarto version pinned in `.github/coursebook.yml` and used by every workflow
