# Changelog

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
