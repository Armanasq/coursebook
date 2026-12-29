local roman = { "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII", "XIV", "XV", "XVI", "XVII", "XVIII", "XIX", "XX" }

-- in a filter Quarto's error() only prints, and the site would be made with the mistake in it
local print_error = error
local function error(message)
  print_error(message)
  os.exit(1)
end

function Image(image)
  if image.attributes.group == nil and not image.classes:includes("nolightbox") then
    image.attributes.group = "figures"
  end
  return image
end

local function html_of(inlines)
  return pandoc.write(pandoc.Pandoc({ pandoc.Plain(inlines) }), "html"):gsub("%s+$", "")
end

local function escape(text)
  return (text:gsub("&", "&amp;"):gsub("<", "&lt;"):gsub(">", "&gt;"):gsub('"', "&quot;"))
end

local function project_path(path)
  return pandoc.path.normalize(pandoc.path.join({ quarto.project.directory, path }))
end

local function root_prefix()
  local from = pandoc.path.make_relative(pandoc.path.directory(pandoc.path.normalize(quarto.doc.input_file)), pandoc.path.normalize(quarto.project.directory))
  local prefix = ""
  for _, part in ipairs(pandoc.path.split(from)) do
    if part == ".." then error("coursebook: " .. quarto.doc.input_file .. " is outside the project") end
    if part ~= "." then prefix = prefix .. "../" end
  end
  return prefix
end

local function same_file(entry)
  return project_path(pandoc.utils.stringify(entry)) == pandoc.path.normalize(quarto.doc.input_file)
end

-- the label of the part that holds this page, and the place of the page among the chapters of all parts
local function part_of(book)
  local index, place = 0, 0
  for _, entry in ipairs(book.chapters or {}) do
    if pandoc.utils.type(entry) == "table" and entry.part ~= nil then
      index = index + 1
      for _, chapter in ipairs(entry.chapters or {}) do
        place = place + 1
        if same_file(chapter) then
          if not roman[index] then error("coursebook: more parts than numerals") end
          return "Part " .. roman[index] .. ", " .. html_of(pandoc.Inlines(entry.part)), place
        end
      end
    end
  end
  for _, entry in ipairs(book.appendices or {}) do
    if pandoc.utils.type(entry) == "table" and entry.part ~= nil then
      for _, chapter in ipairs(entry.chapters or {}) do
        if same_file(chapter) then return "Appendices" end
      end
    elseif same_file(entry) then
      return "Appendices"
    end
  end
  return nil
end

local function parts_in(book)
  local count = 0
  for _, entry in ipairs(book.chapters or {}) do
    if pandoc.utils.type(entry) == "table" and entry.part ~= nil then count = count + 1 end
  end
  return count
end

-- coursebook.math: local. Pandoc's template variables give way to metadata of the same name: `math` takes the place of
-- the script from the CDN, and `mathjax` off drops the polyfill that Quarto puts before it
-- The two libraries that {ojs} pages load from a CDN come with the book too, see ojs-local.js
local function serve_math(meta, value)
  value = pandoc.utils.stringify(value)
  if value ~= "local" then error("coursebook: coursebook.math must be \"local\", not " .. value) end
  -- with embed-resources Quarto writes its own loader where the template has `math`, and the two copies draw nothing
  local template = PANDOC_WRITER_OPTIONS.template
  if not pandoc.layout.render(pandoc.template.apply(template, { math = "cb-probe" })):find("cb-probe", 1, true) then
    error("coursebook: coursebook.math cannot be used with embed-resources")
  end
  local function files_in(folder, name, files)
    for _, entry in ipairs(pandoc.system.list_directory(folder)) do
      local path = pandoc.path.join({ folder, entry })
      -- list_directory fails on a file
      if pcall(pandoc.system.list_directory, path) then files_in(path, name .. entry .. "/", files)
      else table.insert(files, { name = name .. entry, path = path }) end
    end
    return files
  end
  local function shipped(folder)
    return files_in(pandoc.path.join({ pandoc.path.directory(PANDOC_SCRIPT_FILE), folder }), "", {})
  end
  -- both are deferred, so mathjax-config.js runs after any window.MathJax that the course sets and before MathJax
  quarto.doc.add_html_dependency({ name = "mathjax", version = "4.1.3", resources = shipped("mathjax-local"), scripts = {
    { path = "mathjax-config.js", attribs = { defer = "" } },
    { path = "mathjax-local/tex-chtml.js", attribs = { defer = "" } },
  } })
  -- not deferred: it has to be there before the {ojs} runtime, a module script, loads its first library
  quarto.doc.add_html_dependency({ name = "coursebook-ojs", resources = shipped("ojs-local"), scripts = { "ojs-local.js" } })
  meta.mathjax = false
  meta.math = pandoc.MetaInlines({ pandoc.RawInline("html", "<!-- MathJax is served with the book -->") })
end

function Meta(meta)
  local settings = meta.coursebook or {}
  local served = settings.math ~= nil and quarto.doc.is_format("html")
  if served then serve_math(meta, settings.math) end
  local navigator = settings.navigator == true
  if not quarto.doc.is_format("html") or not (meta.book or navigator) then return served and meta or nil end
  -- Quarto does not give filters the title of a website: the head stays hidden until coursebook.html has taken it from the page
  local book = meta.book or { title = "" }
  if not book.title then error("coursebook: book.title is missing from the project metadata") end
  local links = {}
  if settings.roadmap then
    local relative = pandoc.utils.stringify(settings.roadmap)
    local path = pandoc.path.normalize(pandoc.path.join({ pandoc.path.directory(quarto.doc.input_file), relative }))
    local file = io.open(path, "r")
    if not file then error("coursebook: coursebook.roadmap names " .. relative .. ", which does not exist") end
    file:close()
    if path ~= pandoc.path.normalize(quarto.doc.input_file) then table.insert(links, '<a href="' .. escape(relative:gsub("%.qmd$", ".html")) .. '">Road map</a>') end
  end
  local part, place = part_of(book)
  local data = ""
  local function attribute(name, value) data = data .. " data-" .. name .. '="' .. escape(value) .. '"' end
  if book["repo-url"] then attribute("repo", pandoc.utils.stringify(book["repo-url"])) end
  if book.chapters then attribute("parts", tostring(parts_in(book))) end
  local from = settings["chapters-from"] and pandoc.utils.stringify(settings["chapters-from"])
  if from then
    if not from:match("^%d+$") then error("coursebook: coursebook.chapters-from must be a number such as \"00\", not " .. from) end
    attribute("from", from)
    if place and meta.title then
      local title = pandoc.Inlines(meta.title)
      if pandoc.utils.stringify(title):match("^%d+\u{a0}") then error("coursebook: with coursebook.chapters-from the title of " .. quarto.doc.input_file .. " needs {.unnumbered}") end
      local number = string.format("%0" .. #from .. "d", tonumber(from) + place - 1)
      meta.title = pandoc.Inlines({ pandoc.Span(pandoc.Str(number), { class = "chapter-number" }), pandoc.Space() }) .. title
    end
  end
  -- set before the page is drawn, so that the layout does not jump; without scripts the page keeps the plain layout
  local script = navigator and '<script>document.documentElement.classList.add("cb-navigator")</script>' or ""
  local head = script .. '<header class="cb-head"' .. (meta.book and "" or " hidden") .. data .. '><a class="cb-head-title" href="' .. escape(root_prefix() .. "index.html") .. '">' .. html_of(pandoc.Inlines(book.title)) .. "</a>"
    .. (part and ('<span class="cb-head-part">' .. part .. "</span>") or "")
    .. '<nav class="cb-head-nav" aria-label="Course">' .. table.concat(links) .. '<span class="cb-head-tools"></span></nav></header>'
  quarto.doc.include_text("before-body", head)
  return (from or served) and meta or nil
end
