#!/bin/sh
# Bilder + Ton -> Film.  sh film.sh BILDERORDNER AUSGABE.mp4 [WIEDERHOLUNGEN]   Dezentes Filmkorn und Randabdunklung kommen hier dazu.
set -e; D=$(dirname "$0"); N=$(( ${3:-1} - 1 ))
ffmpeg -v error -y -framerate 24 -i "$1/%05d.png" -i "$D/ton/fallen_loop.wav" -vf "vignette=PI/5.5,noise=c0s=7:c0f=t,format=yuv420p" -frames:v 384 -c:v libx264 -crf ${CRF:-17} -preset slow -c:a aac -b:a 192k -shortest -movflags +faststart "$2.eins.mp4"
if [ $N -gt 0 ]; then ffmpeg -v error -y -stream_loop $N -i "$2.eins.mp4" -c copy -movflags +faststart "$2"; rm "$2.eins.mp4"; else mv "$2.eins.mp4" "$2"; fi
