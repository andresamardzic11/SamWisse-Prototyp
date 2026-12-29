#!/bin/sh
# Eine Etappe: jedes vierte Bild ab $1 des gestreckten Films.  sh nacht.sh 1|3|2|4 AUSGABEORDNER
mkdir -p "$2"; for k in 0 1; do /root/bl/bin/python -W ignore render.py --out "$2" --device CPU --blend cache/nacht.blend --schnitt --start $1 --step 4 --res 1280 720 --spp 10 --shard $k/2 --threads 2 > "$2/log_$1_$k" 2>&1 & done; wait; ls "$2"/0*.png | wc -l; grep -h -i error "$2"/log_$1_* | head
