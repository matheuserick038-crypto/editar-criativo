#!/usr/bin/env python3
"""Folha de conferência dos vídeos prontos: um quadro a cada N segundos, mais o volume (LUFS) e telas pretas.

Uso: python conferir.py <pasta ou vídeos> [--cada 1.3] [--saida pasta]
Gera <saida>/<id>_folha.jpg por vídeo. Roda até 4 vídeos ao mesmo tempo.
"""
from __future__ import annotations

import argparse
import math
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from comum import binario, configurar_saida, duracao, ffmpeg


def conferir(video: Path, saida: Path, cada: float) -> str:
    colunas = 8
    seg = duracao(video)
    linhas = max(math.ceil(seg / cada / colunas), 1)
    folha = saida / f"{video.stem}_folha.jpg"
    ffmpeg("-i", video, "-vf", f"fps=1/{cada},scale=170:-2,tile={colunas}x{linhas}", "-frames:v", 1, folha)
    # só a faixa do meio do quadro: os textos fixos de cima e de baixo escondem uma cena preta
    r = subprocess.run([str(binario("ffmpeg")), "-hide_banner", "-i", str(video), "-af", "ebur128",
                        "-vf", "crop=iw:ih*0.3:0:ih*0.45,blackdetect=d=0.15:pix_th=0.04",
                        "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    pretos = re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", r.stderr)
    aviso = " | TELA PRETA em " + ", ".join(f"{float(a):.1f}-{float(b):.1f}s" for a, b in pretos) if pretos else ""
    volumes = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
    return f"{video.stem}: {seg:.1f}s | {volumes[-1] if volumes else 'sem áudio'} LUFS{aviso} | {folha}"


def main() -> None:
    configurar_saida()
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("alvos", nargs="+")
    ap.add_argument("--cada", type=float, default=1.3)
    ap.add_argument("--saida")
    a = ap.parse_args()
    videos: list[Path] = []
    for alvo in map(Path, a.alvos):
        videos += sorted(alvo.glob("*.mp4")) if alvo.is_dir() else [alvo]
    faltam = [str(v) for v in videos if not v.is_file()]
    if faltam or not videos or a.cada <= 0:
        raise SystemExit(f"Nada para conferir ou arquivo não encontrado: {', '.join(faltam) or a.alvos}")
    saida = Path(a.saida) if a.saida else videos[0].parent / "_conferencia"
    saida.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(4) as fila:
        for linha in fila.map(lambda v: conferir(v, saida, a.cada), videos):
            print(linha)


if __name__ == "__main__":
    main()
