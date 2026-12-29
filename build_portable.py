# -*- coding: utf-8 -*-
"""Build a self-contained Windows portable ZIP (Python + Node + Pandoc + app).

Usage: python build_portable.py
Downloads are cached under dist/downloads. No user documents are included.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

BASE = Path(__file__).resolve().parent
DIST = BASE / "dist"
DOWNLOADS = DIST / "downloads"
BUILD = DIST / "web2docx-1.0.0-windows-portable"
ZIP_OUT = DIST / "web2docx-1.0.0-windows-portable.zip"

PYTHON_VERSION = "3.13.12"
NODE_VERSION = "22.23.4"
PYTHON_URL = f"https://www.python.org/ftp/python/{PYTHON_VERSION}/python-{PYTHON_VERSION}-embed-amd64.zip"
NODE_URL = f"https://nodejs.org/dist/v{NODE_VERSION}/node-v{NODE_VERSION}-win-x64.zip"
GET_PIP_URL = "https://bootstrap.pypa.io/get-pip.py"

APP_FILES = [
    "server.py", "web2docx.py", "pdfutil.py", "make_template.py", "web.html",
    "A4-reference.docx", "README.md", "LICENSE", "requirements.txt",
    "start.bat", "start-portable.bat", "setup.bat", "web2docx.bat",
    ".gitignore", "build_portable.py",
]
APP_DIRS = ["extension", "extension_v1", "browser-tools", "tools", "tests"]


def download(url: str) -> Path:
    DOWNLOADS.mkdir(parents=True, exist_ok=True)
    dest = DOWNLOADS / url.rsplit("/", 1)[-1]
    if dest.exists() and dest.stat().st_size > 1000:
        print("Using cached:", dest.name)
        return dest
    print("Downloading:", url)
    tmp = dest.with_suffix(dest.suffix + ".part")
    urllib.request.urlretrieve(url, tmp)
    tmp.replace(dest)
    return dest


def extract_zip(path: Path, dest: Path, strip_root: bool = False) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path) as z:
        for info in z.infolist():
            name = info.filename
            if strip_root:
                parts = name.split("/", 1)
                if len(parts) == 1:
                    continue
                name = parts[1]
            target = dest / name
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with z.open(info) as src, target.open("wb") as out:
                    shutil.copyfileobj(src, out)


def run(cmd: list[str]) -> None:
    print("+", " ".join(str(x) for x in cmd))
    subprocess.run(cmd, check=True)


def prepare_runtime() -> tuple[Path, Path]:
    python_zip = download(PYTHON_URL)
    py_dir = BUILD / "runtime" / "python"
    node_dir = BUILD / "runtime" / "node"
    extract_zip(python_zip, py_dir)

    # Reuse a local Node runtime when building on Windows; otherwise download it.
    local_node = next((Path(p) for p in [
        os.environ.get("WEB2A4_NODE_DIR"),
        r"C:\Users\dayerbc221\.workbuddy\binaries\node\versions\22.23.4-6",
    ] if p and (Path(p) / "node.exe").exists()), None)
    node_dir.mkdir(parents=True, exist_ok=True)
    if local_node:
        print("Using local Node:", local_node)
        shutil.copy2(local_node / "node.exe", node_dir / "node.exe")
        for name in ("LICENSE", "README.md"):
            if (local_node / name).exists():
                shutil.copy2(local_node / name, node_dir / name)
    else:
        extract_zip(download(NODE_URL), node_dir, strip_root=True)

    # Enable site-packages in the embedded distribution.
    pth = py_dir / f"python{PYTHON_VERSION.replace('.', '')[:3]}._pth"
    if not pth.exists():
        pth = next(py_dir.glob("python*._pth"))
    lines = [line.strip() for line in pth.read_text(encoding="utf-8").splitlines()
             if line.strip() and line.strip() != "import site"]
    lines.extend(["Lib/site-packages", "import site"])
    pth.write_text("\n".join(lines) + "\n", encoding="utf-8")

    python_exe = py_dir / "python.exe"
    site = py_dir / "Lib" / "site-packages"
    site.mkdir(parents=True, exist_ok=True)
    if sys.version_info[:2] == (3, 13):
        # Build with Python 3.13: copy compatible wheels already installed locally.
        import lxml
        import PIL
        for module in (lxml, PIL):
            src = Path(module.__file__).parent
            shutil.copytree(src, site / src.name)
            info = next((p for p in src.parent.glob(src.name.lower() + "-*.dist-info")), None)
            if info:
                shutil.copytree(info, site / info.name)
        print("Copied local lxml and Pillow dependencies")
    else:
        get_pip = download(GET_PIP_URL)
        run([str(python_exe), str(get_pip), "--no-warn-script-location"])
        run([str(python_exe), "-m", "pip", "install", "--no-warn-script-location",
             "-r", str(BASE / "requirements.txt")])
    return python_exe, node_dir / "node.exe"


def copy_app() -> None:
    for name in APP_FILES:
        src = BASE / name
        if not src.exists():
            raise FileNotFoundError(src)
        shutil.copy2(src, BUILD / name)
    for name in APP_DIRS:
        src = BASE / name
        if not src.exists():
            raise FileNotFoundError(src)
        shutil.copytree(src, BUILD / name,
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    # Never ship generated documents or test outputs.
    for name in ["out", ".cache"]:
        (BUILD / name).mkdir(exist_ok=True)
    tests = BUILD / "tests"
    if tests.exists():
        for pattern in ("*-result.json", "*-request.json", "detect-result.json",
                        "tall-detect.json", "captured-block.jpg", "web-ui.png"):
            for p in tests.glob(pattern):
                p.unlink()


def make_zip() -> None:
    print("Creating ZIP:", ZIP_OUT)
    with zipfile.ZipFile(ZIP_OUT, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for p in sorted(BUILD.rglob("*")):
            if p.is_file():
                z.write(p, Path(BUILD.name) / p.relative_to(BUILD))


def main() -> None:
    DIST.mkdir(parents=True, exist_ok=True)
    if BUILD.exists():
        shutil.rmtree(BUILD)
    BUILD.mkdir(parents=True)
    python_exe, node_exe = prepare_runtime()
    copy_app()
    run([str(python_exe), "-m", "py_compile", str(BUILD / "server.py"),
         str(BUILD / "web2docx.py"), str(BUILD / "pdfutil.py")])
    run([str(node_exe), "--check", str(BUILD / "browser-tools" / "browser_worker.js")])
    run([str(node_exe), "--check", str(BUILD / "extension" / "background.js")])
    make_zip()
    print("Done:", ZIP_OUT)
    print("Size: %.1f MB" % (ZIP_OUT.stat().st_size / 1024 / 1024))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("Build failed:", e, file=sys.stderr)
        raise
