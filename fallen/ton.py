"""Schneidet die 8 Takte (16,000 s) aus dem Song und schliesst die Naht mit einer 12-ms-Blende.
python ton.py song.wav ton/fallen_loop.wav [Start in s]   (Standard 0,007: erster Einsatz im TikTok-Clip)"""
import sys, wave
import numpy as np
import plan as P
src, dst = sys.argv[1:3]; start = float(sys.argv[3]) if len(sys.argv) > 3 else .007; w = wave.open(src); sr = w.getframerate(); x = np.frombuffer(w.readframes(w.getnframes()), '<i2').reshape(-1, w.getnchannels()).astype(float); s, n, k = round(start * sr), round(P.FRAMES / P.FPS * sr), round(.012 * sr); y = x[s:s + n].copy(); f = np.linspace(0, 1, k)[:, None]
y[:k] = y[:k] * np.sin(f * np.pi / 2) + x[s + n:s + n + k] * np.cos(f * np.pi / 2)   # der Anfang uebernimmt weich aus dem, was nach dem Ende kaeme
st = np.abs(np.diff(np.concatenate([y[-400:], y[:400]]), axis=0)).max(1); o = wave.open(dst, 'wb'); o.setnchannels(x.shape[1]); o.setsampwidth(2); o.setframerate(sr); o.writeframes(np.clip(np.round(y), -32768, 32767).astype('<i2').tobytes()); o.close(); print('Ton', len(y) / sr, 's, Sprung an der Naht', int(st[399]), 'gegen sonst bis', int(np.delete(st, 399).max()))
