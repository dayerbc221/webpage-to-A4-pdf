const puppeteer = require('../browser-tools/node_modules/puppeteer-core');
const fs = require('fs');
const path = require('path');

(async () => {
  const executablePath = [
    process.env.EDGE_PATH,
    'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
    'C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe',
    'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe'
  ].filter(Boolean).find(p => fs.existsSync(p));
  const browser = await puppeteer.launch({
    executablePath, headless: true,
    args: ['--no-sandbox', '--disable-dev-shm-usage'],
    defaultViewport: { width: 1440, height: 1100 }
  });
  try {
    const page = await browser.newPage();
    await page.goto('http://127.0.0.1:8765/web', { waitUntil: 'networkidle2' });
    await page.type('#url', 'http://127.0.0.1:8766/sample_page.html');
    await page.click('#detect');
    await page.waitForSelector('.block-item', { timeout: 150000 });
    const count = await page.$$eval('.block-item', els => els.length);
    await page.click('.block-item');
    const first = await page.$eval('#selectionInfo', el => el.textContent);
    await page.click('#appendMode');
    const box = await page.$eval('#stage', el => {
      const r = el.getBoundingClientRect();
      return { x: r.left, y: r.top, width: r.width, height: r.height };
    });
    await page.mouse.move(box.x + box.width * 0.78, box.y + box.height * 0.72);
    await page.mouse.down();
    await page.mouse.move(box.x + box.width * 0.96, box.y + box.height * 0.92, { steps: 8 });
    await page.mouse.up();
    const appended = await page.$eval('#selectionInfo', el => el.textContent);
    await page.click('#generate');
    await page.waitForSelector('#downloadLink', { visible: true, timeout: 150000 });
    const download = await page.$eval('#downloadLink', el => ({ text: el.textContent, href: el.href }));
    await page.screenshot({ path: path.join(__dirname, 'web-ui.png'), fullPage: false });
    console.log(JSON.stringify({ ok: true, count, first, appended, download }, null, 2));
  } finally {
    await browser.close();
  }
})().catch(e => { console.error(e); process.exitCode = 1; });
