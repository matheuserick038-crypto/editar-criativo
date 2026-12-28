"""Folha de conferência: um quadro por segundo com o tempo escrito.
    python _work/folha.py <video> [--passo 1.0] [--colunas 6] [--saida arquivo.jpg]
Mais de 24 quadros viram várias folhas (_folha1, _folha2...). Os caminhos são impressos no fim."""
import argparse
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONTE = Path.home() / ".claude/skills/editar-criativo/kit/fontes/Poppins-Bold.ttf"
sys.stdout.reconfigure(encoding="utf-8")
ap = argparse.ArgumentParser()
ap.add_argument("video")
ap.add_argument("--passo", type=float, default=1.0)
ap.add_argument("--colunas", type=int, default=6)
ap.add_argument("--saida")
a = ap.parse_args()
v = Path(a.video)
if not v.is_file():
    raise SystemExit(f"ERRO: vídeo não encontrado: {v}")
w, h, topo = 300, 534, 30
# quadro mais próximo de 0, 1, 2... (o primeiro é mesmo o quadro 0)
b = subprocess.run(["ffmpeg", "-v", "error", "-i", str(v), "-an", "-vf",
                    f"fps=1/{a.passo}:start_time=0:round=up,scale={w}:{h}:force_original_aspect_ratio=decrease:flags=area,"
                    f"pad={w}:{h}:-1:-1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE).stdout
q = np.frombuffer(b, np.uint8).reshape(-1, h, w, 3)
if not len(q):
    raise SystemExit("ERRO: nenhum quadro lido")
f = ImageFont.truetype(str(FONTE), 20)
por = a.colunas * 4
folhas = [range(i, min(i + por, len(q))) for i in range(0, len(q), por)]
for k, idx in enumerate(folhas, 1):
    linhas = -(-len(idx) // a.colunas)
    img = Image.new("RGB", (a.colunas * (w + 8), linhas * (h + topo + 8)), "#1b1b1f")
    d = ImageDraw.Draw(img)
    for j, i in enumerate(idx):
        x, y = j % a.colunas * (w + 8) + 4, j // a.colunas * (h + topo + 8)
        d.text((x + w / 2, y + topo / 2 + 2), f"{i * a.passo:.1f} s", font=f, fill="#FFD23F", anchor="mm")
        img.paste(Image.fromarray(q[i]), (x, y + topo))
    base = Path(a.saida) if a.saida else v.with_name(v.stem + "_folha.jpg")
    arq = base if len(folhas) == 1 else base.with_name(f"{base.stem}{k}{base.suffix}")
    img.save(arq, quality=90)
    print(arq)
