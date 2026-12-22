#!/usr/bin/env python3
"""Folha de conferência dos vídeos prontos: um quadro a cada N segundos, mais o volume (LUFS).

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
    r = subprocess.run([str(binario("ffmpeg")), "-hide_banner", "-i", str(video), "-af", "ebur128", "-vn",
                        "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    volumes = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
    return f"{video.stem}: {seg:.1f}s | {volumes[-1] if volumes else 'sem áudio'} LUFS | {folha}"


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
