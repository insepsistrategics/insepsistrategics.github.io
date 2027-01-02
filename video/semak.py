"""python3 video/semak.py <folder with the edition>  -> checks the finished video and screenshot before they may be posted.
Prints every fault found and exits 1, or prepares <folder>/data (headlines, cover, length) for video/telegram.py."""
import glob, json, os, re, shutil, subprocess, sys
V = os.path.dirname(os.path.abspath(__file__)) + '/'; O = sys.argv[1]; salah = []
def tamat():
    if salah:
        print('Check failed: ' + '; '.join(salah)); sys.exit(1)
run = lambda *a: subprocess.run(a, capture_output=True, text=True)
mp4, jpg = glob.glob(O + '/*.mp4'), glob.glob(O + '/*.jpg')
if len(mp4) != 1: salah.append('no video was made')
if len(jpg) != 1 or os.path.getsize(jpg[0]) < 50_000: salah.append('the screenshot is missing or empty')
tamat()
D = json.loads(open(V + 'data.js').read().split('=', 1)[1])
if len(D['berita']) < 3 or not all(x['t'].strip() for x in D['berita']): salah.append('fewer than 3 headlines')
mb = os.path.getsize(mp4[0]) / 1e6
if not 1 < mb < 48: salah.append(f'the file is {mb:.1f} MB (Telegram takes up to 50)')
p = json.loads(run('ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', mp4[0]).stdout or '{}')
S = {s['codec_type']: s for s in p.get('streams', [])}; secs = float(p.get('format', {}).get('duration', 0))
if (S.get('video', {}).get('width'), S.get('video', {}).get('height')) != (1080, 1920): salah.append('wrong picture size')
if 'audio' not in S: salah.append('no music')
if not 15 < secs < 90: salah.append(f'it lasts {secs:.0f} seconds')
# play all of it: damage, black stretches, a picture that stands still, silence
r = run('ffmpeg', '-v', 'info', '-nostats', '-i', mp4[0], '-vf', 'fps=10,scale=270:-1,blackdetect=d=1.5:pix_th=0.05:pic_th=0.995,freezedetect=n=0.0001:d=8', '-af', 'volumedetect', '-f', 'null', '-')
if r.returncode or re.search(r'Error|Invalid data|corrupt', r.stderr): salah.append('the file is damaged')
if 'black_start' in r.stderr: salah.append('part of it is black')
if 'freeze_start' in r.stderr: salah.append('the picture stands still')
m = re.search(r'max_volume: (\S+) dB', r.stderr)
if 'audio' in S and (not m or m[1] == '-inf' or float(m[1]) < -30): salah.append('the music is silent')
tamat()
os.makedirs(O + '/data', exist_ok=True); shutil.copy(V + 'data.js', O + '/data/data.js')
open(O + '/data/saat.txt', 'w').write(str(round(secs)))
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', mp4[0], '-frames:v', '1', '-vf', 'scale=180:320', '-q:v', '3', O + '/data/kecil.jpg'], check=True)
print(f'Check passed: {secs:.0f} seconds, {mb:.1f} MB, {len(D["berita"])} stories')
