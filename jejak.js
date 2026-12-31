// Kiraan lawatan tanpa nama: tiada nama, e-mel atau alamat IP disimpan.
{
const U = 'https://script.google.com/macros/s/AKfycbzB6MDvhiD4xvdb78rF9_XV-kqPc8qUGCDqskWnETbVmLKGfenvUT9AwF75Pkgdme6D/exec';
if (!/bot|crawl|spider|headless/i.test(navigator.userAgent) && /(^|\.)insepsi\.my$/.test(location.hostname)) {
  let id, fresh = 0;
  try { id = localStorage.getItem('insepsi-id'); if (!id) { fresh = 1; localStorage.setItem('insepsi-id', id = Array.from(crypto.getRandomValues(new Uint8Array(8)), x => x.toString(16).padStart(2, '0')).join('')); } } catch { id = 'x'; }
  const path = location.pathname, story = (path.match(/^\/b\/(\w+)/) || [])[1] || '';
  const page = story ? 'Pautan kongsi' : path.startsWith('/cari') ? 'Arkib' : path === '/' || path === '/index.html' ? 'Utama' : 'Lain';
  let from = ''; try { from = new URL(document.referrer).hostname.replace(/^www\./, ''); } catch {}
  if (/insepsi\.my$/.test(from)) from = 'insepsi.my';
  let view = 1, clicks = [], tags = [], shares = [], deep = 0, time = 0, since = document.hidden ? 0 : Date.now(), last = null;
  const title = n => (n?.closest('article,.slaid,main')?.querySelector('h2,h1')?.textContent || '').slice(0, 140);
  const scroll = () => { deep = Math.max(deep, Math.round(100 * Math.min(1, (scrollY + innerHeight) / document.documentElement.scrollHeight))); };
  addEventListener('scroll', scroll, {passive: true});
  addEventListener('click', e => {
    const k = e.target.closest('.kongsi'), a = e.target.closest('a'), s = e.target.closest('#salin,#lain');
    if (k) last = {i: k.dataset.i, t: title(k)};
    if (s && last) shares.push({...last, k: s.id});
    if (!a) return;
    if (a.dataset.k && last) shares.push({...last, k: a.dataset.k});
    else if (/[?&]q=%23/.test(a.href)) tags.push(decodeURIComponent(a.href.split('q=%23')[1].split('&')[0]));
    else if (/^https?:/.test(a.href) && a.hostname !== location.hostname && a.closest('article,.slaid,main') && !a.closest('.kredit,li')) clicks.push({i: story || a.closest('article,.slaid')?.querySelector('.kongsi')?.dataset.i || '', t: title(a)});
  }, true);
  const send = () => {
    if (since) { time += Date.now() - since; since = 0; }
    if (!view && !clicks.length && !tags.length && !shares.length && time < 10000) return;
    scroll();
    navigator.sendBeacon(U, new URLSearchParams({jenis: 'lawatan', id, baharu: view && fresh, lawatan: view, halaman: page, berita: story, dari: from, peranti: innerWidth < 661 ? 'Telefon' : innerWidth < 1025 ? 'Tablet' : 'Komputer',
      saat: Math.round(Math.min(time, 3600000) / 1000), skrol: deep, klik: JSON.stringify(clicks), tagar: JSON.stringify(tags), kongsi: JSON.stringify(shares)}));
    view = time = 0; clicks = []; tags = []; shares = [];
  };
  document.addEventListener('visibilitychange', () => { if (document.hidden) send(); else since = Date.now(); });
  addEventListener('pagehide', send);
}
}
