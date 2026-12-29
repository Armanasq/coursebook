// coursebook.math: local. Quarto's {ojs} runtime loads these two libraries from a CDN by appending a script element to
// the head, and needs them on every page whose cells `import`: hand it the copies that are served with the book
(function () {
  const here = document.currentScript.src.replace(/[^/]*$/, "");
  const libraries = [
    ["https://cdn.jsdelivr.net/npm/marked@0.3.12/", here + "marked/"],
    ["https://cdn.jsdelivr.net/npm/@observablehq/highlight.js@2.0.0/", here + "highlight/"],
  ];
  const append = document.head.appendChild;
  document.head.appendChild = function (node) {
    if (node.nodeName === "SCRIPT") {
      for (const [remote, local] of libraries) if (node.src.startsWith(remote)) node.src = local + node.src.slice(remote.length);
    }
    return append.call(this, node);
  };
})();
