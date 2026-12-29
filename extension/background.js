// 框选内容 → A4 Word；网页版块 → 原样截图生成 A4 PDF（Chrome / Edge MV3）
// 依赖本机 http://127.0.0.1:8765 服务（双击 web2docx/start.bat 启动）

const API = 'http://127.0.0.1:8765';
const MENU_WORD = 'selection-to-a4';
const MENU_PDF = 'pick-block-pdf';
const MENU_MANUAL = 'manual-block-pdf';
const MENU_CONSOLE = 'open-console';

function ensureMenu() {
  chrome.contextMenus.removeAll(() => {
    chrome.contextMenus.create({
      id: MENU_WORD, title: '将框选内容转换成 A4 文档', contexts: ['selection']
    });
    chrome.contextMenus.create({
      id: MENU_PDF, title: '选择网页版块 → 原样生成 A4 PDF', contexts: ['page']
    });
    chrome.contextMenus.create({
      id: MENU_MANUAL, title: '手动框选/调整版块 → 生成 A4 PDF', contexts: ['page']
    });
    chrome.contextMenus.create({
      id: MENU_CONSOLE, title: '打开本地转换控制台', contexts: ['page']
    });
  });
}
ensureMenu();
chrome.runtime.onInstalled.addListener(ensureMenu);
chrome.runtime.onStartup.addListener(ensureMenu);

function badge(text, title) {
  chrome.action.setBadgeText({ text: text });
  chrome.action.setBadgeBackgroundColor({ color: text === '!' ? '#c0392b' : '#1d4ed8' });
  chrome.action.setTitle({ title: title });
  if (text !== '!') setTimeout(() => chrome.action.setBadgeText({ text: '' }), 5000);
}

// ---------- 注入函数 1：读取选区（用于 Word 路线） ----------
function readSelection() {
  const s = window.getSelection();
  if (!s || s.rangeCount === 0 || s.isCollapsed) return null;
  const box = document.createElement('div');
  for (let i = 0; i < s.rangeCount; i++) box.appendChild(s.getRangeAt(i).cloneContents());
  return { html: box.innerHTML, url: location.href, title: document.title || '框选内容' };
}

// ---------- 注入函数 2：自动找出"带框版块"并显示选择面板 ----------
function detectBlocks() {
  const old = document.getElementById('__a4_picker__');
  if (old) old.remove();
  document.querySelectorAll('.__a4_badge__').forEach(e => e.remove());
  document.querySelectorAll('[data-a4blk]').forEach(e => {
    e.removeAttribute('data-a4blk'); e.style.outline = '';
  });

  const transparent = /rgba\(0, 0, 0, 0\)|transparent/;
  const bodyBg = getComputedStyle(document.body).backgroundColor;
  const sw = ['borderTopWidth', 'borderRightWidth', 'borderBottomWidth', 'borderLeftWidth'];
  const sc = ['borderTopColor', 'borderRightColor', 'borderBottomColor', 'borderLeftColor'];
  const found = [];

  document.querySelectorAll('body *').forEach(el => {
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity) < 0.1) return;
    if (cs.position === 'fixed' || cs.position === 'sticky') return;
    const r = el.getBoundingClientRect();
    if (r.width < 260 || r.height < 140) return;
    if (r.width > innerWidth * 1.05 || r.height > 16000) return;

    let score = 0;
    const widths = sw.map(k => parseFloat(cs[k]) || 0);
    const hasBorder = widths.some((v, i) => v > 0 && !transparent.test(cs[sc[i]]));
    if (hasBorder) score += 3;
    if (cs.boxShadow && cs.boxShadow !== 'none') score += 2;
    if (parseFloat(cs.borderRadius) > 0) score += 1;
    const bg = cs.backgroundColor;
    if (bg && !transparent.test(bg) && bg !== bodyBg) score += 1;
    if (parseFloat(cs.paddingLeft) > 10 && parseFloat(cs.paddingTop) > 10) score += 1;
    if (score < 2) return;
    if (el.id === '__a4_picker__' || el.closest('#__a4_picker__')) return;
    found.push({ el, score, w: r.width, h: r.height,
                 text: (el.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 60) });
  });

  // 去重：被更大候选包含且尺寸接近的，去掉内层
  const kept = found.filter(a => !found.some(b =>
    b !== a && b.w >= a.w * 0.9 && b.h >= a.h * 0.9 &&
    b.el.contains(a.el) && (b.w * b.h) > (a.w * a.h) * 1.15));
  kept.sort((a, b) => (b.score - a.score) || (b.w * b.h - a.w * a.h));
  const list = kept.slice(0, 12);
  if (!list.length) return { count: 0 };

  list.forEach((it, i) => {
    it.el.setAttribute('data-a4blk', String(i));
    it.el.style.outline = '2px dashed rgba(29,78,216,.55)';
  });

  // 选择面板（fixed，不参与布局，检测已完成故不会被列为候选）
  const box = document.createElement('div');
  box.id = '__a4_picker__';
  box.style.cssText = 'position:fixed;top:16px;right:16px;width:340px;max-height:80vh;' +
    'overflow:auto;z-index:2147483647;background:#fff;border:1px solid #d1d5db;' +
    'border-radius:10px;box-shadow:0 8px 30px rgba(0,0,0,.18);padding:14px;' +
    'font:13px/1.6 "Microsoft YaHei",sans-serif;color:#1f2937';
  const head = document.createElement('div');
  head.style.cssText = 'font-weight:700;font-size:15px;color:#1e3a8a;margin-bottom:4px';
  head.textContent = '检测到 ' + list.length + ' 个带框版块';
  box.appendChild(head);
  const sub = document.createElement('div');
  sub.style.cssText = 'color:#6b7280;font-size:12px;margin-bottom:10px';
  sub.textContent = '点选一个版块 → 原样截图 → 自动排成 A4 PDF';
  box.appendChild(sub);

  list.forEach((it, i) => {
    const item = document.createElement('div');
    item.style.cssText = 'border:1px solid #e5e7eb;border-radius:6px;padding:8px 10px;' +
      'margin-bottom:6px;cursor:pointer';
    item.innerHTML = '<b style="color:#1d4ed8">[' + (i + 1) + ']</b> ' +
      Math.round(it.w) + '×' + Math.round(it.h) + ' px　' +
      '<span style="color:#6b7280">' + (it.text || '（图片/表格为主）').replace(/[<>&]/g, '') + '</span>';
    item.onmouseenter = () => { item.style.background = '#eff6ff'; };
    item.onmouseleave = () => { item.style.background = '#fff'; };
    item.onclick = () => {
      chrome.runtime.sendMessage({ type: 'pickBlock', id: i, title: document.title });
      box.remove();
    };
    const adjust = document.createElement('span');
    adjust.textContent = '调整边界';
    adjust.style.cssText = 'float:right;color:#1d4ed8;font-weight:600;margin-left:10px;cursor:pointer';
    adjust.onmouseenter = () => { adjust.style.color = '#1e40af'; };
    adjust.onmouseleave = () => { adjust.style.color = '#1d4ed8'; };
    adjust.onclick = e => {
      e.stopPropagation();
      box.remove();
      chrome.runtime.sendMessage({ type: 'adjustBlock', id: i, title: document.title });
    };
    item.appendChild(adjust);
    box.appendChild(item);
  });
  const manual = document.createElement('div');
  manual.textContent = '＋ 手动框选任意区域（含未识别版块）';
  manual.style.cssText = 'margin-top:10px;padding:9px;text-align:center;background:#ecfdf5;' +
    'border:1px solid #a7f3d0;border-radius:6px;color:#047857;cursor:pointer;font-weight:600';
  manual.onclick = () => {
    box.remove();
    chrome.runtime.sendMessage({ type: 'manualDraw', title: document.title });
  };
  box.appendChild(manual);
  const close = document.createElement('div');
  close.style.cssText = 'text-align:right;color:#9ca3af;cursor:pointer;font-size:12px;margin-top:6px';
  close.textContent = '关闭 ×';
  close.onclick = () => {
    box.remove();
    document.querySelectorAll('[data-a4blk]').forEach(e => {
      e.removeAttribute('data-a4blk'); e.style.outline = '';
    });
  };
  box.appendChild(close);
  document.body.appendChild(box);
  return { count: list.length };
}

// ---------- 注入函数 3：取所选版块的文档坐标，并撤掉高亮/面板 ----------
function getBlockRect(id) {
  const el = document.querySelector('[data-a4blk="' + id + '"]');
  if (!el) return null;
  document.querySelectorAll('[data-a4blk]').forEach(e => { e.style.outline = ''; });
  const p = document.getElementById('__a4_picker__');
  if (p) p.remove();
  // 临时隐藏页面上的浮动按钮/客服图标，避免逐屏截图后在每页重复出现
  window.__a4hidden__ = [];
  document.querySelectorAll('body *').forEach(e => {
    const cs = getComputedStyle(e);
    if ((cs.position === 'fixed' || cs.position === 'sticky') && cs.display !== 'none') {
      window.__a4hidden__.push([e, e.style.visibility]);
      e.style.visibility = 'hidden';
    }
  });
  const r = el.getBoundingClientRect();
  return { x: r.left + window.scrollX, y: r.top + window.scrollY,
           width: r.width, height: r.height, title: document.title || '网页版块' };
}

// ---------- 注入函数 4：恢复被临时隐藏的固定定位元素 ----------
function restoreFixed() {
  (window.__a4hidden__ || []).forEach(pair => {
    try { pair[0].style.visibility = pair[1]; } catch (e) { /* ignore */ }
  });
  window.__a4hidden__ = [];
}

// ---------- 注入函数 5：手动框选 / 调整边界 / 追加区域 ----------
function startManualPicker(initialRect) {
  document.querySelectorAll('#__a4_manual_overlay,#__a4_manual_sel,#__a4_manual_bar')
    .forEach(e => e.remove());
  document.querySelectorAll('.__a4_manual_handle').forEach(e => e.remove());

  // 隐藏浮动元素（若自动版块流程尚未隐藏）
  if (!window.__a4hidden__) {
    window.__a4hidden__ = [];
    document.querySelectorAll('body *').forEach(e => {
      const cs = getComputedStyle(e);
      if ((cs.position === 'fixed' || cs.position === 'sticky') && cs.display !== 'none') {
        window.__a4hidden__.push([e, e.style.visibility]);
        e.style.visibility = 'hidden';
      }
    });
  }

  let rect = initialRect ? { ...initialRect } : null;
  let baseRect = null, mode = initialRect ? 'adjust' : 'draw', drag = null;

  const overlay = document.createElement('div');
  overlay.id = '__a4_manual_overlay';
  overlay.style.cssText = 'position:fixed;inset:0;z-index:2147483646;' +
    'background:rgba(15,23,42,.16);cursor:crosshair';

  const sel = document.createElement('div');
  sel.id = '__a4_manual_sel';
  sel.style.cssText = 'position:fixed;z-index:2147483647;pointer-events:none;' +
    'border:2px solid #2563eb;background:rgba(37,99,235,.08);box-sizing:border-box';

  const bar = document.createElement('div');
  bar.id = '__a4_manual_bar';
  bar.style.cssText = 'position:fixed;top:12px;left:50%;transform:translateX(-50%);' +
    'z-index:2147483649;background:#fff;border:1px solid #d1d5db;border-radius:8px;' +
    'box-shadow:0 6px 24px rgba(0,0,0,.18);padding:10px 14px;' +
    'font:13px/1.5 "Microsoft YaHei",sans-serif;color:#1f2937;' +
    'display:flex;gap:10px;align-items:center;white-space:nowrap';
  const size = document.createElement('span');
  size.style.cssText = 'color:#6b7280;min-width:86px';
  bar.appendChild(size);
  const mkBtn = (text, bg) => {
    const b = document.createElement('button');
    b.textContent = text;
    b.style.cssText = 'background:' + bg + ';color:#fff;border:0;border-radius:5px;' +
      'padding:6px 12px;font:13px "Microsoft YaHei",sans-serif;cursor:pointer';
    return b;
  };
  const appendBtn = mkBtn('＋追加区域', '#059669');
  const redrawBtn = mkBtn('重新框选', '#6b7280');
  const genBtn = mkBtn('按此范围生成 A4 PDF', '#1d4ed8');
  const cancelBtn = mkBtn('取消', '#9ca3af');
  bar.appendChild(appendBtn); bar.appendChild(redrawBtn);
  bar.appendChild(genBtn); bar.appendChild(cancelBtn);

  const handles = [];
  ['nw', 'n', 'ne', 'e', 'se', 's', 'sw', 'w'].forEach(dir => {
    const h = document.createElement('div');
    h.className = '__a4_manual_handle';
    h.dataset.dir = dir;
    h.style.cssText = 'position:fixed;width:10px;height:10px;background:#fff;' +
      'border:2px solid #2563eb;z-index:2147483648;box-sizing:border-box;' +
      'cursor:' + (dir === 'n' || dir === 's' ? 'ns-resize' :
                   dir === 'e' || dir === 'w' ? 'ew-resize' :
                   dir === 'nw' || dir === 'se' ? 'nwse-resize' : 'nesw-resize');
    h.addEventListener('mousedown', ev => {
      if (!rect) return;
      ev.preventDefault(); ev.stopPropagation();
      drag = { type: 'resize', dir, sx: ev.clientX, sy: ev.clientY, orig: { ...rect } };
    });
    handles.push(h);
    document.body.appendChild(h);
  });
  document.body.appendChild(overlay);
  document.body.appendChild(sel);
  document.body.appendChild(bar);

  function render() {
    if (!rect) {
      sel.style.display = 'none';
      handles.forEach(h => { h.style.display = 'none'; });
      size.textContent = mode === 'append' ? '请框选追加区域' : '请拖拽框选';
      return;
    }
    const v = { x: rect.x - scrollX, y: rect.y - scrollY, w: rect.width, h: rect.height };
    sel.style.display = 'block';
    sel.style.left = v.x + 'px'; sel.style.top = v.y + 'px';
    sel.style.width = v.w + 'px'; sel.style.height = v.h + 'px';
    size.textContent = Math.round(rect.width) + '×' + Math.round(rect.height) + ' px';
    const pts = {
      nw: [v.x, v.y], n: [v.x + v.w / 2, v.y], ne: [v.x + v.w, v.y],
      e: [v.x + v.w, v.y + v.h / 2], se: [v.x + v.w, v.y + v.h],
      s: [v.x + v.w / 2, v.y + v.h], sw: [v.x, v.y + v.h], w: [v.x, v.y + v.h / 2]
    };
    handles.forEach(h => {
      const p = pts[h.dataset.dir];
      h.style.display = 'block';
      h.style.left = (p[0] - 5) + 'px'; h.style.top = (p[1] - 5) + 'px';
    });
  }

  function onDown(ev) {
    if (ev.button !== 0) return;
    ev.preventDefault();
    if (mode === 'append') {
      drag = { type: 'append', sx: ev.clientX, sy: ev.clientY };
    } else {
      drag = { type: 'draw', sx: ev.clientX, sy: ev.clientY };
      rect = null;
    }
  }
  function onMove(ev) {
    if (!drag) return;
    if (drag.type === 'draw' || drag.type === 'append') {
      rect = {
        x: Math.min(drag.sx, ev.clientX) + scrollX,
        y: Math.min(drag.sy, ev.clientY) + scrollY,
        width: Math.abs(ev.clientX - drag.sx),
        height: Math.abs(ev.clientY - drag.sy)
      };
    } else if (drag.type === 'resize') {
      let { x, y, width, height } = drag.orig;
      const dx = ev.clientX - drag.sx, dy = ev.clientY - drag.sy;
      if (drag.dir.includes('e')) width = Math.max(50, width + dx);
      if (drag.dir.includes('s')) height = Math.max(50, height + dy);
      if (drag.dir.includes('w')) {
        const right = x + width, nx = Math.min(x + dx, right - 50);
        x = nx; width = right - nx;
      }
      if (drag.dir.includes('n')) {
        const bottom = y + height, ny = Math.min(y + dy, bottom - 50);
        y = ny; height = bottom - ny;
      }
      rect = { x, y, width, height };
    }
    render();
  }
  function onUp() {
    if (!drag) return;
    if (drag.type === 'append' && rect && baseRect) {
      const x = Math.min(baseRect.x, rect.x), y = Math.min(baseRect.y, rect.y);
      const r = Math.max(baseRect.x + baseRect.width, rect.x + rect.width);
      const b = Math.max(baseRect.y + baseRect.height, rect.y + rect.height);
      rect = { x, y, width: r - x, height: b - y };
    }
    drag = null; mode = 'adjust'; baseRect = null;
    sel.style.opacity = '1';
    render();
  }
  function cleanup() {
    window.removeEventListener('mousemove', onMove);
    window.removeEventListener('mouseup', onUp);
    window.removeEventListener('scroll', render, true);
    window.removeEventListener('keydown', onKey);
    overlay.removeEventListener('mousedown', onDown);
    [overlay, sel, bar].forEach(e => e.remove());
    handles.forEach(e => e.remove());
  }
  function cancel() {
    cleanup();
    chrome.runtime.sendMessage({ type: 'manualCancel' });
  }
  function onKey(ev) { if (ev.key === 'Escape') cancel(); }

  overlay.addEventListener('mousedown', onDown);
  window.addEventListener('mousemove', onMove);
  window.addEventListener('mouseup', onUp);
  window.addEventListener('scroll', render, true);
  window.addEventListener('keydown', onKey);

  appendBtn.onclick = () => {
    if (!rect) return;
    baseRect = { ...rect }; mode = 'append';
    sel.style.opacity = '0.3';
    size.textContent = '请拖拽框选要追加的区域';
  };
  redrawBtn.onclick = () => { rect = null; baseRect = null; mode = 'draw'; sel.style.opacity = '1'; render(); };
  cancelBtn.onclick = cancel;
  genBtn.onclick = () => {
    if (!rect || rect.width < 10 || rect.height < 10) return;
    const out = { x: rect.x, y: rect.y, width: rect.width, height: rect.height };
    document.documentElement.setAttribute('data-a4-manual-rect', JSON.stringify(out));
    cleanup();
    chrome.runtime.sendMessage({ type: 'manualRect', rect: out, title: document.title });
  };
  render();
}

function readManualRect() {
  const raw = document.documentElement.getAttribute('data-a4-manual-rect');
  if (!raw) return null;
  document.documentElement.removeAttribute('data-a4-manual-rect');
  return JSON.parse(raw);
}

// ---------- CDP 截图：临时加高视口，一次截完整版块 ----------
// 不能用 captureBeyondViewport 大 clip —— Chrome 在真实窗口下会用当前视口
// 画面平铺填充超出视口的区域，造成内容重复且缺失。
function cdp(tabId, method, params) {
  return chrome.debugger.sendCommand({ tabId }, method, params || {});
}
async function evalJS(tabId, expression) {
  const r = await cdp(tabId, 'Runtime.evaluate', { expression, returnByValue: true });
  return r.result.value;
}
const sleep = ms => new Promise(r => setTimeout(r, ms));

async function captureBlock(tabId, rect) {
  await chrome.debugger.attach({ tabId }, '1.3');
  try {
    await cdp(tabId, 'Page.enable');
    await cdp(tabId, 'Runtime.enable');
    const base = await evalJS(tabId, '({vw:innerWidth,sx:scrollX,sy:scrollY})');
    // 宽度保持不变（避免响应式重排），只把视口加高到能容纳整个版块
    const newH = Math.min(9000, Math.ceil(rect.y + rect.height + 120));
    await cdp(tabId, 'Emulation.setDeviceMetricsOverride', {
      width: base.vw, height: newH, deviceScaleFactor: 1, mobile: false
    });
    // clip 使用文档坐标，先滚回顶部，避免用户停在页面中部导致截取偏移
    await evalJS(tabId, 'window.scrollTo(0,0)');
    await sleep(300);
    const res = await cdp(tabId, 'Page.captureScreenshot', {
      format: 'jpeg', quality: 92, fromSurface: true, captureBeyondViewport: false,
      clip: { x: rect.x, y: rect.y, width: rect.width, height: rect.height, scale: 2 }
    });
    if (!res || !res.data) throw new Error('截图失败');
    return [res.data];   // 一张完整长图，由服务端按 A4 高度自动分页
  } finally {
    try { await cdp(tabId, 'Emulation.clearDeviceMetricsOverride'); } catch (e) { /* ignore */ }
    try { await evalJS(tabId, 'window.scrollTo(' + base.sx + ',' + base.sy + ')'); } catch (e) { /* ignore */ }
    try { await chrome.debugger.detach({ tabId }); } catch (e) { /* ignore */ }
  }
}

async function handlePick(tabId, id) {
  badge('…', '正在按 A4 分页截图');
  try {
    const [{ result: rect }] = await chrome.scripting.executeScript({
      target: { tabId }, func: getBlockRect, args: [id]
    });
    if (!rect) throw new Error('版块已失效，请重新选择');
    const shots = await captureBlock(tabId, rect);
    const resp = await fetch(API + '/api/block-pdf', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ images: shots, name: rect.title, stitch: true })
    });
    const data = await resp.json();
    if (!data.ok) throw new Error(data.error || '服务端返回失败');
    await chrome.downloads.download({
      url: API + data.download, filename: data.name,
      conflictAction: 'uniquify', saveAs: false
    });
    badge('✓', '已生成 A4 PDF：' + data.name + '（整块截图，自动分页）');
  } catch (e) {
    console.error('[版块转A4 PDF]', e);
    badge('!', '生成失败：' + e.message + '；请先双击 start.bat 启动本地服务');
  } finally {
    try {
      await chrome.scripting.executeScript({ target: { tabId }, func: restoreFixed });
    } catch (e) { /* 页面可能已关闭 */ }
  }
}

async function enterManual(tabId, mode, id) {
  badge('…', '请在页面上框选或调整版块范围');
  try {
    let initial = null;
    if (mode === 'adjust') {
      const [{ result: r }] = await chrome.scripting.executeScript({
        target: { tabId }, func: getBlockRect, args: [id]
      });
      initial = r;
      if (!initial) throw new Error('版块已失效，请重新检测');
    }
    await chrome.scripting.executeScript({
      target: { tabId }, func: startManualPicker, args: [initial]
    });
    chrome.action.setTitle({
      title: '拖拽调整/框选范围；可追加区域；完成后点「按此范围生成 A4 PDF」'
    });
  } catch (e) {
    badge('!', '无法进入手动模式：' + e.message);
  }
}

async function handleManualPick(tabId, rect) {
  badge('…', '正在截取手动范围并排版 A4 PDF');
  try {
    const [{ result: saved }] = await chrome.scripting.executeScript({
      target: { tabId }, func: readManualRect
    });
    const box = saved ? { ...saved, title: (rect && rect.title) || '网页手动选区' } : rect;
    if (!box) throw new Error('没有读取到范围');
    const shots = await captureBlock(tabId, box);
    const resp = await fetch(API + '/api/block-pdf', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ images: shots, name: box.title || documentTitle(tabId), stitch: true })
    });
    const data = await resp.json();
    if (!data.ok) throw new Error(data.error || '服务端返回失败');
    await chrome.downloads.download({
      url: API + data.download, filename: data.name,
      conflictAction: 'uniquify', saveAs: false
    });
    badge('✓', '已生成 A4 PDF：' + data.name);
  } catch (e) {
    console.error('[手动范围转A4 PDF]', e);
    badge('!', '生成失败：' + e.message + '；请先双击 start.bat 启动本地服务');
  } finally {
    try {
      await chrome.scripting.executeScript({ target: { tabId }, func: restoreFixed });
    } catch (e) { /* 页面可能已关闭 */ }
  }
}

async function startPicker(tabId) {
  badge('…', '正在检测网页版块');
  try {
    const [{ result }] = await chrome.scripting.executeScript({
      target: { tabId }, func: detectBlocks
    });
    badge('', result && result.count
      ? '检测到 ' + result.count + ' 个带框版块，请在页面右上角选择'
      : '未检测到带框版块，可用右键菜单的框选转 A4 文档');
    chrome.action.setTitle({ title: result && result.count
      ? '检测到 ' + result.count + ' 个版块，请在页面右上角面板选择'
      : '未检测到带框版块' });
  } catch (e) {
    badge('!', '无法检测版块：' + e.message);
  }
}

chrome.runtime.onMessage.addListener((msg, sender) => {
  if (!msg || !sender.tab || !sender.tab.id) return;
  const tabId = sender.tab.id;
  if (msg.type === 'pickBlock') handlePick(tabId, msg.id);
  else if (msg.type === 'adjustBlock') enterManual(tabId, 'adjust', msg.id);
  else if (msg.type === 'manualDraw') enterManual(tabId, 'draw');
  else if (msg.type === 'manualRect') handleManualPick(tabId, msg.rect);
  else if (msg.type === 'manualCancel') {
    chrome.scripting.executeScript({ target: { tabId }, func: restoreFixed }).catch(() => {});
    badge('', '已取消手动框选');
  }
});

chrome.contextMenus.onClicked.addListener(async (info, tab) => {
  if (!tab || !tab.id) return;
  if (info.menuItemId === MENU_PDF) return startPicker(tab.id);
  if (info.menuItemId === MENU_MANUAL) return enterManual(tab.id, 'draw');
  if (info.menuItemId === MENU_CONSOLE) return chrome.tabs.create({ url: API });
  if (info.menuItemId !== MENU_WORD) return;

  badge('…', '正在把框选内容排成 A4 文档');
  try {
    const results = await chrome.scripting.executeScript({
      target: { tabId: tab.id }, func: readSelection
    });
    const sel = results && results[0] && results[0].result;
    if (!sel || !sel.html) throw new Error('没有读到选区内容');
    const resp = await fetch(API + '/api/selection', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ html: sel.html, url: sel.url, name: sel.title, compact: true })
    });
    const data = await resp.json();
    if (!data.ok) throw new Error(data.error || '服务端返回失败');
    await chrome.downloads.download({
      url: API + data.download, filename: data.name,
      conflictAction: 'uniquify', saveAs: false
    });
    badge('✓', '已生成 A4 文档：' + data.name);
  } catch (e) {
    console.error('[框选转A4]', e);
    badge('!', '转换失败：' + e.message + '；请先双击 start.bat 启动本地服务');
  }
});

chrome.action.onClicked.addListener(tab => { startPicker(tab.id); });
