// 在网页主世界执行的带框版块检测函数（不能引用外部变量）
function detectPageBlocks() {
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
    found.push({
      x: r.left + scrollX, y: r.top + scrollY, width: r.width, height: r.height,
      score, text: (el.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 80),
      tag: el.tagName.toLowerCase()
    });
  });

  // 去掉被更大候选包含的重复内层
  const kept = found.filter(a => !found.some(b =>
    b !== a && b.width >= a.width * 0.9 && b.height >= a.height * 0.9 &&
    b.text && a.text && b.text.includes(a.text.slice(0, 20)) &&
    b.width * b.height > a.width * a.height * 1.15));
  kept.sort((a, b) => (b.score - a.score) || (b.width * b.height - a.width * a.height));
  return {
    title: document.title || '网页版块',
    pageWidth: Math.max(document.documentElement.scrollWidth, innerWidth),
    pageHeight: Math.max(document.documentElement.scrollHeight, innerHeight),
    blocks: kept.slice(0, 12).map((b, i) => ({ id: i, ...b }))
  };
}

module.exports = detectPageBlocks;
