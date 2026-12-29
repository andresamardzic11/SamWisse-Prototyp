#!/bin/sh
# Bilder + Ton -> Film.  sh film.sh BILDERORDNER AUSGABE.mp4 [WIEDERHOLUNGEN]   Dezentes Filmkorn und Randabdunklung kommen hier dazu.
# Bild und Ton werden vor dem Kodieren wiederholt, sonst entsteht an jeder Naht eine hoerbare Luecke.
set -e; D=$(dirname "$0"); N=${3:-1}
ffmpeg -v error -y -loop 1 -framerate 24 -start_number 1 -i "$1/%05d.png" -stream_loop $((N - 1)) -i "$D/ton/fallen_loop.wav" -vf "vignette=PI/5.5,noise=c0s=${KORN:-5}:c0f=t,format=yuv420p" -frames:v $((480 * N)) -t $((20 * N)) -c:v libx264 -crf ${CRF:-21} -preset slow -c:a aac -b:a 192k -movflags +faststart "$2"
