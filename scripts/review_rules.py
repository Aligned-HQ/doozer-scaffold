"""Fetch and verify the content-addressed Doozer review rules."""

import argparse
import hashlib
import http.client
import json
import os
import sys
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RELEASE = "39ce3ef5fbd56248f207c7088d46bc6257bfd09c3141c92ef7681f4b95d3c86d"
URL = f"https://storage.googleapis.com/workbench-688ed-doozer-review-rules/releases/{RELEASE}.json"
MAX_BYTES = 1024 * 1024
SKILLS = ("task-fixer", "task-review", "trajectory-review", "final-audit")
FILES = (
    "task_implementation.toml",
    ".agents/skills/task-review/DOOZER.md",
    *(f".agents/skills/{skill}/SKILL.md" for skill in SKILLS),
    ".agents/skills/task-fixer/scripts/vendor_offline_dependencies.py",
)


class RulesError(Exception):
    pass


def destinations(root: Path, name: str) -> list[Path]:
    paths = [root / name]
    if name.startswith(".agents/"):
        paths.append(root / name.replace(".agents/", ".claude/", 1))
    for path in paths:
        if path.resolve() != path or path.is_symlink():
            raise RulesError(f"refusing linked rules path: {path}")
        if path.exists() and not path.is_file():
            raise RulesError(f"expected a regular file: {path}")
    return paths


def bundle(root: Path) -> bytes:
    files = {}
    for name in FILES:
        paths = destinations(root, name)
        data = paths[0].read_bytes()
        if any(p.read_bytes() != data for p in paths[1:]):
            raise RulesError(f"skill mirrors differ: {name}")
        files[name] = data.decode("utf-8")
    return json.dumps(files, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def verify(data: bytes) -> None:
    if hashlib.sha256(data).hexdigest() != RELEASE:
        raise RulesError("review rules SHA-256 mismatch")


def download() -> bytes:
    with urllib.request.urlopen(URL, timeout=20) as response:
        if response.status != 200 or response.geturl() != URL:
            raise RulesError("unexpected review rules response")
        data = response.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise RulesError("review rules exceed size limit")
    return data


def install(root: Path, data: bytes) -> None:
    # Authenticate before parsing. Only fixed local paths can be written.
    verify(data)
    files = json.loads(data)
    if set(files) != set(FILES) or any(not isinstance(v, str) for v in files.values()):
        raise RulesError("invalid rules release contents")
    targets = [(p, files[name].encode()) for name in FILES for p in destinations(root, name)]
    for path, content in targets:
        mode = 0o755 if path.suffix == ".py" else 0o644
        if path.exists() and path.read_bytes() == content and path.stat().st_mode & 0o777 == mode:
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=path.parent) as staging:
            tmp = Path(staging) / path.name
            tmp.write_bytes(content)
            tmp.chmod(mode)
            os.replace(tmp, path)
        print(f"Restored approved rules: {path.relative_to(root)}", file=sys.stderr)
    verify(bundle(root))


def task_hash(root: Path) -> str:
    """Digest task paths and bytes, independent of mtimes and the checkout path."""
    digest = hashlib.sha256()
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        if relative.parts[0] in {".runner-logs", "output"} or "__pycache__" in relative.parts:
            continue
        if path.name == ".DS_Store" or path.suffix in {".pyc", ".pyo"}:
            continue
        if path.is_symlink():
            raise RulesError(f"cannot fingerprint linked task path: {relative}")
        if path.is_dir():
            continue
        if not path.is_file():
            raise RulesError(f"invalid task file: {relative}")
        digest.update(relative.as_posix().encode() + b"\0")
        with path.open("rb") as stream:
            digest.update(hashlib.file_digest(stream, "sha256").digest())
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("sync", "ensure", "check", "build", "task-hash"))
    parser.add_argument("--task", type=Path, default=ROOT / "task")
    args = parser.parse_args()
    try:
        if args.action == "task-hash":
            if not args.task.is_dir():
                raise RulesError(f"missing task directory: {args.task}")
            print(task_hash(args.task))
            return 0
        if args.action == "build":
            sys.stdout.buffer.write(bundle(ROOT))
            return 0
        if args.action == "sync":
            install(ROOT, download())
        else:
            try:
                verify(bundle(ROOT))
            except (RulesError, FileNotFoundError, UnicodeError):
                if args.action != "ensure":
                    raise
                install(ROOT, download())
        print(RELEASE)
        return 0
    except (RulesError, OSError, ValueError, RuntimeError, http.client.HTTPException) as exc:
        print(f"Review rules {args.action} failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
