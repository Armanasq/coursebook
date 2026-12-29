// coursebook.math: local. Runs before MathJax and keeps what the course itself put in window.MathJax
(function () {
  const config = window.MathJax || (window.MathJax = {});
  const child = (object, name) => object[name] || (object[name] = {});
  // MathJax takes its fonts from a CDN unless it is told otherwise
  const paths = child(child(config, "loader"), "paths");
  paths.fonts = paths.fonts || "[mathjax]/fonts";
  // The SVG renderer is not shipped. A reader's choice of it, kept by the browser for every book on the same host,
  // would leave the formulas unset
  const startup = child(config, "startup"), ready = startup.ready;
  startup.ready = () => {
    MathJax._.ui.menu.Menu.Menu.prototype.setRenderer = () => Promise.resolve();
    (ready || MathJax.startup.defaultReady)();
  };
  // Opened from disk, a browser refuses the worker that writes the spoken text: give screen readers MathML instead
  if (location.protocol === "file:") Object.assign(child(child(child(config, "options"), "menuOptions"), "settings"), { speech: false, braille: false, assistiveMml: true });
})();
