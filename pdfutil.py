# -*- coding: utf-8 -*-
"""把一组 JPEG 截图合成为每页 A4 的 PDF（纯标准库，无第三方依赖）。

每张图片对应一页，等比缩放居中放入 A4 的内容区（四周 10mm 边距）。
"""
import io
import struct
from pathlib import Path

A4_W, A4_H = 595.28, 841.89   # A4，单位 pt
MARGIN = 28.35                # 10mm


def jpeg_size(data: bytes):
    """从 JPEG SOF 段读出宽高。"""
    i = 2
    n = len(data)
    while i < n - 8:
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        i += 2
        if marker in (0xD8, 0xD9, 0x01) or 0xD0 <= marker <= 0xD7:
            continue
        seg_len = struct.unpack(">H", data[i:i + 2])[0]
        if seg_len < 2:
            break
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
                      0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            h, w = struct.unpack(">HH", data[i + 3:i + 7])
            return w, h
        i += seg_len
    raise ValueError("无法解析 JPEG 尺寸")


def images_to_a4_pdf(images, out: Path):
    """images: [bytes]（JPEG），out: 输出 .pdf 路径。"""
    objects = []

    def add(body):
        objects.append(body)
        return len(objects)

    add(b"<< /Type /Catalog /Pages 2 0 R >>")
    pages_id = add(b"")            # 占位，最后填 Kids
    kids = []
    for data in images:
        w, h = jpeg_size(data)
        cw, ch = A4_W - 2 * MARGIN, A4_H - 2 * MARGIN
        s = min(cw / w, ch / h)
        dw, dh = w * s, h * s
        x, y = (A4_W - dw) / 2, (A4_H - dh) / 2
        content = ("q %.3f 0 0 %.3f %.3f %.3f cm /Im0 Do Q\n" % (dw, dh, x, y)).encode()
        cid = add(b"<< /Length %d >>\nstream\n" % len(content) + content + b"endstream")
        iid = add(("<< /Type /XObject /Subtype /Image /Width %d /Height %d "
                   "/ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode "
                   "/Length %d >>\nstream\n" % (w, h, len(data))).encode()
                  + data + b"\nendstream")
        pid = add(("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %.2f %.2f] "
                   "/Resources << /XObject << /Im0 %d 0 R >> >> /Contents %d 0 R >>"
                   % (A4_W, A4_H, iid, cid)).encode())
        kids.append(pid)

    objects[pages_id - 1] = ("<< /Type /Pages /Kids [%s] /Count %d >>"
                            % (" ".join("%d 0 R" % k for k in kids), len(kids))).encode()

    buf = io.BytesIO()
    buf.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for i, body in enumerate(objects, 1):
        offsets.append(buf.tell())
        buf.write(("%d 0 obj\n" % i).encode() + body + b"\nendobj\n")
    xref = buf.tell()
    buf.write(("xref\n0 %d\n" % (len(objects) + 1)).encode())
    buf.write(b"0000000000 65535 f \n")
    for off in offsets:
        buf.write(("%010d 00000 n \n" % off).encode())
    buf.write(("trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n"
               % (len(objects) + 1, xref)).encode())
    out.write_bytes(buf.getvalue())
    return out


def stitched_screens_to_a4_pdf(images, out: Path):
    """把多张"逐屏"截图先拼成一条长图，再按 A4 内容区高度切成 N 页。

    用于替代 captureBeyondViewport 大区域截图（Chrome 在真实窗口下会用
    当前视口画面平铺填充超出视口的 clip，造成内容重复且缺失）。
    """
    from PIL import Image  # 仅拼接模式需要，缺失时不影响其他功能
    parts = [Image.open(io.BytesIO(d)).convert("RGB") for d in images]
    w = max(p.width for p in parts)
    total_h = sum(p.height for p in parts)
    long = Image.new("RGB", (w, total_h), "white")
    y = 0
    for p in parts:
        if p.width != w:
            canvas = Image.new("RGB", (w, p.height), "white")
            canvas.paste(p, (0, 0))
            p = canvas
        long.paste(p, (0, y))
        y += p.height

    # 每页可容纳的长图像素高度：长图铺满 A4 内容宽时的对应高度
    slice_h = max(1, int(w * ((A4_H - 2 * MARGIN) / (A4_W - 2 * MARGIN))))
    slices = []
    for top in range(0, total_h, slice_h):
        bot = min(total_h, top + slice_h)
        buf = io.BytesIO()
        long.crop((0, top, w, bot)).save(buf, "JPEG", quality=92)
        slices.append(buf.getvalue())
    return images_to_a4_pdf(slices, out)
