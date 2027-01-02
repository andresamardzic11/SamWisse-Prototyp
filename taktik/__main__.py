"""Kommandozeile:  python -m taktik <befehl> ...

Ablauf für einen Clip:
    python -m taktik detect    videos/clip.mp4 --run runs/clip --duration 120
    python -m taktik calibrate --run runs/clip
    python -m taktik analyze   --run runs/clip
    python -m taktik viewer    --run runs/clip
"""
from __future__ import annotations

import argparse


def main() -> None:
    ap = argparse.ArgumentParser(prog="taktik", description="Taktiktafel aus Veo-Panoramavideos")
    sub = ap.add_subparsers(dest="cmd", required=True)

    d = sub.add_parser("detect", help="Schritt 1+2: Spieler erkennen und tracken")
    d.add_argument("video")
    d.add_argument("--run", required=True, help="Ausgabeordner, z. B. runs/clip1")
    d.add_argument("--fps", type=float, default=5.0, help="Abtastrate (Standard 5)")
    d.add_argument("--start", type=float, default=0.0, help="Startzeit in s")
    d.add_argument("--duration", type=float, default=None, help="Länge in s (Standard: bis Ende)")
    d.add_argument("--model", default="yolo11s.pt", help="YOLO-Gewichte (yolo11n.pt ist schneller)")
    d.add_argument("--imgsz", type=int, default=1280, help="Eingabegröße pro Kachel")
    d.add_argument("--conf", type=float, default=0.2)
    d.add_argument("--tiles", default="auto", help='"auto", "1x1" (keine) oder z. B. "3x1"')
    d.add_argument("--device", default="auto", help='"auto", "0" (GPU) oder "cpu"')
    d.add_argument("--half", action="store_true", help="FP16 (auf GTX 16xx erst testen!)")
    d.add_argument("--no-preview", action="store_true", help="kein Kontrollvideo schreiben")
    d.add_argument("--layout", default="auto", choices=["auto", "stacked", "single"],
                   help='"stacked" = Veo-Rohformat (2 Linsen übereinander), "single" = ein Bild')

    c = sub.add_parser("calibrate", help="Schritt 5: Feldpunkte anklicken")
    c.add_argument("--run", required=True)
    c.add_argument("--time", type=float, default=None, help="Zeitpunkt des Standbilds (s)")
    c.add_argument("--length", type=float, default=105.0, help="Feldlänge in m")
    c.add_argument("--width", type=float, default=68.0, help="Feldbreite in m")
    c.add_argument("--display-width", type=int, default=1800, help="Fensterbreite in Pixeln")
    c.add_argument("--mode", default="auto",
                   help='"auto" (empfohlen), "homography", "camera-cyl", "camera-equi"')
    c.add_argument("--fixed-size", action="store_true",
                   help="Feldgröße nicht schätzen, sondern --length/--width verwenden")
    c.add_argument("--image", default=None, help="Standbild statt Videoframe verwenden")
    c.add_argument("--view", type=int, default=None,
                   help="Linse bei Veo-Rohformat: 0 = oben (linke Hälfte), 1 = unten (rechte Hälfte)")
    c.add_argument("--edit", action="store_true", help="vorhandene Klicks laden und korrigieren")
    c.add_argument("--points", default=None, help="Klicks aus JSON laden statt Fenster")

    a = sub.add_parser("analyze", help="Schritt 3: aufs Feld umrechnen + Teams trennen")
    a.add_argument("--run", required=True)
    a.add_argument("--no-preview", action="store_true")
    a.add_argument("--snapshot", type=float, default=None, help="Zeitpunkt für board.png (s)")

    v = sub.add_parser("viewer", help="Schritt 7: Taktiktafel als HTML erzeugen")
    v.add_argument("--run", required=True)
    v.add_argument("--title", default=None)

    e = sub.add_parser("export", help="Export ins pitch-replay-Format (Viewer, Statistiken, MP4)")
    e.add_argument("--run", required=True)
    e.add_argument("--out", default=None, help="Zielordner (Standard: <run>/pitch_replay)")
    e.add_argument("--home-attacks", default="auto", choices=["auto", "left", "right", "none"],
                   help="Spielrichtung von Team A (auto: rechts, nur für Clips bis zur Halbzeit)")
    e.add_argument("--home-name", default="Team A")
    e.add_argument("--away-name", default="Team B")
    e.add_argument("--no-video", action="store_true",
                   help="kein source.mp4 schreiben (dann kein --side-by-side möglich)")

    args = ap.parse_args()
    if args.cmd == "detect":
        from . import detect_track

        detect_track.run(args.video, args.run, fps=args.fps, start=args.start, duration=args.duration,
                         model=args.model, imgsz=args.imgsz, conf=args.conf, tiles=args.tiles,
                         device=args.device, half=args.half, preview=not args.no_preview,
                         layout=args.layout)
    elif args.cmd == "calibrate":
        from . import calibrate

        calibrate.run(args.run, t=args.time, length=args.length, width=args.width,
                      display_width=args.display_width, points_file=args.points, mode=args.mode,
                      edit=args.edit, fit_size=not args.fixed_size, image=args.image, view=args.view)
    elif args.cmd == "analyze":
        from . import analyze

        analyze.run(args.run, preview=not args.no_preview, snapshot_time=args.snapshot)
    elif args.cmd == "viewer":
        from . import viewer

        viewer.run(args.run, title=args.title)
    elif args.cmd == "export":
        from . import export_pitch_replay

        export_pitch_replay.run(args.run, args.out, home_attacks=args.home_attacks,
                                home_name=args.home_name, away_name=args.away_name,
                                source_video=not args.no_video)


if __name__ == "__main__":
    main()
