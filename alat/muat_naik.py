"""python3 drive_upload.py <Apps Script /exec URL> <screenshot.jpg>  -> saves it in the Drive folder"""
import base64, json, os, sys, urllib.request
url, path = sys.argv[1:3]
with open(path, "rb") as f:
    raw = f.read()
body = json.dumps({"name": os.path.basename(path), "data": base64.b64encode(raw).decode()}).encode()
with urllib.request.urlopen(urllib.request.Request(url, body, {"Content-Type": "application/json"}), timeout=90) as r:
    text = r.read().decode("utf-8", "replace")
try:
    ok = json.loads(text)["size"] == len(raw)
except (ValueError, KeyError, TypeError):
    ok = False
if not ok:
    sys.exit("Drive did not confirm the upload: " + text[:300])
print("Saved to Drive:", os.path.basename(path))
