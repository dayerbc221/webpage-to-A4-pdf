# -*- coding: utf-8 -*-
"""网页 / 本地 HTML → 按 A4 排版、可编辑的 Word 文档。

用法：
  python web2docx.py 页面URL或本地.html [-o 输出.docx]
  python web2docx.py 页面URL或本地.html --keep-all   # 不清洗正文，保留整页结构

流程：抓取/读取 → 正文清洗 → 图片本地化 → pandoc + A4-reference.docx 转换
"""
import argparse
import hashlib
import re
import shutil
import subprocess
import sys
import uuid
from pathlib import Path
from urllib.parse import urljoin, urlparse

from lxml import html as lhtml

BASE = Path(__file__).resolve().parent


PANDOC = BASE / "tools" / "pandoc-3.15" / "pandoc.exe"  # 复制源


def pandoc_exe():
    """返回一个可执行的新鲜副本；Windows 安全策略会缓存拒绝旧的未签名 exe 路径。

    用完必须调用 release_pandoc 删除，避免堆积 250MB 副本。
    """
    folder = PANDOC.parent
    for _ in range(3):
        cand = folder / ("pandoc-run-%s.exe" % uuid.uuid4().hex[:10])
        shutil.copy2(PANDOC, cand)
        try:
            subprocess.run([str(cand), "--version"], capture_output=True, timeout=20)
            return cand
        except (OSError, subprocess.SubprocessError):
            cand.unlink(missing_ok=True)
    return PANDOC


def release_pandoc(path):
    if path != PANDOC:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass
TEMPLATE = BASE / "A4-reference.docx"
CACHE = BASE / ".cache"
MEDIA = CACHE / "media"
OUTDIR = BASE / "out"

DROP_TAGS = {"script", "style", "noscript", "iframe", "form", "nav",
             "header", "footer", "aside", "button", "select", "textarea"}
DROP_HINT = re.compile(
    r"nav|menu|sidebar|side-bar|footer|header|banner|advert|ads?[-_]?|comment|"
    r"toolbar|pagination|breadcrumb|share|related|recommend|popup|modal|"
    r"cookie|search|login|widget", re.I)


def fetch(url: str) -> bytes:
    cmd = ["curl", "-L", "-sS", "--compressed", "--max-time", "60",
           "-A", "Mozilla/5.0 (Windows NT 10.0; Win64; x64)", url]
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode != 0 or not r.stdout:
        raise RuntimeError("抓取失败：" + (r.stderr.decode("utf-8", "ignore") or url))
    return r.stdout


def decode(raw: bytes) -> str:
    head = raw[:2048].decode("ascii", "ignore")
    m = re.search(r'charset\s*=\s*["\']?([\w-]+)', head, re.I)
    enc = (m.group(1) if m else "utf-8").lower()
    if enc in ("gb2312", "gbk", "gb18030"):
        enc = "gb18030"
    try:
        return raw.decode(enc, "replace")
    except LookupError:
        return raw.decode("utf-8", "replace")


def save_image(src: str, base_url: str) -> str | None:
    if src.startswith("data:") or not base_url:
        return None
    abs_url = urljoin(base_url, src)
    if not abs_url.startswith("http"):
        return None
    ext = Path(urlparse(abs_url).path).suffix.lower()
    if ext not in (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".svg"):
        ext = ".png"
    if ext == ".svg":       # Word 不支持 svg，跳过
        return None
    name = hashlib.md5(abs_url.encode()).hexdigest()[:12] + ext
    dest = MEDIA / name
    if not dest.exists():
        r = subprocess.run(["curl", "-L", "-sS", "--max-time", "30", "-o", str(dest), abs_url],
                           capture_output=True)
        if r.returncode != 0 or not dest.exists() or dest.stat().st_size < 100:
            dest.unlink(missing_ok=True)
            return None
    return str(dest)


def clean(text: str, base_url: str, keep_all: bool) -> str:
    doc = lhtml.fromstring(text)
    if not keep_all:
        for el in list(doc.iter()):
            tag = el.tag if isinstance(el.tag, str) else ""
            ident = " ".join([el.get("id") or "", el.get("class") or "",
                              el.get("role") or ""])
            if tag.lower() in DROP_TAGS or (ident.strip() and DROP_HINT.search(ident)):
                parent = el.getparent()
                if parent is not None:
                    parent.remove(el)
        main = doc.xpath("//main | //article")
        if main:
            doc = max(main, key=lambda e: len(e.text_content() or ""))
        else:
            body = doc.xpath("//body")
            if body:
                doc = body[0]
    # 图片本地化（保证 pandoc 能嵌入 docx）
    for img in doc.xpath("//img[@src]"):
        local = save_image(img.get("src"), base_url)
        if local:
            img.set("src", local)
    out = lhtml.tostring(doc, encoding="unicode", method="html")
    return ("<!DOCTYPE html><html><head><meta charset=\"utf-8\"></head><body>"
            + out + "</body></html>")


def main():
    ap = argparse.ArgumentParser(description="网页/HTML → A4 Word 文档")
    ap.add_argument("source", help="网页 URL 或本地 .html 文件路径")
    ap.add_argument("-o", "--output", help="输出 .docx 路径（默认 out/文件名.docx）")
    ap.add_argument("--keep-all", action="store_true", help="不做正文清洗，保留整页结构")
    a = ap.parse_args()

    for p in (PANDOC, TEMPLATE):
        if not p.exists():
            sys.exit(f"缺少 {p}，请先运行 make_template.py 并确认 pandoc 已就位")
    CACHE.mkdir(exist_ok=True)
    MEDIA.mkdir(exist_ok=True)
    OUTDIR.mkdir(exist_ok=True)

    src = a.source
    if src.startswith(("http://", "https://")):
        raw = fetch(src)
        base_url = src
        stem = (urlparse(src).netloc + urlparse(src).path).strip("/").replace("/", "_")
    else:
        f = Path(src).resolve()
        if not f.exists():
            sys.exit("找不到文件：" + str(f))
        raw = f.read_bytes()
        base_url = f.as_uri()
        stem = f.stem
    stem = re.sub(r'[\\/:*?"<>|]', "_", stem)[:80] or "webpage"

    cleaned = CACHE / (stem + ".clean.html")
    cleaned.write_text(clean(decode(raw), base_url, a.keep_all), encoding="utf-8")

    out = Path(a.output).resolve() if a.output else OUTDIR / (stem + ".docx")
    out.parent.mkdir(parents=True, exist_ok=True)
    exe = pandoc_exe()
    try:
        cmd = [str(exe), str(cleaned), "-f", "html", "-t", "docx",
               "--reference-doc=" + str(TEMPLATE), "--standalone", "-o", str(out)]
        r = subprocess.run(cmd, capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
    finally:
        release_pandoc(exe)
    if r.returncode != 0:
        sys.exit("pandoc 转换失败：" + (r.stderr or ""))
    print("完成：" + str(out))


if __name__ == "__main__":
    main()
