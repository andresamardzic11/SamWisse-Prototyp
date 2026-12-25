"""Anzeige für START.ipynb: startet start.sh und zeigt darunter den Stand, das letzte Bild und am Ende die Knöpfe zum Herunterladen.
Die Anzeige läuft nebenher, das graue Feld ist sofort wieder frei. Darum gehen Nachsehen und Anhalten jederzeit. (Zwei Dollarzeichen in einer Zeile hält Jupyter für eine Formel.)"""
import base64, html, os, subprocess, threading, time
from datetime import datetime, timezone
from IPython.display import HTML, display

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); TOP = os.path.dirname(KIT); HIER = os.getcwd(); runde = 0
KNOPF = 'display:block;max-width:560px;box-sizing:border-box;margin:12px 0;padding:16px;border-radius:12px;background:#e8590c;color:#fff;font-size:18px;font-weight:600;text-align:center;text-decoration:none'


def lies(name, art='r'):
    try:
        with open(os.path.join(TOP, name), art, **({} if 'b' in art else dict(encoding='utf-8', errors='replace'))) as f: return f.read()
    except OSError: return '' if art == 'r' else b''


def uhr():
    try: from zoneinfo import ZoneInfo; return datetime.now(ZoneInfo('Europe/Berlin')).strftime('%H:%M Uhr')
    except Exception: return datetime.now(timezone.utc).strftime('%H:%M Uhr (UTC)')


def seite():
    kopf, _, rest = (lies('STATUS.txt').strip() or 'Startet ...').replace('$', 'Dollar').partition('\n'); fertig = kopf.startswith('FERTIG'); ende = fertig or kopf.startswith(('FEHLER', 'ANGEHALTEN'))
    s = f'<div style="font-size:17px;line-height:1.5;max-width:640px;white-space:normal"><p style="font-size:21px;font-weight:700;margin:8px 0">{html.escape(kopf)}</p>'
    if '%)' in kopf: s += f'<div style="height:10px;border-radius:5px;background:#8884;margin:10px 0"><div style="height:10px;border-radius:5px;background:#e8590c;width:{kopf.split("(")[-1].split("%")[0].strip()}%"></div></div>'
    if fertig:
        for datei, name in (('FERTIG_barcelona.mp4', 'Film herunterladen (beste Qualität)'), ('FERTIG_klein.mp4', 'Kleine Fassung zum Verschicken')):
            if os.path.exists(os.path.join(TOP, datei)): s += f'<a style="{KNOPF}" href="{os.path.relpath(os.path.join(TOP, datei), HIER)}" download="{datei}">{name}, {os.path.getsize(os.path.join(TOP, datei)) / 1e6:.0f} MB</a>'
        s += '<p>Kurz ansehen, ob der Film auf dem Handy läuft. Danach die Maschine bei vast.ai <b>löschen (Destroy)</b>, sonst kostet sie weiter Geld.</p>'
    else: s += ''.join(f'<p style="margin:4px 0">{html.escape(z)}</p>' for z in rest.split('\n') if z.strip() and 'LETZTES_BILD' not in z)
    bild = b'' if ende else lies('LETZTES_BILD.jpg', 'rb')
    if bild: s += f'<img style="width:100%;border-radius:8px;margin:8px 0" src="data:image/jpeg;base64,{base64.b64encode(bild).decode()}">'
    return s + ('' if ende else f'<p style="opacity:.75">Stand {uhr()}. Es läuft auf der gemieteten Maschine weiter, auch wenn du den Browser zumachst. Zum Nachsehen diese Seite wieder öffnen, in das graue Feld tippen und ▶ antippen.</p>') + '</div>', ende


def folge(anzeige, ich, alt):
    while ich == runde:
        time.sleep(4); neu, ende = seite()
        if neu != alt and ich == runde: anzeige.update(HTML(neu)); alt = neu
        if ende: break


def los(preis, grenze, schaerfe='Full HD', anzeige=None):
    global runde
    vier = '4K' in str(schaerfe).upper(); subprocess.run(['bash', os.path.join(KIT, 'start.sh'), '--still', str(preis), str(grenze)], env={**os.environ, **(dict(W='3840', H='2160', MAXH='24') if vier else {})}); runde += 1; s, ende = seite(); a = anzeige or display(HTML(s), display_id=True)
    if anzeige: a.update(HTML(s))          # die Anzeige gibt es schon: dort stand vorher der Knopf zum Hochladen
    if not ende: threading.Thread(target=folge, args=(a, runde, s), daemon=True).start()
