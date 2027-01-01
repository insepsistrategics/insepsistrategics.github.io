#!/bin/bash
# bash video/buat.sh <date> <Pagi|Malam> <out folder>  -> the screenshot and the video of one edition
set -euo pipefail
hari=$1 ed=$2 out=$3; V=$(dirname "$0"); mkdir -p "$out"
node alat/tangkap.js index.html "$out"
python3 "$V/pilih.py" "$hari" "$ed"
f=$(mktemp -d); node "$V/rakam.js" "$f"; python3 "$V/muzik.py"
ffmpeg -y -loglevel error -framerate 30 -i "$f/%04d.jpg" -i "$V/muzik.wav" -c:v libx264 -preset medium -crf 23 -pix_fmt yuv420p \
  -colorspace bt709 -color_primaries bt709 -color_trc bt709 -vf scale=out_color_matrix=bt709:out_range=tv \
  -af volume=-2.8dB -c:a aac -b:a 192k -shortest -movflags +faststart "$out/Kompilasi-Insepsi_${hari}_$ed.mp4"
ls -l "$out"
