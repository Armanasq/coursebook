import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

KEYS = ("source", "version", "quarto", "mode")
OPTIONAL = {"render": "quarto render"}
MODES = ("commit", "pull-request")
TAG = re.compile(r"v(\d+)\.(\d+)\.(\d+)")
CONSTRAINT = re.compile(r"\d+(\.\d+){0,2}")
EXTENSION = Path("_extensions/coursebook")


class UpdateError(Exception):
    pass


def read_config(path):
    config = {}
    for number, line in enumerate(path.read_text().splitlines(), 1):
        if not line.strip():
            continue
        match = re.fullmatch(r'([a-z]+): "([^"]*)"', line.strip())
        if not match:
            raise UpdateError(f'{path}:{number}: expected a line of the form key: "value"')
        key, value = match.groups()
        if key not in KEYS and key not in OPTIONAL:
            raise UpdateError(f"{path}:{number}: unknown key {key}; the keys are {', '.join((*KEYS, *OPTIONAL))}")
        if key in config:
            raise UpdateError(f"{path}:{number}: {key} is set twice")
        config[key] = value
    missing = [key for key in KEYS if key not in config]
    if missing:
        raise UpdateError(f"{path}: missing {', '.join(missing)}")
    if not CONSTRAINT.fullmatch(config["version"]):
        raise UpdateError(f'{path}: version must be "MAJOR", "MAJOR.MINOR" or "MAJOR.MINOR.PATCH", not "{config["version"]}"')
    if config["mode"] not in MODES:
        raise UpdateError(f"{path}: mode must be {' or '.join(MODES)}, not {config['mode']}")
    config = {**OPTIONAL, **config}
    if config["render"].split()[:2] != ["quarto", "render"]:
        raise UpdateError(f'{path}: render must be a quarto render command, not "{config["render"]}"')
    return config


def git(*args, cwd=None):
    result = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if result.returncode != 0:
        raise UpdateError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout


def released_versions(source):
    versions = []
    for line in git("ls-remote", "--tags", "--refs", source).splitlines():
        match = TAG.fullmatch(line.split("refs/tags/", 1)[1])
        if match:
            versions.append(tuple(int(part) for part in match.groups()))
    return sorted(versions)


def select(versions, constraint):
    prefix = tuple(int(part) for part in constraint.split("."))
    matching = [version for version in versions if version[: len(prefix)] == prefix]
    if not matching:
        raise UpdateError(f"no release matches version {constraint}; released: {', '.join(text(v) for v in versions) or 'none'}")
    return matching[-1]


def text(version):
    return ".".join(str(part) for part in version)


def declared_version(extension):
    manifest = extension / "_extension.yml"
    if not manifest.is_file():
        raise UpdateError(f"{manifest} is missing")
    match = re.search(r'^version:\s*"?(\d+)\.(\d+)\.(\d+)"?\s*$', manifest.read_text(), re.M)
    if not match:
        raise UpdateError(f"{manifest} has no version MAJOR.MINOR.PATCH")
    return tuple(int(part) for part in match.groups())


def fetch(source, version, directory):
    git("clone", "--quiet", "--depth", "1", "--branch", f"v{text(version)}", source, str(directory))
    extension = directory / EXTENSION
    if declared_version(extension) != version:
        raise UpdateError(f"release v{text(version)} declares version {text(declared_version(extension))} in {EXTENSION}/_extension.yml")
    return directory


def digest(root):
    return {path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest() for path in sorted(root.rglob("*")) if path.is_file()}


def local_changes(installed, pristine):
    current, released = digest(installed), digest(pristine)
    changed = [name for name in current if name in released and current[name] != released[name]]
    added = [name for name in current if name not in released]
    removed = [name for name in released if name not in current]
    return [f"modified {name}" for name in changed] + [f"added {name}" for name in added] + [f"removed {name}" for name in removed]


def changelog(release, installed, target):
    path = release / "CHANGELOG.md"
    if not path.is_file():
        raise UpdateError(f"release v{text(target)} has no CHANGELOG.md")
    sections, current = [], None
    for line in path.read_text().splitlines():
        heading = re.fullmatch(r"## (\d+)\.(\d+)\.(\d+)", line.strip())
        if heading:
            current = tuple(int(part) for part in heading.groups())
            keep = installed is None or installed < current <= target
            if keep:
                sections.append([f"### {text(current)}"])
            current = current if keep else None
        elif current is not None and not line.startswith("# "):
            sections[-1].append(line)
    return "\n".join("\n".join(section).strip() + "\n" for section in sections)


def released_quarto(release):
    path = release / ".github/coursebook.yml"
    return read_config(path)["quarto"] if path.is_file() else None


def outputs(values):
    target = os.environ.get("GITHUB_OUTPUT")
    lines = "".join(f"{key}={value}\n" for key, value in values.items())
    if target:
        with open(target, "a") as handle:
            handle.write(lines)
    else:
        sys.stdout.write(lines)


def update(config_path, body_path):
    config = read_config(config_path)
    repository = os.environ.get("GITHUB_REPOSITORY")
    if repository and config["source"].rstrip("/").removesuffix(".git").lower() == f"https://github.com/{repository}".lower():
        print(f"{repository} is the source of Coursebook; nothing to update")
        outputs({"changed": "false"})
        return
    target = select(released_versions(config["source"]), config["version"])
    installed = declared_version(EXTENSION) if EXTENSION.exists() else None
    if installed == target:
        print(f"Coursebook {text(target)} is installed, the newest release matching {config['version']}")
        outputs({"changed": "false"})
        return
    with tempfile.TemporaryDirectory() as scratch:
        scratch = Path(scratch)
        if installed is not None:
            pristine = fetch(config["source"], installed, scratch / "installed")
            changes = local_changes(EXTENSION, pristine / EXTENSION)
            if changes:
                raise UpdateError(
                    f"{EXTENSION} differs from release v{text(installed)}:\n  " + "\n  ".join(changes)
                    + "\nMove course-specific styles into a stylesheet of the course, listed under css: in _quarto.yml, then restore "
                    + f"{EXTENSION} or delete it so that the release can be installed."
                )
        release = fetch(config["source"], target, scratch / "target")
        if EXTENSION.exists():
            shutil.rmtree(EXTENSION)
        shutil.copytree(release / EXTENSION, EXTENSION)
        notes = changelog(release, installed, target)
        tested = released_quarto(release)
    direction = "Install" if installed is None else ("Downgrade" if target < installed else "Update")
    title = f"{direction} Coursebook {text(target)}" if installed is None else f"{direction} Coursebook {text(installed)} → {text(target)}"
    lines = [f"Selected by `version: \"{config['version']}\"` in `{config_path}`, from {config['source']}.", ""]
    if tested and tested != config["quarto"]:
        lines += [f"Release {text(target)} is tested with Quarto {tested}; this course pins Quarto {config['quarto']}.", ""]
    lines += [f"`{config['render']}` finished without errors with this release.", "", notes]
    Path(body_path).write_text("\n".join(lines))
    print(title)
    outputs({"changed": "true", "from": text(installed) if installed else "", "to": text(target), "title": title, "quarto": config["quarto"], "mode": config["mode"], "render": config["render"]})


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: update.py CONFIG BODY")
    try:
        update(Path(sys.argv[1]), sys.argv[2])
    except UpdateError as error:
        sys.exit(f"Coursebook update: {error}")
