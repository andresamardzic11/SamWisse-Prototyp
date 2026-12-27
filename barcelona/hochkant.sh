#!/usr/bin/env bash
# Hochkant-Fassung (1080x1920) für TikTok und Instagram. Der Ausschnitt folgt den Höhepunkten: Schweißer, Turmspitze, Lichterbaum, Torre Glòries, Flugzeug.
#   bash barcelona/hochkant.sh FERTIG_barcelona.mp4 [barcelona_hochkant.mp4]
set -euo pipefail
FILM=$1; ZIEL=${2:-$(dirname "$1")/barcelona_hochkant.mp4}; CRF=${CRF:-20}; GROSS=${GROSS:-1080:1920}
MITTE="0.5+0.19*exp(-pow((t-28.9)/0.75,2))+0.26*exp(-pow((t-52.5)/1.9,2))-0.22*exp(-pow((t-66.4)/0.8,2))-0.10*exp(-pow(t-80.7,2))+0.07*exp(-pow((t-82.7)/0.6,2))-0.14*exp(-pow((t-100.3)/0.7,2))"
ffmpeg -y -v error -stats -i "$FILM" -ss "${AB:-1.2}" -vf "crop=2*trunc(ih*9/32):ih:'iw*($MITTE)-ow/2':0,scale=$GROSS:flags=lanczos" -af "afade=t=in:st=${AB:-1.2}:d=0.4" -c:v libx264 -preset medium -crf "$CRF" -pix_fmt yuv420p -c:a aac -b:a 256k -movflags +faststart "$ZIEL" < /dev/null
echo "fertig: $ZIEL"
