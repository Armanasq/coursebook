"""Copies into the extension the parts of MathJax that coursebook.math: local serves with a book.

    python3 tools/mathjax.py

The packages come from the npm registry and are checked against the sha512 it publishes for them. To move to another
release, change VERSION here and in coursebook.lua, and the hashes below (npm view <package>@<version> dist.integrity).
"""
import base64
import hashlib
import io
import shutil
import tarfile
import urllib.request
from pathlib import Path, PurePosixPath

VERSION = "4.1.3"
TARGET = Path(__file__).resolve().parent.parent / "_extensions/coursebook/mathjax-local"
# package, folder under TARGET, sha512, files and folders taken
PACKAGES = (
    ("mathjax", "", "BN/8Pkgn7G1pIDYJqd9md+JHsE/jydSYbyOZnSdSA0WziuVO8mRxdYiWFumkVVly/8U+hm9DpIIoWuvySverzw==",
     ("LICENSE", "tex-chtml.js", "input/tex/extensions/", "a11y/assistive-mml.js", "a11y/complexity.js", "sre/speech-worker.js", "sre/mathmaps/")),
    ("@mathjax/mathjax-newcm-font", "fonts/mathjax-newcm-font", "gzAB3dFHilHX1l5x2xUqRL+1jDQt3Fyza1DkEMVXWC4E8SvsGdlgEza47HYi2WhVcgfkvf4zgUGzuhbq3Pjlew==",
     ("chtml/",)),
    ("@mathjax/mathjax-mhchem-font-extension", "fonts/mathjax-mhchem-font-extension", "WFx0IooitEJq1TXc9V941o8eaZdICSPn8FpsIBDdhkMhb0if61jCvk6vtQN84dlLnNEorK011NfpirMkHYygSQ==",
     ("chtml.js", "chtml/")),
)


def main():
    shutil.rmtree(TARGET, ignore_errors=True)
    for package, folder, digest, wanted in PACKAGES:
        url = f"https://registry.npmjs.org/{package}/-/{package.split('/')[-1]}-{VERSION}.tgz"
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
            raise SystemExit(f"{package} {VERSION} has no {', '.join(sorted(missing))}")


if __name__ == "__main__":
    main()
