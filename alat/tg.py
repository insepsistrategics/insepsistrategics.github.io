"""Posts to the Telegram channel. Needs TELEGRAM_TOKEN (from @BotFather) and TELEGRAM_CHAT (@channelname, its link or a -100... id)."""
import json, os, time, urllib.error, urllib.request, uuid


def saluran():
    c = os.environ['TELEGRAM_CHAT'].strip()
    if 't.me/' in c: return '@' + c.split('t.me/')[1].strip('/')
    return c if c.startswith(('@', '-')) else '-100' + c if c.isdigit() else '@' + c


def hantar(method, fields, files=()):
    """True: posted. False: refused, so nothing was posted. None: no clear answer; never repeated, as it may have been posted."""
    b = uuid.uuid4().hex
    body = b''.join(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in {'chat_id': saluran(), **fields}.items())
    for k, f, t in files:
        with open(f, 'rb') as h: raw = h.read()
        body += f'--{b}\r\nContent-Disposition: form-data; name="{k}"; filename="{os.path.basename(f)}"\r\nContent-Type: {t}\r\n\r\n'.encode() + raw + b'\r\n'
    body += f'--{b}--\r\n'.encode()
    url = os.environ.get('TELEGRAM_API', 'https://api.telegram.org') + f"/bot{os.environ['TELEGRAM_TOKEN'].strip()}/{method}"
    for n in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, body, {'Content-Type': 'multipart/form-data; boundary=' + b}), timeout=180) as r:
                print('Posted to Telegram, message', json.load(r)['result']['message_id'], method); return True
        except urllib.error.HTTPError as x:
            try: a = json.load(x)
            except ValueError: a = {}
            print('::warning::Telegram refused:', a.get('description', f'HTTP {x.code}'))
            if x.code in (400, 401, 403, 404) or n == 2: return False
            time.sleep(min(60, a.get('parameters', {}).get('retry_after', 10)))
        except (OSError, ValueError, KeyError) as x:
            print('::warning::Telegram gave no clear answer, so the post was not repeated:', type(x).__name__); return None
