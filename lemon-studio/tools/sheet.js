/**
 * Contact sheet of every preset, drawn inside the page so one screenshot shows
 * the whole set. Used from the console / the CDP harness while art-directing.
 */
(async () => {
  const names = window.__lemon.PRESETS.map((p) => p.name);
  const colW = 360, colH = 240, cols = 4;
  const rows = Math.ceil(names.length / cols);
  const sheet = document.createElement('canvas');
  sheet.width = colW * cols;
  sheet.height = colH * rows;
  sheet.style.cssText =
    'position:fixed;inset:0;width:100vw;height:auto;z-index:9999;background:#000';
  document.body.appendChild(sheet);
  const ctx = sheet.getContext('2d');
  ctx.fillStyle = '#000';
  ctx.fillRect(0, 0, sheet.width, sheet.height);

  const src = document.getElementById('app');
  for (let i = 0; i < names.length; i++) {
    window.__lemon.applyPreset(names[i]);
    await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
    await new Promise((r) => setTimeout(r, 200));
    const x = (i % cols) * colW;
    const y = Math.floor(i / cols) * colH;
    // cover-fit the frame into the tile
    const scale = Math.max(colW / src.width, colH / src.height);
    const dw = src.width * scale, dh = src.height * scale;
    ctx.drawImage(src, x + (colW - dw) / 2, y + (colH - dh) / 2, dw, dh);
    ctx.fillStyle = 'rgba(0,0,0,0.55)';
    ctx.fillRect(x, y, colW, 22);
    ctx.fillStyle = '#8ef0c0';
    ctx.font = '12px monospace';
    ctx.fillText(names[i], x + 8, y + 15);
    ctx.strokeStyle = '#272c38';
    ctx.strokeRect(x + 0.5, y + 0.5, colW - 1, colH - 1);
  }
  return 'contact sheet: ' + names.length + ' presets';
})()
