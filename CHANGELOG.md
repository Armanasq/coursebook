# Changelog

## 2.5.0

These change only websites with `coursebook.navigator: true` in which a chapter is a sidebar section with pages of its own.
Books do not change:

- Such a section is one chapter. The running head says how many chapters come after it, where it counted pages before, and
  on a page of the chapter it names both, with a link to the first page of the chapter. On phones it names the page, after
  the number of the chapter
- The count in the list says that it counts pages, and a chapter that has been begun shows how far, such as `3 of 14`
- The title of the browser tab and the Continue link name the chapter of a page

And in every website with the navigator:

- A number typed at the start of a sidebar entry, as in `12. Title` or `12.1 Title`, is set in the number column

## 2.4.0

- New option `coursebook.math: local`: the book serves MathJax 4.1.3 and its fonts itself, and marked and highlight.js,
  which pages with `{ojs}` cells otherwise fetch from a CDN, and leaves out the polyfill. So formulas and such cells work
  without a connection to another host; libraries that a cell asks for, such as `Inputs` or `d3`, are still fetched.
  Without the option the output does not change
- The extension is 9.3 MB larger in every course, whether the option is set or not

## 2.3.3

These change only what is printed, in every course:

- Code is black in every browser and from both themes. From the light theme it was printed in the colours of the
  highlighting, and so it was from the dark theme where the browser reports a light colour scheme while printing
- The markers of code annotations are no longer invisible when printed from the dark theme

## 2.3.2

These change only courses with `coursebook.navigator: true`:

- An address with a section now stays at that section while figures and formulas above it are still getting their
  height, until the reader moves
- After a reload, a position that the browser restores a little too high no longer replaces the stored section. The
  stored section of the chapter where the reader stopped now changes only once the reader moves, with the wheel, touch,
  a key or the pointer, or opens an address with a section
- A chapter shown again from the back/forward cache is stored again

## 2.3.1

- In courses with `coursebook.navigator: true`, opening the chapter where the reader stopped no longer erases the stored
  section before the page is scrolled, so the Continue link keeps it. It was lost on opening the chapter again from the
  chapter list, and in Firefox and WebKit also on a reload

## 2.3.0

These change only courses with `coursebook.navigator: true`:

- After one window height of scrolling, a button at the bottom right goes back to the top of the page
- On a chapter the running head names the chapter after the book title and says how many chapters come after it. It
  no longer names the part there, which stays in the chapter list. On phones the chapter takes the place of the book
  title and the number left is at the top of the Contents panel
- A dot follows the chapter number in the title, the running head and the links to the previous and the next chapter
- So that margin notes and the footer stay clear of the button, the margin column is 10rem instead of 12rem between
  1200 and 1359 px, and from 992 px the space at the right edge and beside the footer is wider

## 2.2.0

These changes affect every course:

- Dark theme: printed output and code blocks without a language are set in the text colour instead of black, and
  comments in code are quieter than the code
- Printed output has a rule at the left and no fill, is set at the size of code, and scrolls sideways instead of wrapping
- Flowcharts take the colours and the font of the page in both themes, and a box with a fill of its own keeps it
- Printing from the dark theme gives black code on light grey
- Tables, code and printed output that scroll sideways fade at the side where more follows and can be scrolled with
  the arrow keys
- A table that scrolls sideways keeps its first column in view, unless that column takes more than 42 % of the width or
  the table has fewer than three columns
- Folded callouts open with Enter and Space and are announced as buttons with their title
- In a website project the running head names the sidebar section that holds the page
- A mistake that the extension reports, such as an unknown word in `{{< roadmap >}}`, now always stops the render. Some
  mistakes were only printed before, and the site was made all the same

These are new and change nothing until a course uses them:

- `coursebook.navigator: true` adds a column with all chapters and the sections of the page, which is a panel on narrow
  screens. It also adds a running head that stays in view, marks for finished chapters, a link back to the place where
  the reader stopped, cards for the previous and the next page, and a section bar for long pages on small screens
- `coursebook.chapters-from: "00"` numbers the unnumbered chapters inside the parts of a book from that value
- `{{< roadmap overview >}}` prints one row per part with the range of its chapters
- `.cb-rows` around a table stacks its rows below 700 px, with the column heading before each value
- A figure on the landing page may have a light and a dark version, with `.light-content` and `.dark-content`

## 2.1.2

- Below 1200 px, entries of the contents list without a section number now use the full width of the column instead of
  wrapping after nearly every word

## 2.1.1

- In the dark theme scrollbars and native inputs are now dark, following the switch in the running head, so they look
  different in courses that already use the template
- Number boxes in the dark theme have a flat hairline border instead of a bevel
- An SVG image that uses `prefers-color-scheme` now follows the theme of the page

## 2.1.0

- New classes for figures with their own controls: `.cb-interactive` (the frame), `.cb-controls` (a wrapping row of
  buttons and sliders) and `.cb-panels` (side by side, stacked when the column is narrow)
- Buttons in `{ojs}` cells and in `.cb-interactive` are set in the interface font with a hairline border and no fill,
  at least 40 px high, with their own hover, focus, disabled and `aria-pressed="true"` states
- `Inputs.button` changes look in courses that already use it

## 2.0.2

- Running head: on pages without margin notes between 992 and 1200 px the part is dropped and the search field
  narrowed, so a long course title with Source and PDF links stays on one row

## 2.0.1

- Running head: the repository and download links are named Source, PDF, EPUB and so on, taken from `repo-url` and
  the file type; the part is dropped below 992 px and search shrinks to its icon, so the head keeps to one row on
  tablets and two on phones
- Pages without margin notes (landing page, road map, references) are centred between 992 and 1200 px
- Section list: no longer overlaps the first section heading
- Margin notes set inline below 992 px no longer overlap the following paragraph
- Search: placeholder text, square serif panel aligned with the head, the selected result tinted rather than filled
  blue, and maths in results typeset
- Lightbox: opaque page-coloured overlay and hairline controls; the dark-mode switch is a text label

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
