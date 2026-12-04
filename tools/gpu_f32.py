#!/usr/bin/env python3
"""gpu_f32.py - EIN Schalter fuer float32 statt float64 auf der GPU (04.12.2026, Nutzer: float32 "auf jeden Fall", "genau solche Schlupfloecher will ich").

Warum: RTX 4060 Laptop (Messung 04.12. 10:25, torch 2.15/cu132) matmul 4096^2 float64 0,22 TFLOPS, float32 6,63 TFLOPS (30x); float64 auf dieser GPU ist
langsamer als die CPU (0,48 TFLOPS unter Last). Besonders teuer: float64-GEMM (cutlass d884, Tensorkern-Weg der Rechenzentrumskarten) schon bei K = 3
(Punkte @ R.T) - im Raster 22 % der GPU-Zeit. Elementweise float64 ist speichergebunden (2x Bytes).
Regel: je Werkzeug Mischpraezision mit Beleg (Ergebnis float64 vs float32 auf echten Daten in Toleranz: Pixel <= 0,1 px, Masse <= 1 mm, Urteile/Zaehlungen gleich).

Schalter: RCPARK_GPU_F32=0 = alter float64-Weg fuer ALLE Werkzeuge; RCPARK_GPU_F32_<WERKZEUG>=0|1 nur fuer eines (z. B. RCPARK_GPU_F32_RENDER_KERN=0,
RCPARK_GPU_F32_FOTO_SUCHE=0). Werte 0/aus/nein/false = aus. Ohne Variable gilt der Standard je Werkzeug: an, ausser foto_suche = 'f64e'
(float32 kippte dort Kandidaten-Zwischenurteile); RCPARK_GPU_F32=1 erzwingt float32 auch dort (nur zum Messen).
Stand 04.12. (echt Schwabentor): Raster Tiefe/fid bitgleich, foto_suche/foto_diff/oeffnungen_wandbild Ergebnis-JSON gleich; kante_gpu/gpu_gauss bleiben
float64 (bitgleiche Nachbildung von cv2/scipy, winzige Felder).
Verwandt: tools/render_kern.py (_raster_f32), tools/foto_suche.py (Entzerrung), tools/oeffnungen_wandbild.py (NCC-Summen), tools/foto_diff.py,
tools/schatten.py; Test tools/test_gpu_f32.py; Doku Doku/projekt/betrieb/rechner-jobs.md (Versucht-Zeile 04.12.)."""
import os

AUS = ("0", "aus", "nein", "false")


def wert(werkzeug, standard="1"):
    """Rohwert des Schalters (Werkzeug vor global vor Standard), klein geschrieben."""
    return os.environ.get("RCPARK_GPU_F32_" + werkzeug.upper(), os.environ.get("RCPARK_GPU_F32", standard)).strip().lower()


def an(werkzeug, standard="1"):
    """True = float32-Weg fuer dieses Werkzeug (Standard), False = alter float64-Weg."""
    return wert(werkzeug, standard) not in AUS + ("f64e",)


def modus(werkzeug, standard="1"):
    """'f32' (float32), 'f64e' (float64 ohne GEMM: Punkte x R elementweise - gleiche Zahlen bis auf die letzte Stelle, ohne den langsamen
    float64-Tensorkern) oder 'f64' (alter Weg). RCPARK_GPU_F32_<WERKZEUG>=f64e waehlt den Zwischenweg."""
    v = wert(werkzeug, standard)
    return "f64e" if v == "f64e" else ("f64" if v in AUS else "f32")


def zeilen(R, t, dev, torch):
    """Kamera fuer float32-Projektion: (R float32 (3,3), C float64 (3,) Kamerazentrum) - Punkte vor dem Runden auf float32 um C verschieben
    (Welt- und SfM-Koordinaten bis ~10^2 m: float32 direkt waere 6e-8 x Betrag; relativ zur Kamera bleibt nur der Abstand)."""
    import numpy as np
    Rn = np.asarray(R, float); tn = np.asarray(t, float).ravel(); C = -Rn.T @ tn
    return torch.as_tensor(Rn, dtype=torch.float32, device=dev), torch.as_tensor(C, dtype=torch.float64, device=dev)


def kamera_xyz(P64, R32, C64):
    """Kamerakoordinaten float32 = R (P - C), elementweise (kein float64-GEMM, kein TF32). P64 (..., 3) float64 auf der GPU."""
    D = (P64 - C64).float()
    return D[..., 0:1] * R32[:, 0] + D[..., 1:2] * R32[:, 1] + D[..., 2:3] * R32[:, 2]


def kamera_xyz64(P64, R64, t64):
    """Kamerakoordinaten float64 = P @ R.T + t elementweise (GEMM-frei; cutlass d884 rechnet K = 3 auf GeForce extrem langsam)."""
    return P64[..., 0:1] * R64[:, 0] + P64[..., 1:2] * R64[:, 1] + P64[..., 2:3] * R64[:, 2] + t64
