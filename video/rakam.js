// node video/rakam.js <out folder> [t1 t2 ...]  -> every frame of video/v.html at 30 a second (or only the given seconds)
const {chromium} = require('playwright'), fs = require('fs'), path = require('path');
(async () => {
  const [out, ...at] = process.argv.slice(2), b = await chromium.launch();
  try {
    const open = async () => {
      const p = await b.newPage({viewport: {width: 1080, height: 1920}});
      p.on('pageerror', e => { console.error('page:', e.message); process.exit(1); });
      await p.goto('file://' + path.join(__dirname, 'v.html')); await p.waitForFunction('window.ready', null, {timeout: 30000}); return p;
    };
    const first = await open(), len = await first.evaluate('LEN');
    fs.writeFileSync(path.join(__dirname, 'cuts.json'), JSON.stringify({cuts: await first.evaluate('CUTS'), len, n: await first.evaluate('D.berita.length')}));
    const list = at.length ? at.map(x => Math.round(x * 30)) : [...Array(Math.round(len * 30)).keys()];
    let next = 0;
    await Promise.all([0, 1, 2, 3].map(async w => {
      const p = w ? await open() : first;
      while (next < list.length) { const i = list[next++]; await p.evaluate(t => seek(t), i / 30); await p.screenshot({path: path.join(out, String(i).padStart(4, '0') + '.jpg'), type: 'jpeg', quality: 95}); }
    }));
    console.log(list.length, 'frames,', len, 'seconds');
  } finally { await b.close(); }
})().catch(e => { console.error(e.message); process.exit(1); });
