"""Copies into the extension what coursebook.math: local serves with a book: parts of MathJax, and the two libraries
that Quarto's {ojs} runtime would fetch from a CDN.

    python3 tools/mathjax.py

The packages come from the npm registry, at https://registry.npmjs.org/<package>/-/<name>-<version>.tgz, and are checked
against the sha512 it publishes for them (npm view <package>@<version> dist.integrity). To move to another release of
MathJax, change VERSION here and in coursebook.lua, and the hashes below. The other two versions are the ones in the
addresses that the runtime of Quarto asks for; if a Quarto release asks for others, change them here and in ojs-local.js.
"""
import base64
import hashlib
import io
import shutil
import tarfile
import urllib.request
from pathlib import Path, PurePosixPath

VERSION = "4.1.3"
TARGET = Path(__file__).resolve().parent.parent / "_extensions/coursebook"
# package, version, folder under TARGET, sha512, files and folders taken
PACKAGES = (
    ("mathjax", VERSION, "mathjax-local", "BN/8Pkgn7G1pIDYJqd9md+JHsE/jydSYbyOZnSdSA0WziuVO8mRxdYiWFumkVVly/8U+hm9DpIIoWuvySverzw==",
     ("LICENSE", "tex-chtml.js", "input/tex/extensions/", "a11y/assistive-mml.js", "a11y/complexity.js", "sre/speech-worker.js", "sre/mathmaps/")),
    ("@mathjax/mathjax-newcm-font", VERSION, "mathjax-local/fonts/mathjax-newcm-font", "gzAB3dFHilHX1l5x2xUqRL+1jDQt3Fyza1DkEMVXWC4E8SvsGdlgEza47HYi2WhVcgfkvf4zgUGzuhbq3Pjlew==",
     ("chtml/",)),
    ("@mathjax/mathjax-mhchem-font-extension", VERSION, "mathjax-local/fonts/mathjax-mhchem-font-extension", "WFx0IooitEJq1TXc9V941o8eaZdICSPn8FpsIBDdhkMhb0if61jCvk6vtQN84dlLnNEorK011NfpirMkHYygSQ==",
     ("chtml.js", "chtml/")),
    ("marked", "0.3.12", "ojs-local/marked", "k4NaW+vS7ytQn6MgJn3fYpQt20/mOgYM5Ft9BYMfQJDz2QT6yEeS9XJ8k2Nw8JTeWK/znPPW2n3UJGzyYEiMoA==",
     ("LICENSE", "marked.min.js")),
    ("@observablehq/highlight.js", "2.0.0", "ojs-local/highlight", "9fB8N2n8phZVVtaZ/q9VBDe6Vy9aVO5lpOaMTgdS1Q7+/l3xPhfqYQ+Aa0uIbFqNWWTZ78pTFzo7uupROGAcrw==",
     ("LICENSE", "highlight.min.js", "async-languages/")),
)


def main():
    for folder in ("mathjax-local", "ojs-local"):
        shutil.rmtree(TARGET / folder, ignore_errors=True)
    for package, version, folder, digest, wanted in PACKAGES:
        url = f"https://registry.npmjs.org/{package}/-/{package.split('/')[-1]}-{version}.tgz"
        with urllib.request.urlopen(url) as response:
            data = response.read()
        if base64.b64encode(hashlib.sha512(data).digest()).decode() != digest:
            raise SystemExit(f"{url} does not have the expected sha512")
        found = set()
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            for member in archive:
                name = PurePosixPath(member.name)
                if not member.isfile() or name.parts[0] != "package" or ".." in name.parts:
                    continue
                name = name.relative_to("package").as_posix()
                for entry in wanted:
                    if name == entry or (entry.endswith("/") and name.startswith(entry)):
                        found.add(entry)
                        path = TARGET / folder / name
                        path.parent.mkdir(parents=True, exist_ok=True)
                        path.write_bytes(archive.extractfile(member).read())
        if missing := set(wanted) - found:
            raise SystemExit(f"{package} {version} has no {', '.join(sorted(missing))}")


if __name__ == "__main__":
    main()
