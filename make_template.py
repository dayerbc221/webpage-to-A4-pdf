# -*- coding: utf-8 -*-
"""从 pandoc 自带 reference.docx 生成 A4 中文正式材料参考模板。

运行： python make_template.py
产出： A4-reference.docx
改版式时：修改下面 PAPER / FONT / STYLE 常量后重跑即可。
"""
import re
import subprocess
import sys
import zipfile
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
import web2docx as w  # noqa: E402 复用 pandoc 可执行副本逻辑
OUT = BASE / "A4-reference.docx"

# A4 = 11906 x 16838 twips；1cm = 567 twips
PAGE_W, PAGE_H = 11906, 16838
MARGIN = 1418          # 四边 2.5cm
HEADER_FOOTER = 720    # 页眉页脚 1.27cm

EA_FONT = "宋体"        # 正文东亚字体
ASCII_FONT = "Times New Roman"
HEAD_FONT = "黑体"      # 标题东亚字体
BODY_SZ = 24           # 小四 12pt（半点单位）

STYLE_TPL = """<w:style w:type="paragraph" w:styleId="{sid}">
    <w:name w:val="{name}" />
    <w:basedOn w:val="Normal" />
    <w:next w:val="Normal" />
    <w:qFormat />
    <w:pPr>
      <w:keepNext />
      <w:spacing w:before="{before}" w:after="{after}" w:line="360" w:lineRule="auto" />
      <w:ind w:firstLineChars="0" w:firstLine="0" />
      <w:jc w:val="{jc}" />
    </w:pPr>
    <w:rPr>
      <w:rFonts w:ascii="{ascii}" w:hAnsi="{ascii}" w:eastAsia="{ea}" />
      <w:b />
      <w:sz w:val="{sz}" /><w:szCs w:val="{sz}" />
    </w:rPr>
  </w:style>"""


def style(sid, name, sz, ea=HEAD_FONT, before=240, after=120, jc="left"):
    return STYLE_TPL.format(sid=sid, name=name, sz=sz, ea=ea,
                            ascii=ASCII_FONT, before=before, after=after, jc=jc)


def main():
    exe = w.pandoc_exe()
    try:
        raw = subprocess.run([str(exe), "--print-default-data-file", "reference.docx"],
                             capture_output=True, check=True).stdout
    finally:
        w.release_pandoc(exe)
    zin = zipfile.ZipFile(__import__("io").BytesIO(raw))
    parts = {n: zin.read(n) for n in zin.namelist()}

    # ---------- 1. 页面设置：A4 + 页边距 + 页码 ----------
    doc = parts["word/document.xml"].decode("utf-8")
    sect = ("<w:sectPr>\r\n"
            "      <w:footerReference w:type=\"default\" r:id=\"rIdPandocFooter\" />\r\n"
            f"      <w:pgSz w:w=\"{PAGE_W}\" w:h=\"{PAGE_H}\" />\r\n"
            f"      <w:pgMar w:top=\"{MARGIN}\" w:right=\"{MARGIN}\" w:bottom=\"{MARGIN}\""
            f" w:left=\"{MARGIN}\" w:header=\"{HEADER_FOOTER}\" w:footer=\"{HEADER_FOOTER}\" w:gutter=\"0\" />\r\n"
            "      <w:cols w:space=\"425\" />\r\n"
            "      <w:docGrid w:linePitch=\"312\" />\r\n"
            "      <w:footnotePr><w:numRestart w:val=\"eachSect\" /></w:footnotePr>\r\n"
            "    </w:sectPr>")
    doc = re.sub(r"<w:sectPr>.*?</w:sectPr>", sect, doc, flags=re.S)
    parts["word/document.xml"] = doc.encode("utf-8")

    # ---------- 2. 注册页脚部件 ----------
    rels = parts["word/_rels/document.xml.rels"].decode("utf-8")
    rels = rels.replace("</Relationships>",
                        '<Relationship Id="rIdPandocFooter" '
                        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" '
                        'Target="footer1.xml" /></Relationships>')
    parts["word/_rels/document.xml.rels"] = rels.encode("utf-8")

    ct = parts["[Content_Types].xml"].decode("utf-8")
    ct = ct.replace("</Types>",
                    '<Override PartName="/word/footer1.xml" '
                    'ContentType="application/vnd.openxmlformats-officedocument.'
                    'wordprocessingml.footer+xml" /></Types>')
    parts["[Content_Types].xml"] = ct.encode("utf-8")

    parts["word/footer1.xml"] = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\r\n'
        '<w:ftr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:p><w:pPr><w:jc w:val="center" /><w:spacing w:before="0" w:after="0" /></w:pPr>'
        '<w:fldSimple w:instr="PAGE"><w:r>'
        f'<w:rPr><w:rFonts w:ascii="{ASCII_FONT}" w:eastAsia="{EA_FONT}" />'
        '<w:sz w:val="18" /></w:rPr><w:t>1</w:t></w:r></w:fldSimple></w:p></w:ftr>'
    ).encode("utf-8")

    # ---------- 3. 全局默认字体与段落 ----------
    s = parts["word/styles.xml"].decode("utf-8")
    s = re.sub(
        r"(<w:rPrDefault>\s*<w:rPr>).*?(</w:rPr>\s*</w:rPrDefault>)",
        lambda m: m.group(1)
        + f'<w:rFonts w:ascii="{ASCII_FONT}" w:hAnsi="{ASCII_FONT}" '
          f'w:eastAsia="{EA_FONT}" w:cs="{ASCII_FONT}" />'
          f'<w:sz w:val="{BODY_SZ}" /><w:szCs w:val="{BODY_SZ}" />'
          '<w:lang w:val="en-US" w:eastAsia="zh-CN" w:bidi="ar-SA" />'
        + m.group(2),
        s, count=1, flags=re.S)
    s = s.replace('<w:spacing w:after="200" />',
                  '<w:spacing w:after="0" w:line="360" w:lineRule="auto" />', 1)

    # ---------- 4. 关键段落样式 ----------
    normal = ("<w:style w:type=\"paragraph\" w:default=\"1\" w:styleId=\"Normal\">"
              "    <w:name w:val=\"Normal\" />\r\n    <w:qFormat />\r\n"
              "    <w:pPr><w:spacing w:before=\"0\" w:after=\"0\" w:line=\"360\" w:lineRule=\"auto\" />"
              "<w:ind w:firstLineChars=\"200\" w:firstLine=\"480\" />"
              "<w:jc w:val=\"both\" /></w:pPr>\r\n"
              "    <w:rPr>"
              f"<w:rFonts w:ascii=\"{ASCII_FONT}\" w:hAnsi=\"{ASCII_FONT}\" w:eastAsia=\"{EA_FONT}\" />"
              f"<w:sz w:val=\"{BODY_SZ}\" /><w:szCs w:val=\"{BODY_SZ}\" />"
              "</w:rPr>\r\n  </w:style>")
    s = re.sub(r'<w:style w:type="paragraph" w:default="1" w:styleId="Normal">.*?</w:style>',
               normal, s, count=1, flags=re.S)

    title = ("<w:style w:type=\"paragraph\" w:styleId=\"Title\">"
             "    <w:name w:val=\"Title\" />\r\n    <w:basedOn w:val=\"Normal\" />"
             "\r\n    <w:next w:val=\"Normal\" />\r\n    <w:qFormat />\r\n"
             "    <w:pPr><w:keepNext /><w:spacing w:before=\"0\" w:after=\"360\" "
             "w:line=\"360\" w:lineRule=\"auto\" /><w:ind w:firstLineChars=\"0\" w:firstLine=\"0\" />"
             "<w:jc w:val=\"center\" /></w:pPr>\r\n"
             "    <w:rPr>"
             f"<w:rFonts w:ascii=\"{ASCII_FONT}\" w:hAnsi=\"{ASCII_FONT}\" w:eastAsia=\"{HEAD_FONT}\" />"
             "<w:b /><w:sz w:val=\"44\" /><w:szCs w:val=\"44\" /></w:rPr>\r\n  </w:style>")
    s = re.sub(r'<w:style w:type="paragraph" w:styleId="Title">.*?</w:style>',
               title, s, count=1, flags=re.S)

    heads = {
        "Heading1": ("heading 1", 32, 320, 160),   # 三号黑体 16pt
        "Heading2": ("heading 2", 28, 240, 120),   # 四号黑体 14pt
        "Heading3": ("heading 3", 24, 200, 100),   # 小四黑体 12pt
    }
    for sid, (name, sz, before, after) in heads.items():
        s = re.sub(r'<w:style w:type="paragraph" w:styleId="' + sid + r'">.*?</w:style>',
                   style(sid, name, sz, before=before, after=after),
                   s, count=1, flags=re.S)

    # 表格文字略小一号，避免宽表撑破 A4
    s = re.sub(r'<w:style w:type="table" w:styleId="Table">.*?</w:style>',
               "<w:style w:type=\"table\" w:styleId=\"Table\">"
               "<w:name w:val=\"Table\" /><w:qFormat />"
               "<w:rPr><w:rFonts w:ascii=\"Times New Roman\" w:eastAsia=\"宋体\" />"
               "<w:sz w:val=\"21\" /></w:rPr></w:style>",
               s, count=1, flags=re.S)
    parts["word/styles.xml"] = s.encode("utf-8")

    # ---------- 5. 字体表登记中文字体 ----------
    ft = parts["word/fontTable.xml"].decode("utf-8")
    add = "".join(
        f'<w:font w:name="{n}"><w:charset w:val="86" /><w:family w:val="auto" />'
        '<w:pitch w:val="variable" /></w:font>'
        for n in ["宋体", "黑体", "仿宋", "楷体", "Times New Roman"])
    ft = ft.replace("</w:fonts>", add + "</w:fonts>")
    parts["word/fontTable.xml"] = ft.encode("utf-8")

    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        for n, data in parts.items():
            z.writestr(n, data)
    print("已生成:", OUT)


if __name__ == "__main__":
    main()
