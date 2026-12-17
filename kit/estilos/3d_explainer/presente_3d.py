"""Presente 3D desenhado em código (plano B ao SDXL): caixa vermelha brilhante, fita dourada e laço.
Sai PNG com transparência, já recortado. Uso: python presente_3d.py <saida.png>"""
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

S = 4                      # supersampling
W = H = 900 * S
img = Image.new("RGBA", (W, H), (0, 0, 0, 0))


def P(x, y):
    return (x * S, y * S)


# vértices (vista 3/4 de cima): topo é um losango, laterais descem
cx, topo_y, a, b, alt = 450, 300, 300, 120, 330
T = [(cx, topo_y - b), (cx + a, topo_y), (cx, topo_y + b), (cx - a, topo_y)]   # trás, dir, frente, esq
E = [T[3], T[2], (T[2][0], T[2][1] + alt), (T[3][0], T[3][1] + alt)]            # face esquerda
D = [T[2], T[1], (T[1][0], T[1][1] + alt), (T[2][0], T[2][1] + alt)]            # face direita


def face_grad(poly, c0, c1, vertical=True):
    """preenche o polígono com degradê linear (c0 -> c1)."""
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    w, h = int((x1 - x0) * S) + 2, int((y1 - y0) * S) + 2
    t = np.linspace(0, 1, h)[:, None] if vertical else np.linspace(0, 1, w)[None, :]
    t = np.broadcast_to(t, (h, w))
    c0, c1 = np.array(c0, float), np.array(c1, float)
    arr = (c0[None, None] * (1 - t[..., None]) + c1[None, None] * t[..., None]).astype(np.uint8)
    camada = Image.fromarray(arr, "RGB").convert("RGBA")
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).polygon([((x - x0) * S, (y - y0) * S) for x, y in poly], fill=255)
    img.paste(camada, (int(x0 * S), int(y0 * S)), m)


def lerp(p, q, t):
    return (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)


def quad_em(face, u0, u1, v0=0, v1=1):
    """sub-quadrilátero da face (u ao longo da largura, v da 1ª à 2ª aresta)."""
    a_, b_, c_, d_ = face  # a-b aresta de cima, d-c de baixo
    top0, top1 = lerp(a_, b_, u0), lerp(a_, b_, u1)
    bot0, bot1 = lerp(d_, c_, u0), lerp(d_, c_, u1)
    return [lerp(top0, bot0, v0), lerp(top1, bot1, v0), lerp(top1, bot1, v1), lerp(top0, bot0, v1)]


# sombra no chão
sombra = Image.new("L", (W, H), 0)
ImageDraw.Draw(sombra).ellipse([P(cx - a - 40, topo_y + alt - 10), P(cx + a + 40, topo_y + alt + b + 70)], fill=110)
sombra = sombra.filter(ImageFilter.GaussianBlur(28 * S))
img.paste(Image.new("RGBA", (W, H), (0, 0, 0, 255)), (0, 0), sombra)

VERM_E, VERM_E2 = (200, 22, 38), (140, 10, 24)
VERM_D, VERM_D2 = (165, 14, 30), (105, 6, 18)
VERM_T, VERM_T2 = (240, 60, 70), (205, 28, 44)
OURO_C, OURO_E = (255, 222, 120), (196, 140, 40)

face_grad(E, VERM_E, VERM_E2)
face_grad(D, VERM_D, VERM_D2)
face_grad(T, VERM_T, VERM_T2, vertical=False)

# fita: faixa no meio de cada face lateral e cruz no topo
L = 0.11
face_grad(quad_em(E, 0.5 - L, 0.5 + L), OURO_C, OURO_E)
face_grad(quad_em(D, 0.5 - L, 0.5 + L), (235, 190, 90), (160, 110, 30))
topo_a = [T[3], T[2], T[1], T[0]]  # para quad_em: esq->frente em cima, trás->dir embaixo
# faixa 1 (paralela à aresta esq-frente) e faixa 2 (paralela à aresta frente-dir)
f1 = [lerp(T[3], T[0], 0.5 - L), lerp(T[2], T[1], 0.5 - L), lerp(T[2], T[1], 0.5 + L), lerp(T[3], T[0], 0.5 + L)]
f2 = [lerp(T[3], T[2], 0.5 - L), lerp(T[0], T[1], 0.5 - L), lerp(T[0], T[1], 0.5 + L), lerp(T[3], T[2], 0.5 + L)]
face_grad(f1, (255, 230, 140), (220, 165, 55), vertical=False)
face_grad(f2, (255, 236, 160), (225, 172, 60), vertical=False)

# aresta de luz e brilho
d = ImageDraw.Draw(img)
d.line([P(*T[3]), P(*T[2]), P(*T[1])], fill=(255, 140, 140, 200), width=3 * S)
d.line([P(*T[2]), P(T[2][0], T[2][1] + alt)], fill=(255, 110, 110, 120), width=2 * S)
brilho = Image.new("L", (W, H), 0)
ImageDraw.Draw(brilho).polygon([P(cx - a + 60, topo_y + 30), P(cx - a + 120, topo_y + 50),
                                P(cx - a + 120, topo_y + 250), P(cx - a + 60, topo_y + 225)], fill=70)
brilho = brilho.filter(ImageFilter.GaussianBlur(14 * S))
img.paste(Image.new("RGBA", (W, H), (255, 255, 255, 255)), (0, 0), Image.fromarray(
    np.minimum(np.array(brilho), (np.array(img.split()[3]) > 0) * 255).astype(np.uint8)))

# laço: duas alças (elipses giradas) + nó, com sombreado
centro = (cx, topo_y)


def alca(ang, cor0, cor1):
    w_, h_ = 210 * S, 120 * S
    camada = Image.new("RGBA", (w_, h_), (0, 0, 0, 0))
    m = Image.new("L", (w_, h_), 0)
    ImageDraw.Draw(m).ellipse([0, 0, w_ - 1, h_ - 1], fill=255)
    ImageDraw.Draw(m).ellipse([w_ * 0.28, h_ * 0.30, w_ * 0.80, h_ * 0.70], fill=0)  # furo da alça
    t = np.linspace(0, 1, h_)[:, None, None]
    arr = (np.array(cor0)[None, None] * (1 - t) + np.array(cor1)[None, None] * t).astype(np.uint8)
    arr = np.broadcast_to(arr, (h_, w_, 3))
    camada = Image.fromarray(np.ascontiguousarray(arr), "RGB").convert("RGBA")
    dd = ImageDraw.Draw(camada)   # volume: borda interna escura (dobra da fita) e brilho na parte de cima
    dd.ellipse([w_ * 0.24, h_ * 0.22, w_ * 0.84, h_ * 0.78], outline=(150, 100, 25), width=int(9 * S))
    dd.arc([w_ * 0.06, h_ * 0.06, w_ * 0.94, h_ * 0.94], 200, 300, fill=(255, 245, 200), width=int(7 * S))
    camada = camada.filter(ImageFilter.GaussianBlur(2 * S))
    camada.putalpha(m)
    camada = camada.rotate(ang, expand=True, resample=Image.BICUBIC)
    return camada


for ang, dx in ((28, -1), (-28, 1)):
    al = alca(ang if dx < 0 else 180 + ang, OURO_C, OURO_E)
    x = int(centro[0] * S + dx * 95 * S - al.width / 2)
    y = int((centro[1] - 70) * S - al.height / 2)
    img.alpha_composite(al, (x, y))
d = ImageDraw.Draw(img)
d.ellipse([P(cx - 34, topo_y - 92), P(cx + 34, topo_y - 44)], fill=(232, 175, 60, 255))
d.ellipse([P(cx - 20, topo_y - 84), P(cx + 6, topo_y - 66)], fill=(255, 240, 180, 200))
# pontas soltas da fita
d.polygon([P(cx - 10, topo_y - 52), P(cx - 70, topo_y + 30), P(cx - 40, topo_y + 40), P(cx + 5, topo_y - 48)],
          fill=(215, 160, 50, 255))
d.polygon([P(cx + 10, topo_y - 52), P(cx + 80, topo_y + 20), P(cx + 55, topo_y + 38), P(cx - 2, topo_y - 46)],
          fill=(235, 190, 80, 255))

out = img.resize((W // S, H // S), Image.LANCZOS)
out = out.crop(out.getbbox())
out.save(sys.argv[1])
print(out.size)
