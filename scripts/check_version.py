"""Inspect explicit project instruction files. Never edit the project."""
import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NUMBER = r"(?:0|[1-9][0-9]*)"
VERSION = rf"{NUMBER}\.{NUMBER}\.{NUMBER}"
MARKER = re.compile(rf"<!-- project-guidance: ({VERSION}) -->")


def version_key(value):
    if not re.fullmatch(VERSION, value):
        raise ValueError(f"Invalid version: {value!r}")
    return tuple(map(int, value.split(".")))


def releases(root):
    target = (root / "VERSION").read_text(encoding="utf-8").strip()
    guide = (root / "references/migrations.md").read_text(encoding="utf-8")
    sections = re.split(r"^##[ \t]+", guide, flags=re.MULTILINE)[1:]
    steps = []
    for section in sections:
        heading, _, body = section.partition("\n")
        if not body.strip():
            raise ValueError(f"Empty migration: {heading!r}")
        steps.append(heading.strip())
    keys = [version_key(step) for step in steps]
    if not steps or steps[0] != "1.0.0" or steps[-1] != target or keys != sorted(set(keys)):
        raise ValueError("Inconsistent VERSION and migration history")
    return steps


def inspect(paths, root=ROOT):
    steps = releases(root)
    target = steps[-1]
    found = []
    for path in dict.fromkeys(path.resolve(strict=True) for path in paths):
        if not path.is_file():
            raise ValueError(f"Expected a file: {path}")
        lines = path.read_text(encoding="utf-8-sig").rstrip().splitlines()
        for i, line in enumerate(lines):
            if not re.search(r"<!--\s*project-guidance\b", line, re.I):
                continue
            match = MARKER.fullmatch(line.rstrip())
            if not match or i != len(lines) - 1:
                raise ValueError(f"Invalid or misplaced marker: {path}:{i+1}")
            found.append((str(path), match[1]))
    if len(found) > 1:
        raise ValueError("Multiple markers in the selected scope")
    source, current = found[0] if found else (None, None)
    if current is None:
        status, pending = "unversioned", steps
    elif version_key(current) > version_key(target):
        status, pending = "newer", []
    elif current not in steps:
        status, pending = "unknown", []
    else:
        pending = steps[steps.index(current) + 1:]
        status = "upgrade" if pending else "current"
    result = dict(status=status, source=source, current=current, target=target, pending=pending)
    if status not in ("newer", "unknown"):
        result["marker"] = f"<!-- project-guidance: {target} -->"
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path)
    try:
        result = inspect(parser.parse_args().files)
    except (OSError, ValueError, RuntimeError) as exc:
        result = dict(status="error", reason=str(exc))
    print(json.dumps(result, ensure_ascii=True, indent=2))
    return 2 if result["status"] in ("error", "newer", "unknown") else 0


if __name__ == "__main__":
    raise SystemExit(main())
