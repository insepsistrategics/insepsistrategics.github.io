// node shot_ringkas.js <page file or URL> <out folder>  -> one phone-sized picture, 1080 px wide, at most 1920 px tall:
// masthead, photo, main story and as many top headlines as fit.
// The file name keeps Edisi-Pagi/Edisi-Malam because the Drive script accepts only those names.
const {chromium} = require('playwright'), path = require('path');
(async () => {
  const [page = 'site/index.html', out = 'screenshots'] = process.argv.slice(2);
  const b = await chromium.launch();
  try {
    const p = await b.newPage({viewport: {width: 540, height: 960}, deviceScaleFactor: 2});
    await p.goto(/^https?:/.test(page) ? page : 'file://' + path.resolve(page), {timeout: 40000});
    await p.addStyleTag({content: `
      .pendapat,.bar,.ikon,#iklan,.langgan,.gambar,.kongsi,.kawal,.slaid~.slaid,.lead p,.feed p,footer p:not(.site):not(:last-child){display:none!important}
      .lead h2{font-size:31px}.isi{padding:18px 24px}
      img{height:240px}.feed{columns:1;padding:4px 24px 8px}
      article{padding:13px 0}article:last-child{border:0}h2{font-size:21px}:root{--T:88px;--j:32px}.meta{margin-top:5px}small{font-size:14px}
      .in{padding:14px 24px;flex-wrap:nowrap;align-items:center}.in p{white-space:nowrap;margin:0}`});
    const ok = await p.evaluate(async () => {
      const f = await Promise.all([400, 500, 800].map(w => document.fonts.load(w + ' 20px "Plus Jakarta Sans"')));
      await document.fonts.ready;
      const i = document.querySelector('.lead img'); if (i) await i.decode();
      const site = document.createElement('p'); site.className = 'site'; site.innerHTML = '<b>insepsi.my</b>'; document.querySelector('.in').prepend(site);
      const a = [...document.querySelectorAll('.feed article')];
      while (a.length > 1 && document.body.scrollHeight > 960) a.pop().remove();
      return f.every(x => x.length);
    });
    if (!ok) throw new Error('Plus Jakarta Sans did not load');
    const t = new Date(Date.now() + 8 * 3600e3), h = t.getUTCHours();
    const name = `Insepsi_${t.toISOString().slice(0, 10)}_Edisi-${h >= 4 && h < 16 ? 'Pagi' : 'Malam'}.jpg`;
    const tall = await p.evaluate(() => Math.ceil(document.body.getBoundingClientRect().height));
    await p.screenshot({path: path.join(out, name), clip: {x: 0, y: 0, width: 540, height: tall}, fullPage: true, type: 'jpeg', quality: 90});
    console.log(path.resolve(out, name), 'headlines:', await p.$$eval('h2', x => x.length), 'height:', tall * 2);
  } finally { await b.close(); }
})().catch(e => { console.error(e.message); process.exit(1); });
