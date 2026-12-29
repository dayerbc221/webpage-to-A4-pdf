// 跨浏览器 Web 版的本地浏览器worker：检测版块 / 原样截图
// Python server.py 通过 stdin 传 JSON，stdout 返回 JSON
const fs = require('fs');
const path = require('path');
const puppeteer = require('puppeteer-core');
const detectPageBlocks = require('./detect_blocks');

function findBrowser() {
  const candidates = [
    process.env.EDGE_PATH,
    'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
    'C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe',
    'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
    'C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe',
    '/usr/bin/microsoft-edge', '/usr/bin/microsoft-edge-stable',
    '/usr/bin/google-chrome', '/usr/bin/google-chrome-stable',
    '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
  ].filter(Boolean);
  for (const p of candidates) {
    try { if (fs.existsSync(p)) return p; } catch (e) { /* ignore */ }
  }
  throw new Error('未找到 Edge/Chrome 浏览器，请安装 Edge 或设置 EDGE_PATH 环境变量');
}

async function captureRect(page, rect) {
  const client = await page.createCDPSession();
  const base = await page.evaluate(() => ({ vw: innerWidth, sx: scrollX, sy: scrollY }));
  const newH = Math.ceil(rect.y + rect.height + 120);
  if (newH > 9000) throw new Error('版块过高（超过 9000px），请用手动框选分成多个区域');
  await client.send('Emulation.setDeviceMetricsOverride', {
    width: base.vw, height: newH, deviceScaleFactor: 1, mobile: false
  });
  await page.evaluate(() => window.scrollTo(0, 0));
  await new Promise(r => setTimeout(r, 300));
  const shot = await client.send('Page.captureScreenshot', {
    format: 'jpeg', quality: 92, fromSurface: true, captureBeyondViewport: false,
    clip: { x: rect.x, y: rect.y, width: rect.width, height: rect.height, scale: 2 }
  });
  await client.send('Emulation.clearDeviceMetricsOverride');
  await page.evaluate(([sx, sy]) => window.scrollTo(sx, sy), [base.sx, base.sy]);
  return shot.data;
}

async function main() {
  const input = JSON.parse(fs.readFileSync(0, 'utf8') || '{}');
  const executablePath = findBrowser();
  let browser;
  try {
    browser = await puppeteer.launch({
      executablePath, headless: true,
      args: ['--no-sandbox', '--disable-dev-shm-usage', '--disable-gpu'],
      defaultViewport: { width: 1440, height: 900 }
    });
    const page = await browser.newPage();
    await page.setUserAgent('Mozilla/5.0 (Windows NT 10.0; Win64; x64) ' +
      'AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36');
    await page.goto(input.url, { waitUntil: 'networkidle2', timeout: 60000 });
    await new Promise(r => setTimeout(r, 1000));

    if (input.action === 'detect') {
      const info = await page.evaluate(detectPageBlocks);
      let preview = '';
      try {
        const shot = await page.screenshot({ fullPage: true, type: 'jpeg', quality: 55 });
        preview = 'data:image/jpeg;base64,' + Buffer.from(shot).toString('base64');
      } catch (e) {
        const shot = await page.screenshot({ type: 'jpeg', quality: 55 });
        preview = 'data:image/jpeg;base64,' + Buffer.from(shot).toString('base64');
      }
      return { ok: true, ...info, preview };
    }

    if (input.action === 'capture') {
      let rects = Array.isArray(input.rects) ? input.rects : [];
      if (!rects.length && input.rect) rects = [input.rect];
      if (!rects.length && input.block_id !== undefined) {
        const info = await page.evaluate(detectPageBlocks);
        const b = info.blocks.find(x => x.id === Number(input.block_id));
        if (!b) throw new Error('未找到指定版块，请重新检测');
        rects = [{ x: b.x, y: b.y, width: b.width, height: b.height }];
      }
      rects = rects.filter(r => r && r.width >= 10 && r.height >= 10);
      if (!rects.length) throw new Error('截图区域无效');
      const images = [];
      for (const rect of rects) {
        const image = await captureRect(page, rect);
        images.push({ image: 'data:image/jpeg;base64,' + image,
                      width: Math.round(rect.width * 2), height: Math.round(rect.height * 2) });
      }
      return { ok: true, images };
    }
    throw new Error('未知 action：' + input.action);
  } finally {
    if (browser) await browser.close();
  }
}

main().then(r => {
  process.stdout.write(JSON.stringify(r));
}).catch(e => {
  process.stdout.write(JSON.stringify({ ok: false, error: e.message || String(e) }));
  process.exitCode = 1;
});
