#!/usr/bin/env bash
# Ein Befehl für alles: einrichten, Testbilder, Kosten ausrechnen, rendern, Ton dazu, fertiger Film.
#   bash film/barcelona/start.sh              rechnet mit 0.45 $ pro Stunde und höchstens 6 $ für das Rendern
#   bash film/barcelona/start.sh 0.38 5       Preis der Maschine pro Stunde, Obergrenze in $
#   bash film/barcelona/start.sh stop         hält alles an; dieselbe Zeile wie am Anfang macht später weiter
# Läuft im Hintergrund weiter, auch wenn der Browser zugeht. Stand der Dinge: Datei film/STATUS.txt
main() {
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd); TOP=$(dirname "$HERE"); ST="$TOP/STATUS.txt"; PIDF="$TOP/.start.pid"; LOG="$TOP/start.log"
say() { printf '%s\n' "$@" > "$ST.neu" && mv "$ST.neu" "$ST"; printf '%s  %s\n' "$(date +%H:%M)" "$1" >> "$LOG"; }
running() { [ -s "$PIDF" ] && kill -0 "$(cat "$PIDF")" 2> /dev/null; }
KEY="${W:-1920}x${H:-1080}, ${START:-1} bis ${END:-2880}"          # welcher Film: ist genau der schon fertig, wird er nicht noch einmal gemacht
ready_made() { [ -s "$TOP/FERTIG_barcelona.mp4" ] && [ "$(cat "$TOP/.fertig" 2> /dev/null)" = "$KEY" ] && [ -d "$TOP/frames/final_${W:-1920}x${H:-1080}" ]; }
watch_it() {
  echo; echo "Läuft im Hintergrund. Du kannst den Browser schließen, es geht trotzdem weiter."; echo "Später nachsehen: Datei STATUS.txt antippen, oder dieselbe Zeile noch einmal einfügen."; echo; last=""
  while running; do now=$(cat "$ST" 2> /dev/null); [ "$now" != "$last" ] && { echo "--- $(date +%H:%M)"; echo "$now"; last=$now; }; sleep 5; done
  echo "--- $(date +%H:%M)"; cat "$ST"
}
if [ "${1:-}" = stop ]; then
  if running; then P=$(cat "$PIDF"); kill -TERM -- "-$P" 2> /dev/null || kill "$P"; rm -f "$PIDF"; say "ANGEHALTEN. Fertige Bilder bleiben erhalten." "Weitermachen: genauso starten wie am Anfang."; cat "$ST"; else echo "Es läuft gerade nichts."; fi
  exit 0
fi
if [ "${1:-}" != --go ]; then
  QUIET=0; [ "${1:-}" = --still ] && { QUIET=1; shift; }          # --still: nur starten, nicht zuschauen (für START.ipynb)
  if ! running && ! ready_made; then say "Startet ..."; setsid nohup bash "$HERE/start.sh" --go "$@" >> "$LOG" 2>&1 < /dev/null & sleep 2; fi
  [ "$QUIET" = 1 ] || watch_it; exit 0
fi

# ---------------------------------------------------------------- ab hier im Hintergrund
shift; echo $$ > "$PIDF"; PRICE=${1:-0.45}; BUDGET=${2:-6}; MAXH=${MAXH:-11}; W=${W:-1920}; H=${H:-1080}; PLAN="plan_${W}x${H}.txt"; END=${END:-2880}; START=${START:-1}; N=$((END - START + 1)); PY="$TOP/.venv/bin/python"; cd "$TOP" || exit 1
[ -s .begin ] || date +%s > .begin; T0=$(cat .begin); export START END
calc() { awk "BEGIN{printf \"${2:-%.2f}\", $1}"; }
spent() { calc "($(date +%s) - $T0) / 3600 * $PRICE"; }
fail() { say "FEHLER: $1" "" "Letzte Meldungen:" "$(tail -n 12 "$2" 2> /dev/null)" "" "Schick mir am besten ein Foto davon. Zum Nochmal-Versuchen dieselbe Zeile wieder einfügen." "Wichtig: Die Maschine kostet weiter Geld, solange sie läuft."; rm -f "$PIDF"; exit 1; }
trap 'rm -f "$PIDF"' EXIT

command -v nvidia-smi > /dev/null && nvidia-smi -L > /dev/null 2>&1 || fail "Diese Maschine hat keine NVIDIA-Grafikkarte (oder ihr Treiber fehlt)." "$LOG"
CARD=$(nvidia-smi --query-gpu=name --format=csv,noheader | sort | uniq -c | sed 's/^ *//;s/^1 //' | tr '\n' ' '); FREE=$(df -Pk "$TOP" | awk 'NR==2{print int($4/1048576)}'); RAMG=$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo)
[ -d "$TOP/.venv" ] || [ "$FREE" -ge "${NEED:-12}" ] || fail "Zu wenig Speicherplatz: nur $FREE GB frei. Bitte beim Mieten 40 GB oder mehr einstellen." "$LOG"
[ "$RAMG" -ge "${NEEDRAM:-12}" ] || fail "Zu wenig Arbeitsspeicher: nur $RAMG GB frei. Bitte eine Maschine mit 32 GB RAM oder mehr mieten." "$LOG"

if [ ! -s cache/master.blend ] || [ ! -x "$PY" ]; then
  say "Schritt 1 von 4: Einrichten (5 bis 10 Minuten)" "Grafikkarte: $CARD"
  bash barcelona/gpu/setup.sh > setup.log 2>&1 || fail "Beim Einrichten ist etwas schiefgegangen." setup.log
fi

if [ ! -s "$PLAN" ]; then
  say "Schritt 2 von 4: Testbilder, damit Zeit und Kosten feststehen (etwa 5 Minuten)" "Grafikkarte: $CARD"
  for q in 24 96; do bash barcelona/gpu/benchmark.sh "$PRICE" "$W" "$H" "$q" > "bench_$q.log" 2>&1; [ -s "frames/benchmark_${W}x${H}_$q/seconds" ] || fail "Die Testbilder haben nicht geklappt." "bench_$q.log"; done
  A=$(cat "frames/benchmark_${W}x${H}_24/seconds"); B=$(cat "frames/benchmark_${W}x${H}_96/seconds")
  "$PY" - "$A" "$B" "$PRICE" "$BUDGET" "$MAXH" "$N" > "$PLAN" <<'PY' || fail "Der Plan ließ sich nicht ausrechnen." "$LOG"
import sys
a, b, price, budget, maxh, n = map(float, sys.argv[1:]); k = max((b - a) / 72, 0); base = max(a - 24 * k, .05); best = None
for spp in (128, 96, 64, 48, 32, 24, 16):      # die beste Qualität, die in Geld und Zeit passt
    h = (base + k * spp) * n / 3600 * 1.08
    if best is None or best[2] or best[3]: best = (spp, h, h * price > budget, h > maxh)
print(best[0], round(best[1], 2), round(best[1] * price, 2), int(best[2]), int(best[3]))
PY
fi
read -r SPP HOURS COST OVER LONG < "$PLAN"; NOTE=""; [ "$OVER" = 1 ] && NOTE="Achtung: teurer als deine Grenze von $BUDGET \$. Zum Anhalten: bash film/barcelona/start.sh stop"
JOB="$TOP/frames/final_${W}x${H}"; mkdir -p "$JOB"; FMT=PNG; [ -n "$(ls "$JOB" | grep -m1 '\.jpg$')" ] && FMT=JPEG; [ "$(df -Pk "$TOP" | awk 'NR==2{print int($4/1048576)}')" -lt "${BIG:-$((W > 2000 ? 100 : 26))}" ] && FMT=JPEG      # wenig Platz: Bilder kleiner speichern

# ---------------------------------------------------------------- rendern, dabei jede halbe Minute den Stand aufschreiben
FORMAT=$FMT bash barcelona/gpu/render_all.sh "$W" "$H" "$SPP" > render.log 2>&1 & R=$!; C0=$(ls "$JOB" | grep -c '^[0-9]*\.\(png\|jpg\)$'); S0=$(date +%s)
while kill -0 "$R" 2> /dev/null; do
  C=$(ls "$JOB" | grep -c '^[0-9]*\.\(png\|jpg\)$'); D=$((C - C0)); NOW=$(date +%s); LEFT=$HOURS; [ "$D" -ge 12 ] && LEFT=$(calc "($NOW - $S0) / $D * ($N - $C) / 3600" %.1f); L=$(ls -t "$JOB" | grep -m1 '^[0-9]*\.\(png\|jpg\)$')
  [ "$C" -ge "$N" ] && WHAT="Schritt 4 von 4: Film und Ton werden zusammengesetzt ($([ "$W" -gt 2600 ] && echo "etwa 40" || echo "etwa 10 bis 20") Minuten)" || WHAT="Schritt 3 von 4: Rendern   $C von $N Bildern ($((100 * C / N)) %)"
  [ -n "$L" ] && "$PY" -c "from PIL import Image; import sys; Image.open(sys.argv[1]).convert('RGB').resize((1280, 720)).save(sys.argv[2], quality=88)" "$JOB/$L" "$TOP/LETZTES_BILD.jpg" 2> /dev/null
  say "$WHAT" "Noch etwa $LEFT Stunden. Geschätzte Kosten insgesamt: $(calc "$(spent) + ${LEFT/,/.} * $PRICE") \$, bisher $(spent) \$" "Grafikkarte: $CARD, Qualität: ${W}x${H}, $SPP Strahlen pro Bildpunkt" "So sieht es gerade aus: Datei LETZTES_BILD.jpg antippen" ${NOTE:+"$NOTE"}
  sleep "${EVERY:-30}"
done
wait "$R"; F="output/barcelona_${W}x${H}.mp4"; [ "$N" -lt 2880 ] && F="output/piece_${START}-${END}_${W}x${H}.mp4"
[ -s "$F" ] || fail "Das Rendern ist stehen geblieben." render.log
mv "$F" "$TOP/FERTIG_barcelona.mp4"; ffmpeg -y -loglevel error -i FERTIG_barcelona.mp4 -c:v libx264 -preset medium -crf 25 -pix_fmt yuv420p -c:a copy -movflags +faststart FERTIG_klein.mp4 < /dev/null 2>> render.log || rm -f FERTIG_klein.mp4      # eine kleine Fassung zum Verschicken
echo "$KEY" > .fertig
say "FERTIG!" "" "1. Film herunterladen: Datei FERTIG_barcelona.mp4 ($(du -h FERTIG_barcelona.mp4 | cut -f1))$([ -s FERTIG_klein.mp4 ] && echo ", kleine Fassung zum Verschicken: FERTIG_klein.mp4 ($(du -h FERTIG_klein.mp4 | cut -f1))")" "2. Prüfen, ob der Film auf dem Handy läuft" "3. Danach die Maschine LÖSCHEN (Destroy), sonst kostet sie weiter Geld" "" "Bisher ungefähr $(spent) \$"
rm -f "$PIDF"; exit 0
}
main "$@"; exit
