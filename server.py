# -*- coding: utf-8 -*-
"""网页 → A4 Word 本地控制台（支持整页 / 网页框选内容 / 复制粘贴）。

启动： python server.py   （或双击 start.bat）
然后浏览器打开 http://127.0.0.1:8765
"""
import base64
import html as html_lib
import json
import re
import shutil
import subprocess
import sys
import threading
import webbrowser
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urljoin, urlparse

from lxml import html as lhtml

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
import web2docx as w  # noqa: E402 复用已验证的抓取/清洗/编码逻辑
from pdfutil import images_to_a4_pdf, stitched_screens_to_a4_pdf  # noqa: E402

PORT = 8765
OUTDIR = w.OUTDIR
CACHE = w.CACHE
BROWSER_WORKER = BASE / "browser-tools" / "browser_worker.js"


def run_browser_worker(payload: dict) -> dict:
    """调用本机 Edge/Chrome 完成检测或截图；仅用于跨浏览器 Web 版。"""
    node = shutil.which("node")
    if not node:
        raise RuntimeError("未找到 Node.js，请先安装 Node.js 22 或更高版本")
    if not BROWSER_WORKER.exists():
        raise RuntimeError("缺少浏览器组件：" + str(BROWSER_WORKER))
    r = subprocess.run(
        [node, str(BROWSER_WORKER)],
        input=json.dumps(payload, ensure_ascii=False),
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=150,
    )
    try:
        result = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        raise RuntimeError("浏览器组件异常：" + (r.stderr or r.stdout).strip()[-500:])
    if not result.get("ok"):
        raise RuntimeError(result.get("error") or "浏览器处理失败")
    return result


PAGE = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>网页转 A4 Word</title>
<style>
*{box-sizing:border-box}
body{margin:0;padding:32px 20px;background:#f5f7fa;color:#1f2937;
 font:15px/1.7 "Microsoft YaHei","微软雅黑",sans-serif}
.wrap{max-width:760px;margin:0 auto}
.card{background:#fff;border:1px solid #e5e7eb;border-radius:10px;padding:28px 30px;
 box-shadow:0 2px 10px rgba(0,0,0,.04);margin-bottom:18px}
h1{font-size:22px;margin:0 0 6px;color:#1e3a8a}
h2{font-size:16px;margin:0 0 14px;color:#1e3a8a}
.sub{color:#6b7280;font-size:13px;margin-bottom:24px}
label{display:block;font-weight:600;margin-bottom:8px}
input[type=text],textarea{width:100%;padding:11px 13px;border:1px solid #d1d5db;
 border-radius:6px;font-size:14px;font-family:inherit}
textarea{height:130px;resize:vertical}
input[type=text]:focus,textarea:focus{outline:none;border-color:#2563eb;box-shadow:0 0 0 3px #dbeafe}
.row{display:flex;gap:18px;align-items:center;margin:16px 0 22px;flex-wrap:wrap}
.row label{font-weight:400;margin:0;font-size:13px;color:#4b5563}
button{background:#1d4ed8;color:#fff;border:0;border-radius:6px;padding:11px 26px;
 font-size:15px;font-family:inherit;cursor:pointer}
button:hover{background:#1e40af}button:disabled{background:#93c5fd;cursor:wait}
.hint{font-size:12px;color:#9ca3af;margin-top:10px}
#msg,#msg2{margin-top:16px;padding:12px 14px;border-radius:6px;display:none;font-size:14px}
.ok{display:block!important;background:#ecfdf5;color:#065f46;border:1px solid #a7f3d0}
.err{display:block!important;background:#fef2f2;color:#991b1b;border:1px solid #fecaca}
.tip{font-size:13px;color:#4b5563}
code{display:block;background:#f3f4f6;border:1px solid #e5e7eb;border-radius:6px;
 padding:12px;margin:10px 0;word-break:break-all;font:12px/1.6 Consolas,monospace;color:#1f2937}
.step{margin:6px 0}
.bk{display:inline-block;background:#1d4ed8;color:#fff;padding:7px 14px;border-radius:6px;
 text-decoration:none;font-size:13px;margin:6px 8px 6px 0}
.bk.alt{background:#059669}
.hot{background:#fff7ed;border-left:3px solid #f59e0b;padding:10px 14px;margin-bottom:18px;font-size:13px}
</style></head><body><div class="wrap">
<div class="card" style="border-left:4px solid #059669">
 <h2>跨浏览器新版：网页版块 → 原样截图 A4 PDF</h2>
 <div class="step" style="margin-bottom:10px"><a class="bk alt" href="/web" target="_blank">打开跨浏览器版（Edge / Chrome / Firefox 均可）</a></div>
 <div class="tip">点浏览器里的扩展图标（或右键「选择网页版块 → 原样生成 A4 PDF」），程序会<b>自动找出页面上带边框、底色或阴影的版块并列出</b>；你点选其中一个，就把那一块<b>原样截图</b>，按 A4 比例自动分页生成 PDF —— 字体、配色、表格、图片、红头印章全部原样保留。内容较长时自动拆成多页 A4。</div>
</div>
<div class="card">
 <h1>网页 → A4 Word 文档</h1>
 <div class="sub">整页网址、网页上框选的内容、或复制的文字，都能一键生成按 A4 排版、可继续编辑的 Word 文档</div>
 <label for="src">网页地址 / 本地 .html 路径</label>
 <input id="src" type="text" placeholder="https://xxx.edu.cn/通知.html  或  D:\\材料\\汇报页.html">
 <div class="row">
   <label><input type="checkbox" id="keep"> 保留整页结构（不做正文清洗）</label>
   <label><input type="checkbox" id="compact"> 紧凑版式（尽量压成一张 A4）</label>
 </div>
 <button id="go" onclick="run()">生成 Word 文档</button>
 <div class="hint">成品同时保存在 out\\ 文件夹，采用 A4 参考模板（宋体小四、1.5 倍行距、自动页码）。</div>
 <div id="msg"></div>
</div>

<div class="card">
 <div class="hot"><b>只想要网页里的一部分？</b>用鼠标框选内容 → 点一下书签，直接下载选区内容的 A4 文档。</div>
 <div class="tip">
 <div class="step">1. 把下面<b>绿色链接拖到浏览器书签栏</b>（或复制代码手动新建书签，网址栏填这段代码）；</div>
 <div class="step">2. 在任意网页上<b>用鼠标选中想要的段落/表格</b>；</div>
 <div class="step">3. 点该书签 —— 只把选中的内容排成 A4 Word 并下载，原网页不跳转。</div>
 <a class="bk alt" href="BOOKMARKLET_SEL_HREF">拖我到书签栏：框选内容转 A4</a>
 <code>BOOKMARKLET_SEL_CODE</code>
 <div class="step">另附整页转换书签（不框选时点它，转当前整个网页）：</div>
 <a class="bk" href="BOOKMARKLET_HREF">拖我到书签栏：整页转 A4 Word</a>
 <div class="step">前提：本控制台保持运行（不要关闭黑色命令行窗口）。</div>
 </div>
</div>

<div class="card">
 <h2>或者：复制内容粘贴到这里</h2>
 <div class="tip">在网页上选中内容按 Ctrl+C，粘贴到下面，点按钮即可（书签被浏览器拦截时用这个）。</div>
 <textarea id="txt" placeholder="把复制的文字粘贴到这里…"></textarea>
 <div class="row"><label><input type="checkbox" id="compact2" checked> 紧凑版式（尽量压成一张 A4）</label></div>
 <button id="go2" onclick="runText()">用粘贴内容生成 A4 文档</button>
 <div id="msg2"></div>
</div>
</div>
<script>
function common(id){return document.getElementById(id)}
function done(msg,btn,d){
 btn.disabled=false;
 if(!d.ok){msg.className='err';msg.textContent=d.error;return;}
 msg.className='ok';msg.innerHTML='已生成：<b>'+d.name+'</b>（out\\\\ 文件夹），正在下载…';
 window.location='/download?f='+encodeURIComponent(d.name);
}
function run(){
  const src=common('src').value.trim(), msg=common('msg'), btn=common('go');
  if(!src){msg.className='err';msg.textContent='请先填写网址或 HTML 路径';return;}
  btn.disabled=true;btn.textContent='正在转换…';msg.className='';msg.style.display='none';
  fetch('/api/convert',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({source:src,keep_all:common('keep').checked,compact:common('compact').checked})})
   .then(r=>r.json()).then(d=>{btn.textContent='生成 Word 文档';done(msg,btn,d)})
   .catch(e=>{btn.disabled=false;btn.textContent='生成 Word 文档';
     msg.className='err';msg.textContent='请求失败：'+e;});
}
function runText(){
  const t=common('txt').value.trim(), msg=common('msg2'), btn=common('go2');
  if(!t){msg.className='err';msg.textContent='请先粘贴内容';return;}
  btn.disabled=true;btn.textContent='正在生成…';msg.className='';msg.style.display='none';
  fetch('/api/text',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({text:t,compact:common('compact2').checked})})
   .then(r=>r.json()).then(d=>{btn.textContent='用粘贴内容生成 A4 文档';done(msg,btn,d)})
   .catch(e=>{btn.disabled=false;btn.textContent='用粘贴内容生成 A4 文档';
     msg.className='err';msg.textContent='请求失败：'+e;});
}
</script></body></html>"""

BOOKMARKLET = ("javascript:(function(){var a=document.createElement('a');"
               "a.href='http://127.0.0.1:%d/convert?url='+encodeURIComponent(location.href);"
               "document.body.appendChild(a);a.click();})()" % PORT)

BOOKMARKLET_SEL = (
    "javascript:(function(){var s=window.getSelection();"
    "if(!s||s.isCollapsed){alert('请先用鼠标选中网页上想要的内容，再点这个书签');return;}"
    "var b=document.createElement('div');"
    "for(var i=0;i<s.rangeCount;i++){b.appendChild(s.getRangeAt(i).cloneContents());}"
    "var f=document.createElement('form');f.method='POST';f.target='_blank';"
    "f.action='http://127.0.0.1:%d/api/selection';f.style.display='none';"
    "function add(n,v){var t=document.createElement('textarea');t.name=n;t.value=v;f.appendChild(t);}"
    "add('html',b.innerHTML);add('url',location.href);add('name',document.title);"
    "document.body.appendChild(f);f.submit();})()" % PORT)


def safe_name(name: str, suffix: str = ".docx") -> str:
    name = Path(name).name
    name = re.sub(r'[\\/:*?"<>|]', "_", name).strip()
    if name.lower().endswith(suffix):
        name = name[:-len(suffix)]
    if not name:
        name = "webpage"
    return name[:80] + suffix


def compact_template() -> Path:
    """生成紧凑版 A4 模板：正文 10.5pt、1.25 倍行距、四边 2cm，尽量排进一张 A4。"""
    dest = CACHE / "compact-reference.docx"
    zin = zipfile.ZipFile(w.TEMPLATE)
    parts = {n: zin.read(n) for n in zin.namelist()}
    s = parts["word/styles.xml"].decode("utf-8")
    s = s.replace('<w:sz w:val="24" />', '<w:sz w:val="21" />')
    s = s.replace('w:line="360"', 'w:line="300"')
    parts["word/styles.xml"] = s.encode("utf-8")
    d = parts["word/document.xml"].decode("utf-8")
    d = d.replace('w:top="1418" w:right="1418" w:bottom="1418" w:left="1418"',
                  'w:top="1134" w:right="1134" w:bottom="1134" w:left="1134"')
    parts["word/document.xml"] = d.encode("utf-8")
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        for n, data in parts.items():
            z.writestr(n, data)
    return dest


def to_docx(html_text: str, out: Path, compact: bool = False) -> Path:
    """把完整 HTML 交给 pandoc + A4 参考模板，返回 docx 路径。"""
    for p in (w.PANDOC, w.TEMPLATE):
        if not p.exists():
            raise RuntimeError("缺少运行环境：" + str(p))
    cleaned = CACHE / ("_tmp_" + re.sub(r'\W+', '_', out.stem)[:40] + ".html")
    cleaned.write_text(html_text, encoding="utf-8")
    ref = compact_template() if compact else w.TEMPLATE
    exe = w.pandoc_exe()
    try:
        cmd = [str(exe), str(cleaned), "-f", "html", "-t", "docx",
               "--reference-doc=" + str(ref), "--standalone", "-o", str(out)]
        r = subprocess.run(cmd, capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
    finally:
        w.release_pandoc(exe)
    if r.returncode != 0:
        raise RuntimeError("pandoc 转换失败：" + (r.stderr or "").strip()[:400])
    return out


def wrap(body: str) -> str:
    return ('<!DOCTYPE html><html><head><meta charset="utf-8"></head><body>'
            + body + '</body></html>')


def convert(source: str, keep_all: bool = False, name: str | None = None,
            compact: bool = False) -> Path:
    """整页：复用 web2docx 的抓取/清洗/编码逻辑。"""
    if source.startswith(("http://", "https://")):
        raw = w.fetch(source)
        base_url = source
        u = urlparse(source)
        stem = (u.netloc + u.path).strip("/").replace("/", "_")
    else:
        f = Path(source).expanduser()
        if not f.exists():
            raise RuntimeError("找不到文件：" + str(f))
        raw = f.read_bytes()
        base_url = f.resolve().as_uri()
        stem = f.stem
    stem = re.sub(r'[\\/:*?"<>|]', "_", stem)[:80] or "webpage"
    return to_docx(w.clean(w.decode(raw), base_url, keep_all),
                   OUTDIR / safe_name(name or stem), compact)


def prepare_selection(fragment: str, source_url: str) -> str:
    """框选片段 → 干净 HTML：去脚本/控件、绝对化链接、图片本地化。"""
    if "<" not in fragment:
        paras = [p.strip() for p in re.split(r"\n\s*\n|\n", fragment) if p.strip()]
        return wrap("".join("<p>" + html_lib.escape(p) + "</p>" for p in paras))
    try:
        root = lhtml.fragment_fromstring(fragment, create_parent="div")
    except Exception:
        return wrap("<p>" + html_lib.escape(fragment) + "</p>")
    drop = {"script", "style", "noscript", "iframe", "form", "button",
            "input", "select", "textarea", "svg"}
    for el in list(root.iter()):
        if isinstance(el.tag, str) and el.tag.lower() in drop:
            parent = el.getparent()
            if parent is not None:
                parent.remove(el)
    if source_url.startswith("http"):
        for a in root.xpath("//a[@href]"):
            a.set("href", urljoin(source_url, a.get("href")))
        for img in root.xpath("//img[@src]"):
            local = w.save_image(img.get("src"), source_url)
            if local:
                img.set("src", local)
    return wrap(lhtml.tostring(root, encoding="unicode", method="html"))


def convert_selection(fragment: str, source_url: str, name: str | None = None,
                      compact: bool = True) -> Path:
    if not fragment.strip():
        raise RuntimeError("选区内容为空，请先选中网页上的内容")
    out = OUTDIR / safe_name(name or "选区内容")
    return to_docx(prepare_selection(fragment, source_url), out, compact)


def convert_text(text: str, name: str | None = None, compact: bool = True) -> Path:
    if not text.strip():
        raise RuntimeError("内容为空")
    lines = [x.strip() for x in text.splitlines() if x.strip()]
    body = "".join("<p>" + html_lib.escape(x) + "</p>" for x in lines)
    return to_docx(wrap(body), OUTDIR / safe_name(name or "粘贴内容"), compact)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        print("[%s] %s" % (self.log_date_time_string(), fmt % args))

    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Private-Network", "true")  # Chrome PNA 预检

    def _html(self, text, status=200):
        data = text.encode("utf-8")
        self.send_response(status)
        self._cors()
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _json(self, obj, status=200):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self._cors()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _file(self, path: Path, name: str | None = None):
        data = path.read_bytes()
        name = name or path.name
        self.send_response(200)
        self._cors()
        ctype = ("application/pdf" if name.lower().endswith(".pdf")
                 else "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Disposition",
                         "attachment; filename=\"out" + (".pdf" if ctype == "application/pdf" else ".docx")
                         + "\"; filename*=UTF-8''" + quote(name))
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.send_header("Access-Control-Allow-Methods", "POST, GET, OPTIONS")
        self.end_headers()

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        try:
            if u.path in ("/", "/index.html"):
                page = (PAGE.replace("BOOKMARKLET_SEL_HREF", BOOKMARKLET_SEL)
                            .replace("BOOKMARKLET_SEL_CODE", BOOKMARKLET_SEL)
                            .replace("BOOKMARKLET_HREF", BOOKMARKLET)
                            .replace("BOOKMARKLET_CODE", BOOKMARKLET))
                self._html(page)
            elif u.path == "/web":             # 跨浏览器版块截图控制台
                self._html((BASE / "web.html").read_text(encoding="utf-8"))
            elif u.path == "/convert":        # 整页书签一键转换
                url = q.get("url", [""])[0]
                if not url.startswith(("http://", "https://")):
                    return self._html("<h3>网址无效</h3>", 400)
                self._file(convert(url))
            elif u.path == "/download":
                fname = unquote(q.get("f", [""])[0])
                suffix = ".pdf" if fname.lower().endswith(".pdf") else ".docx"
                f = OUTDIR / safe_name(fname, suffix)
                if not f.exists():
                    return self._html("<h3>文件不存在</h3>", 404)
                self._file(f, f.name)
            elif u.path == "/health":
                self._json({"ok": True})
            else:
                self._html("<h3>404</h3>", 404)
        except Exception as e:
            print("转换出错：", e)
            if u.path == "/convert":
                self._html("<h3>转换失败：" + str(e) + "</h3>", 500)
            else:
                self._json({"ok": False, "error": str(e)}, 500)

    def _read_body(self):
        n = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(n).decode("utf-8", "replace")
        ct = self.headers.get("Content-Type", "")
        if "application/json" in ct:
            return json.loads(raw or "{}"), True
        return {k: v[0] for k, v in parse_qs(raw, keep_blank_values=True).items()}, False

    def do_POST(self):
        u = urlparse(self.path)
        try:
            body, is_json = self._read_body()
            if u.path == "/api/selection":       # 网页框选书签
                out = convert_selection(body.get("html", ""),
                                        body.get("url", ""),
                                        body.get("name") or None,
                                        compact=body.get("compact", "true") in
                                        (True, "true", "1", "on"))
                if is_json:
                    return self._json({"ok": True, "name": out.name,
                                       "download": "/download?f=" + quote(out.name)})
                return self._file(out)           # 表单提交 → 直接下载附件
            if u.path == "/api/text":
                out = convert_text(body.get("text", ""), body.get("name"),
                                   bool(body.get("compact", True)))
                return self._json({"ok": True, "name": out.name,
                                   "download": "/download?f=" + quote(out.name)})
            if u.path == "/api/web-detect":     # 跨浏览器版：检测版块 + 整页预览
                url = body.get("url", "").strip()
                if not url.startswith(("http://", "https://")):
                    raise RuntimeError("请输入以 http:// 或 https:// 开头的网址")
                return self._json(run_browser_worker({"action": "detect", "url": url}))
            if u.path == "/api/web-capture":    # 跨浏览器版：按坐标原样截图 → A4 PDF
                url = body.get("url", "").strip()
                rects = body.get("rects") or []
                if not url.startswith(("http://", "https://")):
                    raise RuntimeError("请输入以 http:// 或 https:// 开头的网址")
                if not isinstance(rects, list) or not rects:
                    raise RuntimeError("没有选择截图区域")
                clean_rects = []
                for rect in rects[:10]:
                    try:
                        clean_rects.append({
                            "x": max(0, float(rect["x"])), "y": max(0, float(rect["y"])),
                            "width": float(rect["width"]), "height": float(rect["height"]),
                        })
                    except (KeyError, TypeError, ValueError):
                        raise RuntimeError("截图区域坐标无效")
                result = run_browser_worker({"action": "capture", "url": url, "rects": clean_rects})
                imgs = [base64.b64decode(x["image"].split(",")[-1])
                        for x in result.get("images", []) if x.get("image")]
                if not imgs:
                    raise RuntimeError("没有收到截图")
                out = stitched_screens_to_a4_pdf(imgs, OUTDIR / safe_name(
                    body.get("name") or "网页版块", ".pdf"))
                return self._json({"ok": True, "name": out.name,
                                   "download": "/download?f=" + quote(out.name)})
            if u.path == "/api/block-pdf":       # 版块截图 → 每页 A4 的 PDF
                imgs = [base64.b64decode(x.split(",")[-1])
                        for x in body.get("images", []) if x]
                if not imgs:
                    raise RuntimeError("没有收到截图")
                build = stitched_screens_to_a4_pdf if body.get("stitch") else images_to_a4_pdf
                out = build(imgs, OUTDIR / safe_name(
                    body.get("name") or "网页版块", ".pdf"))
                return self._json({"ok": True, "name": out.name,
                                   "download": "/download?f=" + quote(out.name)})
            if u.path == "/api/convert":
                out = convert(body.get("source", "").strip(),
                              bool(body.get("keep_all")), body.get("name"),
                              bool(body.get("compact")))
                return self._json({"ok": True, "name": out.name,
                                   "download": "/download?f=" + quote(out.name)})
            self._json({"ok": False, "error": "未知接口"}, 404)
        except Exception as e:
            print("转换出错：", e)
            if u.path == "/api/selection" and not self.headers.get("Content-Type", "").count("json"):
                self._html("<h3>转换失败：" + str(e) + "</h3>", 500)
            else:
                self._json({"ok": False, "error": str(e)}, 500)


if __name__ == "__main__":
    OUTDIR.mkdir(exist_ok=True)
    CACHE.mkdir(exist_ok=True)
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    threading.Timer(0.8, lambda: webbrowser.open("http://127.0.0.1:%d" % PORT)).start()
    print("控制台已启动：http://127.0.0.1:%d" % PORT)
    print("保持本窗口开启；关闭窗口即停止服务。")
    srv.serve_forever()
