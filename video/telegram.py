"""python3 video/telegram.py <folder with the edition>  -> posts the video with its headlines, then the screenshot.
With the extra word gambar only the screenshot is posted."""
import glob, html, json, os, subprocess, sys
V = os.path.dirname(os.path.abspath(__file__)) + '/'; sys.path.insert(0, V + '../alat'); import tg
path, = glob.glob(sys.argv[1] + '/*.mp4'); gambar = glob.glob(sys.argv[1] + '/*.jpg')
D = json.loads(open(V + 'data.js').read().split('=', 1)[1])
e = lambda t: html.escape(t, quote=False)
masa = f"{e(D['hari'])}, {e(D['tarikh'])}"; top, end = f"<b>Kompilasi Insepsi</b>\n{masa}\n", '\nLebih banyak berita ringkas di insepsi.my'
lines = []
for x in D['berita']:  # Telegram allows 1024 characters
    l = '• ' + x['t'] + (' – ' + x['who'] if x['who'] else '')
    if len(top + '\n'.join(lines + [l]) + end) < 950: lines.append(l)
run = lambda *a: subprocess.run(a, check=True, capture_output=True).stdout
run('ffmpeg', '-y', '-loglevel', 'error', '-i', path, '-frames:v', '1', '-vf', 'scale=180:320', '-q:v', '3', V + 'a/kecil.jpg')
secs = round(float(run('ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path)))
ok = 'gambar' in sys.argv or tg.hantar('sendVideo', dict(caption=top + '\n' + '\n'.join(map(e, lines)) + '\n' + end, parse_mode='HTML', supports_streaming='true', width=1080, height=1920, duration=secs),
               [('video', path, 'video/mp4'), ('thumbnail', V + 'a/kecil.jpg', 'image/jpeg')])
if ok is False: sys.exit(1)  # the next start tries the whole edition again
if gambar: tg.hantar('sendPhoto', dict(caption=f'<b>Tajuk utama</b>\n{masa}\n\nBaca semua di insepsi.my', parse_mode='HTML', disable_notification='true'), [('photo', gambar[0], 'image/jpeg')])
