"""Pin house binaries in GitHub Releases. Python 3.10+, standard library only."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / "house-assets.json"
LOCAL = ROOT / ".local-preview" / "house-assets"
STATE = LOCAL / "installed.json"
REPO = "EyR1oN/house-design"
MASTER = "House_Library_Design/House_Library_Design.blend"
HTML = "House_Browser_Viewer/House_Viewer.html"
MODEL = "House_Browser_Viewer/House_Floor_"
PREVIEW = "House_Library_Design/previews/"
GALLERY = {n for n, _ in json.loads((ROOT / "House_Library_Design/data/gallery_views.json").read_bytes())}
EXT = {".glb", ".blend", ".png", ".jpg", ".jpeg", ".hdr", ".exr", ".pdf"}


def check(condition, message):
    if not condition:
        raise SystemExit(message)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT).decode("utf-8").strip()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_bytes((json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode())
    temp.replace(path)


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def identifier(name):
    check(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,100}", name), f"Invalid name: {name}")
    return name


def target(name):
    rel = PurePosixPath(name)
    check(rel.as_posix() == name and not rel.is_absolute() and ".." not in rel.parts and
          rel.parts[0] in {"House_Library_Design", "House_Browser_Viewer", "Design_Research", "references"}
          and not any(c in name for c in "\\:\0") and rel.suffix.lower() in EXT, f"Unsafe asset path: {name}")
    path = ROOT / rel
    check(path.resolve() == path, f"Unexpected link in {name}")
    return path


def load(path=LOCK):
    data = json.loads(path.read_bytes())
    check(data["version"] == 1 and MODEL + "1.glb" in data["files"], "Invalid house-assets.json")
    for name, row in data["files"].items():
        target(name)
        identifier(row["tag"])
        identifier(row["archive"])
        check(row["size"] > 0 and re.fullmatch("[a-f0-9]{64}", row["sha256"]), name)
    return data["files"]


def is_page(name):
    return name.startswith(MODEL) or (name.startswith(PREVIEW) and Path(name).stem in GALLERY and "/" not in name[len(PREVIEW):])


def group(name):
    if name == MASTER:
        return "blender"
    if name.startswith(MODEL):
        return Path(name).stem.lower()
    if name.startswith(PREVIEW):
        return "previews"
    if name.endswith("Ready_Furniture_Library.blend"):
        return "furniture"
    if name.endswith("House_Library_Revision2.blend"):
        return "original"
    return "library"


def prepare(tag, additions):
    """Only changed files get a new release reference. Never overwrite a published tag."""
    identifier(tag)
    rows = load() if LOCK.exists() else {}
    check(all(r["tag"] != tag for r in rows.values()), "Use a fresh release tag.")
    groups = {}
    for name in sorted(set(rows).union(additions)):
        path = target(name)
        check(path.is_file() and path.stat().st_size > 0, f"Missing file: {name}")
        with path.open("rb") as f:
            check(not f.read(60).startswith(b"version https://git-lfs"), f"Pointer: {name}")
        sha = digest(path)
        if rows.get(name, {}).get("sha256") == sha:
            continue
        groups.setdefault(group(name), []).append(name)
        rows[name] = dict(size=path.stat().st_size, sha256=sha, tag=tag)
    check(groups, "No binary changes.")
    folder = LOCAL / tag
    folder.mkdir(parents=True, exist_ok=False)
    for label, names in groups.items():
        batch, size, i = [], 0, 1
        for name in names + [None]:
            if batch and (name is None or size + rows[name]["size"] > 150_000_000):
                archive = folder / f"{label}-{i:02}.zip"
                with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as z:
                    for key in batch:
                        z.write(target(key), key)
                        rows[key]["archive"] = archive.name
                check(archive.stat().st_size < 2**31, f"Release file too large: {archive}")
                print(archive.name, len(batch), archive.stat().st_size, flush=True)
                batch, size, i = [], 0, i+1
            if name is not None:
                batch.append(name)
                size += rows[name]["size"]
    data = {"version": 1, "files": rows}
    write_json(folder / LOCK.name, data)
    write_json(LOCK, data)


def download(tag, archive, path):
    url = f"https://github.com/{REPO}/releases/download/{tag}/{archive}"
    for attempt in range(4):
        try:
            print("Downloading", tag, archive, flush=True)
            with urllib.request.urlopen(url, timeout=120) as response, path.open("wb") as f:
                shutil.copyfileobj(response, f, 1024 * 1024)
                length = response.headers.get("Content-Length")
                if length and int(length) != f.tell():
                    raise OSError("Truncated archive")
            return
        except OSError:
            if attempt == 3:
                raise
            time.sleep(2**attempt)


def plan(rows, previous):
    pending = {}
    conflicts = []
    for name, row in rows.items():
        path = target(name)
        if path.exists():
            current = digest(path)
            if current == row["sha256"]:
                continue
            if current != previous.get(name, {}).get("sha256"):
                conflicts.append(name)
                continue
        pending.setdefault((row["tag"], row["archive"]), []).append(name)
    check(not conflicts, "Local changes preserved. Back up or publish before updating:\n" +
          "\n".join(conflicts))
    return pending


# The source-only pack can be transferred locally between editors. It never
# goes into Pages. A fresh clone can still run the complete offline viewer.
SOURCE_PACK = "House-Source-r64.zip"
SOURCE_DIGEST = "8c38a37308b0a429ea07f1a3bd6486ca567ee260b1e9921ebc592433c2ef24ce"
SOURCE_INDEX = LOCAL / "source-checksums.json"


def sources(rows, install=False):
    if MASTER in rows:
        return
    pack = ROOT / SOURCE_PACK
    if install and pack.exists() and not SOURCE_INDEX.exists():
        check(digest(pack) == SOURCE_DIGEST, "Wrong or incomplete source pack")
        with zipfile.ZipFile(pack) as z:
            private = json.loads(z.read("house-source.json"))
            check(MASTER in private and not set(private).intersection(rows), "Source conflicts")
            for name, sha in private.items():
                path = target(name)
                check(not path.exists() or digest(path) == sha, f"Local copy differs: {name}")
            for name, sha in private.items():
                path = target(name)
                if path.exists():
                    continue
                path.parent.mkdir(parents=True, exist_ok=True)
                with z.open(name) as src, tempfile.NamedTemporaryFile(dir=LOCAL, delete=False) as out:
                    shutil.copyfileobj(src, out, 1024 * 1024)
                tmp = Path(out.name)
                check(digest(tmp) == sha, f"Bad file: {name}")
                check(not path.exists(), f"Concurrent edit: {name}")
                tmp.replace(path)
            write_json(SOURCE_INDEX, private)
    if SOURCE_INDEX.exists():
        private = json.loads(SOURCE_INDEX.read_bytes())
        changed = [name for name, sha in private.items() if name not in rows and
                   (not target(name).is_file() or digest(target(name)) != sha)]
        check(not changed, "Back up local source changes before updating:\n" + "\n".join(changed))
        print(f"Verified {len(private)} local source files.")
    else:
        print("Viewer only. To edit in Blender, put " + SOURCE_PACK + " in the repository root and sync.")


def restore(pages=False):
    rows = load()
    if pages:
        rows = {n: r for n, r in rows.items() if is_page(n)}
    prior = load(STATE) if STATE.exists() else {}
    pending = plan(rows, prior)
    LOCAL.mkdir(parents=True, exist_ok=True)
    if not pages:
        sources(rows, install=True)
    with tempfile.TemporaryDirectory(dir=LOCAL) as folder:
        stage = Path(folder)
        for (tag, archive), names in pending.items():
            blob = stage / "pack.zip"
            download(tag, archive, blob)
            with zipfile.ZipFile(blob) as pack:
                for name in names:
                    dest = stage / name
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    check(pack.getinfo(name).file_size == rows[name]["size"], f"Size mismatch: {name}")
                    with pack.open(name) as src, dest.open("wb") as out:
                        shutil.copyfileobj(src, out, 1024 * 1024)
                    check(digest(dest) == rows[name]["sha256"], f"SHA-256 mismatch: {name}")
            blob.unlink()
        # Never replace edited files, including edits made during a long download.
        if pending:
            check(plan(rows, prior) == pending, "Files changed while downloading. Retry sync.")
            backup = LOCAL / ("before-" + str(time.time_ns()))
            for names in pending.values():
                for name in names:
                    path = target(name)
                    path.parent.mkdir(parents=True, exist_ok=True)
                    if path.exists():
                        old = backup / name
                        old.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(path, old)
                    (stage/name).replace(path)
    if not pages:
        write_json(STATE, {"files": rows, "version": 1})
        from build_viewer import build
        build(ROOT/HTML)
    print(f"Verified {len(rows)} files. Downloaded {len(pending)} archives.")


def verify():
    rows = load()
    sources(rows)
    diff = [n for n,r in rows.items() if not target(n).is_file() or digest(target(n)) != r["sha256"]]
    check(not diff, "Missing or modified assets:\n" + "\n".join(diff))
    print(f"Verified {len(rows)} assets.")


def update():
    check(git("branch", "--show-current") == "main", "Switch to main before updating.")
    check(not git("status", "--porcelain"), "Commit or back up local Git changes first.")
    sources(load())
    plan(load(), load(STATE) if STATE.exists() else {})
    subprocess.run(["git", "fetch", "origin", "main"], cwd=ROOT, check=True)
    check(subprocess.run(["git", "merge-base", "--is-ancestor", "HEAD", "FETCH_HEAD"],
                         cwd=ROOT).returncode == 0, "Local commits found. Review before updating.")
    subprocess.run(["git", "merge", "--ff-only", "FETCH_HEAD"], cwd=ROOT, check=True)
    # Use the newly checked out version of this script.
    subprocess.run([sys.executable, __file__, "sync"], cwd=ROOT, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("sync", help="Restore the checked out version and build offline HTML.")
    commands.add_parser("update", help="Fast-forward clean main and run sync.")
    commands.add_parser("pages", help="Fetch only GLBs and gallery images for CI.")
    commands.add_parser("verify", help="Verify local files without downloading.")
    prep = commands.add_parser("prepare", help="Package changed binaries for a new release.")
    prep.add_argument("tag")
    prep.add_argument("--add", nargs="+", default=[], help="New asset paths relative to repo root.")
    args = parser.parse_args()
    if args.command == "prepare":
        prepare(args.tag, args.add)
    elif args.command == "update":
        update()
    elif args.command == "verify":
        verify()
    else:
        restore(args.command == "pages")
