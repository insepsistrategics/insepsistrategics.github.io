"""python3 video/telegram.py <video.mp4>  -> posts the edition to the Telegram channel, with its headlines as caption.

Needs TELEGRAM_TOKEN (from @BotFather) and TELEGRAM_CHAT (@channelname or a -100... id) in the environment."""
import html, json, os, subprocess, sys, time, urllib.error, urllib.request, uuid
V = os.path.dirname(os.path.abspath(__file__)) + '/'; path = sys.argv[1]
token, chat = os.environ['TELEGRAM_TOKEN'].strip(), os.environ['TELEGRAM_CHAT'].strip()
if chat.startswith(('https://t.me/', 't.me/')): chat = '@' + chat.split('t.me/')[1].strip('/')
elif not chat.startswith(('@', '-')): chat = '@' + chat if not chat.isdigit() else '-100' + chat
D = json.loads(open(V + 'data.js').read().split('=', 1)[1])
e = lambda t: html.escape(t, quote=False)
top, end = f"<b>Kompilasi Insepsi</b>\n{e(D['hari'])}, {e(D['tarikh'])}\n", '\nLebih banyak berita ringkas di insepsi.my'
lines = []
for x in D['berita']:  # Telegram allows 1024 characters
    l = '• ' + x['t'] + (' – ' + x['who'] if x['who'] else '')
    if len(top + '\n'.join(lines + [l]) + end) < 950: lines.append(l)
caption = top + '\n' + '\n'.join(map(e, lines)) + '\n' + end
run = lambda *a: subprocess.run(a, check=True, capture_output=True).stdout
run('ffmpeg', '-y', '-loglevel', 'error', '-i', path, '-frames:v', '1', '-vf', 'scale=180:320', '-q:v', '3', V + 'a/kecil.jpg')
secs = round(float(run('ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path)))
fields = dict(chat_id=chat, caption=caption, parse_mode='HTML', supports_streaming='true', width=1080, height=1920, duration=secs)
b = uuid.uuid4().hex; body = b''.join(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in fields.items())
for k, f, t in (('video', path, 'video/mp4'), ('thumbnail', V + 'a/kecil.jpg', 'image/jpeg')):
    body += f'--{b}\r\nContent-Disposition: form-data; name="{k}"; filename="{os.path.basename(f)}"\r\nContent-Type: {t}\r\n\r\n'.encode() + open(f, 'rb').read() + b'\r\n'
body += f'--{b}--\r\n'.encode()
url = os.environ.get('TELEGRAM_API', 'https://api.telegram.org') + f'/bot{token}/sendVideo'
for n in range(3):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, body, {'Content-Type': 'multipart/form-data; boundary=' + b}), timeout=180) as r: ok = json.load(r)
        print('Posted to Telegram, message', ok['result']['message_id']); break
    except urllib.error.HTTPError as x:  # a clear refusal: nothing was posted, so trying again is safe
        try: a = json.load(x)
        except ValueError: a = {}
        why = a.get('description', f'HTTP {x.code}'); print('Telegram refused:', why)
        if x.code in (400, 401, 403, 404) or n == 2: sys.exit(1)
        time.sleep(min(60, a.get('parameters', {}).get('retry_after', 10)))
    except (OSError, ValueError, KeyError) as x:  # no clear answer: it may have been posted, and a second copy is worse than a gap
        print('::warning::Telegram gave no clear answer, so the post was not repeated:', type(x).__name__); break
