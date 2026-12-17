"""Recorta o fundo das imagens (rembg, isnet) e salva PNG com transparência, cortado no contorno.
Uso: python recortar.py <pasta_saida> <img1> <img2> ..."""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter
from rembg import new_session, remove

saida = Path(sys.argv[1])
saida.mkdir(parents=True, exist_ok=True)
sessao = new_session("isnet-general-use")

for arq in map(Path, sys.argv[2:]):
    img = Image.open(arq).convert("RGB")
    rgba = remove(img, session=sessao, post_process_mask=True)
    a = rgba.getchannel("A")
    # borda: tira 1 px de halo e suaviza 1 px (pena)
    a = a.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1))
    arr = np.array(a)
    arr[arr < 12] = 0
    a = Image.fromarray(arr)
    rgba.putalpha(a)
    caixa = a.getbbox()
    if caixa:
        rgba = rgba.crop(caixa)
    destino = saida / f"{arq.stem}.png"
    rgba.save(destino)
    print(f"ok {destino.name} {rgba.size}", flush=True)
