"""Monta o criativo n01 (Natal) no estilo 3D explainer: cards, fundo branco <-> verde, pílulas,
rótulos digitados, pessoa recortada sobre fundo desfocado (profundidade) e legenda queimada.

Uso: python montar_3d.py <pasta_oferta> [--ate SEG] [--quadros 1.0,5.2,...]
"""
from __future__ import annotations

import json
import math
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30
OFERTA = Path(sys.argv[1])
ARGS = sys.argv[2:]
GER = OFERTA / "04_imagens" / "natal3d"
REC = Path(__import__("os").environ.get("REC_TESTE") or GER / "recortes")
WORK = OFERTA / "_work" / "natal3d"
FONTES = Path.home() / ".claude/skills/editar-criativo/kit/fontes"
SFX = Path.home() / ".claude/skills/editar-criativo/kit/sfx"
AUDIO = OFERTA / "05_audios" / "n01.mp3"
PALAVRAS = OFERTA / "05_audios" / "n01.palavras.json"
AREA_EXERC = OFERTA / "02_brutos" / "area_exercicios.mp4"   # gravação do usuário: lista de exercícios
AREA_AULA = OFERTA / "02_brutos" / "area_aula.mp4"          # gravação do usuário: aula em vídeo tocando
SAIDA = OFERTA / "01_prontos" / "n01_natal_3d_explainer.mp4"
DUR = 52.0

VERDE = (14, 77, 58)
VERDE_ESC = (8, 46, 35)
BRANCO = (255, 255, 255)
FUNDO_BRANCO = (250, 249, 245)
OURO = (242, 193, 78)
VERMELHO = (232, 72, 72)


# ------------------------------------------------------------------ utilidades
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease(x):
    x = clamp(x)
    return 1 - (1 - x) ** 3


def prog(t, t0, dur):
    return clamp((t - t0) / dur)


@lru_cache(maxsize=None)
def fonte(peso: str, tam: int):
    return ImageFont.truetype(str(FONTES / f"Poppins-{peso}.ttf"), tam)


def colar(base: Image.Image, spr: Image.Image, x: float, y: float, alpha: float = 1.0):
    """alpha_composite em (x,y) canto superior esquerdo, aceitando posição fora da tela."""
    if alpha <= 0.003:
        return
    x, y = int(round(x)), int(round(y))
    sx0, sy0 = max(0, -x), max(0, -y)
    sx1, sy1 = min(spr.width, W - x), min(spr.height, H - y)
    if sx1 <= sx0 or sy1 <= sy0:
        return
    pedaco = spr.crop((sx0, sy0, sx1, sy1)) if (sx0, sy0, sx1, sy1) != (0, 0, spr.width, spr.height) else spr
    if alpha < 0.997:
        pedaco = pedaco.copy()
        a = pedaco.getchannel("A").point(lambda v: int(v * alpha))
        pedaco.putalpha(a)
    base.alpha_composite(pedaco, (x + sx0, y + sy0))


def escala(spr: Image.Image, s: float) -> Image.Image:
    if abs(s - 1) < 0.002:
        return spr
    return spr.resize((max(1, int(spr.width * s)), max(1, int(spr.height * s))), Image.BILINEAR)


@lru_cache(maxsize=None)
def texto_spr(txt: str, peso: str, tam: int, cor: tuple, sombra: bool = False) -> Image.Image:
    f = fonte(peso, tam)
    x0, y0, x1, y1 = f.getbbox(txt)
    pad = int(tam * 0.25)
    w, h = x1 - x0 + pad * 2, y1 - y0 + pad * 2
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if sombra:
        sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(sh).text((pad - x0, pad - y0 + tam * 0.04), txt, font=f, fill=(0, 0, 0, 150))
        img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(tam * 0.06)))
    ImageDraw.Draw(img).text((pad - x0, pad - y0), txt, font=f, fill=cor + (255,))
    img.info["pad"] = pad
    return img


def palavra_grande(base, txt, x, y, t, t0, tam, cor, ancora="left", peso="Black", sombra=False, t1=None):
    """Palavra grande: escala 0.9 -> 1.0 com ease-out rápido, no tempo da palavra."""
    if t < t0 or (t1 is not None and t >= t1):
        return
    p = ease(prog(t, t0, 0.22))
    spr = texto_spr(txt, peso, tam, cor, sombra)
    s = 0.9 + 0.1 * p
    sp = escala(spr, s)
    pad = spr.info["pad"] * s
    if ancora == "center":
        colar(base, sp, x - sp.width / 2, y - pad, p)
    else:
        colar(base, sp, x - pad + (spr.width - sp.width) * 0.0, y - pad, p)


def palavra_pequena(base, txt, x, y, t, t0, tam, cor, ancora="left", sombra=False, t1=None, peso="Bold"):
    """Palavra pequena: sobe 24 px e aparece."""
    if t < t0 or (t1 is not None and t >= t1):
        return
    p = ease(prog(t, t0, 0.3))
    spr = texto_spr(txt, peso, tam, cor, sombra)
    pad = spr.info["pad"]
    xx = x - spr.width / 2 if ancora == "center" else x - pad
    colar(base, spr, xx, y - pad + 24 * (1 - p), p)


def pilula(base, txt, x, y, t, t0, tam, fundo, cor_txt, contorno=False, ancora="left", t1=None):
    """Pílula cresce da esquerda e o texto é digitado."""
    if t < t0 or (t1 is not None and t >= t1):
        return
    f = fonte("ExtraBold", tam)
    x0, y0, x1, y1 = f.getbbox(txt)
    padx, pady = int(tam * 0.55), int(tam * 0.32)
    wf, hf = x1 - x0 + padx * 2, int(tam * 1.0) + pady * 2
    if ancora == "center":
        x = x - wf / 2
    p = ease(prog(t, t0, 0.25))
    w = max(hf, int(wf * p))
    img = Image.new("RGBA", (wf + 8, hf + 8), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if contorno:
        d.rounded_rectangle((2, 2, w, hf), radius=hf // 2, outline=fundo + (255,), width=4)
    else:
        sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle((4, 8, w, hf + 4), radius=hf // 2, fill=(0, 0, 0, 60))
        img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(5)))
        d.rounded_rectangle((2, 2, w, hf), radius=hf // 2, fill=fundo + (255,))
    n = int(clamp((t - t0 - 0.12) / 0.028, 0, len(txt)))
    if n:
        d.text((2 + padx - x0, 2 + (hf - (y1 - y0)) / 2 - y0), txt[:n], font=f, fill=cor_txt + (255,))
    colar(base, img, x, y)
    return wf


def rotulo_digitado(base, txt, x, y, t, t0, tam, cor, t1=None):
    if t < t0 or (t1 is not None and t >= t1):
        return
    n = int(clamp((t - t0) / 0.035, 0, len(txt)))
    if n == 0:
        return
    spr = texto_spr(txt[:n], "Bold", tam, cor)
    colar(base, spr, x - spr.info["pad"], y - spr.info["pad"])


def estrela(raio, pontas=12, cor=OURO, rot=0.0):
    img = Image.new("RGBA", (raio * 2 + 4, raio * 2 + 4), (0, 0, 0, 0))
    pts = []
    for i in range(pontas * 2):
        r = raio if i % 2 == 0 else raio * 0.62
        a = rot + math.pi * i / pontas
        pts.append((raio + 2 + r * math.cos(a), raio + 2 + r * math.sin(a)))
    ImageDraw.Draw(img).polygon(pts, fill=cor + (255,))
    return img


def rret(w, h, r, cor, alpha=255):
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(img).rounded_rectangle((0, 0, w - 1, h - 1), radius=r, fill=cor + (alpha,))
    return img


def brilho(raio, cor, forca=170):
    img = Image.new("RGBA", (raio * 2, raio * 2), (0, 0, 0, 0))
    ImageDraw.Draw(img).ellipse((raio * 0.35, raio * 0.35, raio * 1.65, raio * 1.65), fill=cor + (forca,))
    return img.filter(ImageFilter.GaussianBlur(raio * 0.28))


def sombra_chao(w, h, forca=110):
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(img).ellipse((w * 0.1, h * 0.25, w * 0.9, h * 0.75), fill=(0, 0, 0, forca))
    return img.filter(ImageFilter.GaussianBlur(h * 0.22))


def sombra_spr(spr, desf=18, forca=0.35, dy=14):
    a = spr.getchannel("A").point(lambda v: int(v * forca))
    sh = Image.new("RGBA", (spr.width + desf * 4, spr.height + desf * 4), (0, 0, 0, 0))
    preto = Image.new("RGBA", spr.size, (0, 0, 0, 255))
    preto.putalpha(a)
    sh.alpha_composite(preto, (desf * 2, desf * 2 + dy))
    return sh.filter(ImageFilter.GaussianBlur(desf))


# ------------------------------------------------------------------ recursos
def carregar(nome):
    return Image.open(REC / f"{nome}.png").convert("RGBA")


def por_altura(img, h):
    return img.resize((int(img.width * h / img.height), h), Image.LANCZOS)


def por_largura(img, w):
    return img.resize((w, int(img.height * w / img.width)), Image.LANCZOS)


def fundo_desfocado(nome, raio=16, escurecer=0.78, folga=1.12, calor=(1.0, 0.97, 0.92)):
    img = Image.open(GER / f"{nome}.png").convert("RGB")
    s = max(W * folga / img.width, H * folga / img.height)
    img = img.resize((int(img.width * s), int(img.height * s)), Image.LANCZOS)
    img = img.filter(ImageFilter.GaussianBlur(raio))
    arr = np.asarray(img).astype(np.float32) * escurecer * np.array(calor, dtype=np.float32)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).convert("RGBA")


class Recursos:
    def __init__(self):
        self.bg_noite = fundo_desfocado("bg_sala_noite")
        self.bg_noite2 = fundo_desfocado("bg_sala_noite", raio=20, escurecer=0.62)
        self.bg_dia = fundo_desfocado("bg2_sala_dia_1", escurecer=0.72, calor=(1.0, 0.98, 0.95))
        self.p_lista = por_altura(carregar("p_lista"), 1260)
        self.p_lista_caps = por_altura(carregar("p_lista"), 900)
        self.p_abaixada = por_altura(carregar("p2_abaixada_1"), 940)
        self.p_alongando = por_altura(carregar("p_alongando2"), 1380)
        self.p_celular = por_altura(carregar("p_celular2"), 1260)
        self.o_presente = por_largura(carregar("o_presente3"), 560)
        self.o_presente_p = por_largura(carregar("o_presente3"), 360)
        self.o_ampulheta = por_altura(carregar("o_ampulheta"), 760)
        self.o_panetone = por_altura(carregar("o_panetone2"), 500)
        self.o_escudo = por_largura(carregar("o_escudo2"), 500)
        capa = Image.open(OFERTA / "04_imagens" / "capa_a01.png").convert("RGBA").crop((175, 670, 905, 1760))
        capa = por_altura(capa, 800)
        capa.putalpha(rret(capa.width, capa.height, 36, BRANCO).getchannel("A"))
        self.livro = capa
        self.sombras = {k: sombra_spr(getattr(self, k)) for k in
                        ("o_presente", "o_presente_p", "o_ampulheta", "o_escudo", "livro")}
        self.brilho_ouro = brilho(420, OURO, 120)
        self.brilho_verm = brilho(190, (255, 70, 50), 255)
        self.brilho_nucleo = brilho(70, (255, 215, 190), 230)
        self.chao = sombra_chao(980, 190, 175)


R: Recursos


# ------------------------------------------------------------------ partes de cena
def cena_profundidade(base, bg, sujeito, t, dur, cx, base_y, pan=(0, 50), deriva=-18, zoom=0.04,
                      chao=False, atras=None):
    """Fundo desfocado (anda mais) + palavra atrás + sujeito nítido (anda menos): profundidade."""
    k = t / dur
    ox = int((bg.width - W) / 2 + pan[0] + (pan[1] - pan[0]) * k - (pan[1] - pan[0]) / 2)
    oy = int((bg.height - H) / 2)
    base.paste(bg.crop((ox, oy, ox + W, oy + H)), (0, 0))
    if atras:
        atras()
    s = 1 + zoom * ease(k)
    sp = escala(sujeito, s)
    x = cx - sp.width / 2 + deriva * k
    y = base_y - sp.height
    if chao:
        colar(base, R.chao, cx - R.chao.width / 2 + deriva * k, base_y - R.chao.height * 0.62)
    colar(base, sp, x, y)
    return x, y, sp


def objeto_3d(base, spr, sombra, cx, cy, t, amp_rot=5.0, periodo=3.2, flutua=12, fase=0.0):
    ang = amp_rot * math.sin(2 * math.pi * (t / periodo) + fase)
    dy = flutua * math.sin(2 * math.pi * (t / (periodo * 1.3)) + fase)
    s = 1 + 0.015 * math.sin(2 * math.pi * t / periodo)
    sh = escala(sombra.rotate(ang, resample=Image.BILINEAR, expand=True), s)
    colar(base, sh, cx - sh.width / 2, cy - sh.height / 2 + dy + 10)
    sp = escala(spr.rotate(ang, resample=Image.BICUBIC, expand=True), s)
    colar(base, sp, cx - sp.width / 2, cy - sp.height / 2 + dy)


def linha(base, a, b, t, t0, cor, dur=0.3, larg=5):
    if t < t0:
        return
    p = ease(prog(t, t0, dur))
    d = ImageDraw.Draw(base)
    fim = (a[0] + (b[0] - a[0]) * p, a[1] + (b[1] - a[1]) * p)
    d.line((a, fim), fill=cor + (255,), width=larg)
    d.ellipse((a[0] - 9, a[1] - 9, a[0] + 9, a[1] + 9), fill=cor + (255,))


def trilhos(base, xs, y0, y1, cor, larg=6):
    d = ImageDraw.Draw(base)
    for x in xs:
        d.line(((x, y0), (x, y1)), fill=cor + (255,), width=larg)


# ------------------------------------------------------------------ vídeo no card
class LeitorVideo:
    def __init__(self, arq, w, h, ini=0.0):
        self.w, self.h = w, h
        vf = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={FPS}"
        self.p = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", str(ini), "-i", str(arq), "-vf", vf,
                                   "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
        self.ultimo = Image.new("RGB", (w, h), VERDE)

    def quadro(self):
        dados = self.p.stdout.read(self.w * self.h * 3)
        if len(dados) == self.w * self.h * 3:
            self.ultimo = Image.frombytes("RGB", (self.w, self.h), dados)
        return self.ultimo


_leitores: dict = {}


def video_card(arq, w, h, ini=0.0):
    if arq not in _leitores:
        _leitores[arq] = LeitorVideo(arq, w, h, ini=ini)
    return _leitores[arq].quadro()


# ------------------------------------------------------------------ cenas (tempo global)
def fundo(base, cor):
    base.paste(cor + (255,), (0, 0, W, H))


def b1(base, t, t0, t1):  # gancho: lista de presentes — você
    tl = t - t0
    def atras():
        palavra_grande(base, "VOCÊ", 540, 470, t, 3.16, 290, OURO, ancora="center", sombra=True)
    cena_profundidade(base, R.bg_noite, R.p_lista, tl, t1 - t0, 610, H + 30, pan=(0, 60), atras=atras)
    palavra_pequena(base, "na lista de presentes", 80, 300, t, 0.05, 58, BRANCO, sombra=True)
    palavra_pequena(base, "tem alguém faltando…", 80, 380, t, 1.94, 58, BRANCO, sombra=True)


def b2(base, t, t0, t1):  # só percebe no Natal
    fundo(base, FUNDO_BRANCO)
    ImageDraw.Draw(base).ellipse((540 - 600, 1080, 540 + 600, 1080 + 1200), fill=VERDE + (255,))
    colar(base, R.brilho_ouro, 540 - 420, 1040 - 420)
    objeto_3d(base, R.o_presente, R.sombras["o_presente"], 540, 1020, t)
    palavra_pequena(base, "tem gente que só percebe no", 540, 360, t, 4.30, 52, VERDE, ancora="center")
    palavra_grande(base, "Natal", 540, 430, t, 5.69, 230, VERDE, ancora="center")


def b3(base, t, t0, t1):  # abaixa e precisa do sofá
    tl = t - t0
    x, y, sp = cena_profundidade(base, R.bg_noite2, R.p_abaixada, tl, t1 - t0, 790, 1400, pan=(-40, 40),
                                 deriva=-14, zoom=0.03, chao=True)
    if t >= 9.1:  # brilho vermelho na lombar, no tempo de "precisa"
        p = ease(prog(t, 9.1, 0.4))
        pulso = 0.75 + 0.25 * math.sin(2 * math.pi * (t - 9.1) / 0.9)
        gx, gy = x + sp.width * GLOW_ABAIXADA[0], y + sp.height * GLOW_ABAIXADA[1]
        colar(base, R.brilho_verm, gx - R.brilho_verm.width / 2, gy - R.brilho_verm.height / 2, p * pulso)
        colar(base, R.brilho_nucleo, gx - R.brilho_nucleo.width / 2, gy - R.brilho_nucleo.height / 2, p * pulso)
    palavra_pequena(base, "abaixa pra pegar o presente…", 80, 300, t, 6.47, 52, BRANCO, sombra=True)
    pilula(base, "precisa do sofá", 80, 380, t, 9.66, 56, OURO, VERDE_ESC)
    palavra_pequena(base, "pra levantar", 80, 500, t, 10.19, 56, BRANCO, sombra=True)


def b4(base, t, t0, t1):  # e acha que é da idade
    fundo(base, VERDE)
    cx, cy, cw, ch = 400, 800, 460, 860
    cap = rret(cw, ch, cw // 2, BRANCO)
    camada = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    k = (t - t0) / (t1 - t0)
    sp = escala(R.p_lista_caps, 1 + 0.03 * k)
    camada.alpha_composite(sp, (int((cw - sp.width) / 2), ch - sp.height + 10)) if sp.width <= cw else None
    if sp.width > cw:
        off = int((sp.width - cw) / 2)
        camada.alpha_composite(sp.crop((off, 0, off + cw, sp.height)), (0, max(0, ch - sp.height + 10)))
    mascara = cap.getchannel("A")
    a = Image.fromarray(np.minimum(np.asarray(camada.getchannel("A")), np.asarray(mascara)))
    camada.putalpha(a)
    colar(base, cap, cx - cw / 2, cy - ch / 2)
    colar(base, camada, cx - cw / 2, cy - ch / 2)
    linha(base, (560, 640), (700, 520), t, 11.12, BRANCO)
    pilula(base, "é da idade?", 660, 450, t, 11.42, 54, BRANCO, BRANCO, contorno=True)
    palavra_pequena(base, "e acha que…", 540, 1290, t, 11.03, 56, BRANCO, ancora="center")


def b5(base, t, t0, t1):  # não é a idade / parado tempo demais
    fundo(base, FUNDO_BRANCO)
    trilhos(base, (690, 780, 870), 300, 1380, VERDE_ESC)
    colar(base, rret(360, 860, 44, VERDE), 600, 410)
    colar(base, R.brilho_ouro, 780 - 420, 840 - 420, 0.6)
    objeto_3d(base, R.o_ampulheta, R.sombras["o_ampulheta"], 780, 840, t, amp_rot=6, periodo=3.6)
    palavra_pequena(base, "muitas vezes não é a", 70, 560, t, 12.59, 46, VERDE, t1=14.70)
    palavra_grande(base, "idade", 70, 620, t, 13.86, 150, VERDE, t1=14.70)
    palavra_pequena(base, "é o corpo que ficou", 70, 560, t, 14.84, 46, VERDE)
    palavra_grande(base, "parado", 70, 620, t, 15.73, 118, VERDE)
    pilula(base, "tempo demais", 70, 820, t, 16.21, 50, VERDE, BRANCO)


def b6(base, t, t0, t1):  # 117 em 3 fases
    fundo(base, VERDE)
    colar(base, R.brilho_ouro, 800 - 420, 800 - 420, 0.45)
    objeto_3d(base, R.livro, R.sombras["livro"], 800, 820, t, amp_rot=2.5, periodo=4.0, flutua=10)
    palavra_grande(base, "117", 60, 300, t, 17.52, 250, OURO)
    palavra_pequena(base, "exercícios de", 66, 590, t, 18.32, 50, BRANCO)
    palavra_pequena(base, "mobilidade", 66, 655, t, 19.02, 50, BRANCO)
    palavra_pequena(base, "em 3 fases:", 66, 760, t, 20.57, 50, OURO)
    pilula(base, "01  Mobilidade", 60, 850, t, 21.58, 46, BRANCO, VERDE_ESC)
    pilula(base, "02  Estabilidade", 60, 950, t, 22.53, 46, BRANCO, VERDE_ESC)
    pilula(base, "03  Desempenho", 60, 1050, t, 23.49, 46, BRANCO, VERDE_ESC)


def b7(base, t, t0, t1):  # série, repetição, descanso + 120 aulas em vídeo
    fundo(base, FUNDO_BRANCO)
    cx0, cy0, cw, ch = 250, 400, 600, 940
    colar(base, rret(cw, ch, 40, VERDE), cx0 + 44, cy0 + 44)
    # gravação real da área de membros: lista de exercícios, depois a aula em vídeo tocando
    if t < 28.42:
        q = video_card(AREA_EXERC, cw, ch, ini=0.5)
    else:
        q = video_card(AREA_AULA, cw, ch, ini=0.3)
    q = q.convert("RGBA")
    q.putalpha(rret(cw, ch, 40, BRANCO).getchannel("A"))
    colar(base, q, cx0, cy0)
    est = estrela(88, rot=t * 0.6)
    colar(base, est, cx0 + cw - 110, cy0 - 70)
    palavra_pequena(base, "cada exercício já vem com", 540, 285, t, 24.54, 46, VERDE, ancora="center", t1=28.30)
    for i, (txt, t_ini) in enumerate((("série", 25.75), ("repetição", 26.44), ("descanso", 27.17))):
        pilula(base, txt, cx0 - 60, cy0 + 520 + i * 100, t, t_ini, 46, VERDE, BRANCO, t1=28.42)
    pilula(base, "+120 aulas em vídeo", 540, 255, t, 28.42, 54, OURO, VERDE_ESC, ancora="center")
    pilula(base, "com o professor", cx0 - 60, cy0 + 720, t, 30.34, 46, VERDE, BRANCO)


def b8(base, t, t0, t1):  # na sala, 15 a 30 min, sem equipamento
    tl = t - t0
    def atras():
        palavra_grande(base, "15–30", 540, 400, t, 32.85, 240, BRANCO, ancora="center", sombra=True)
        palavra_grande(base, "minutos", 540, 625, t, 33.70, 98, OURO, ancora="center", sombra=True)
    cena_profundidade(base, R.bg_dia, R.p_alongando, tl, t1 - t0, 560, H + 40, pan=(50, -30), deriva=12,
                      zoom=0.03, atras=atras)
    palavra_pequena(base, "dá pra fazer na sala", 540, 320, t, 31.36, 56, BRANCO, ancora="center", sombra=True)
    pilula(base, "sem equipamento", 540, 1200, t, 34.39, 54, OURO, VERDE_ESC, ancora="center")


def b9a(base, t, t0, t1):  # dezembro aperta
    fundo(base, FUNDO_BRANCO)
    tremor = 6 * math.sin(t * 40) * (1 - prog(t, 36.87, 0.5)) if t >= 36.87 else 0
    objeto_3d(base, R.o_presente_p, R.sombras["o_presente_p"], 540 + tremor, 1050, t, amp_rot=8, periodo=2.2)
    palavra_pequena(base, "e sim,", 540, 470, t, 35.63, 56, VERDE, ancora="center")
    palavra_pequena(base, "dezembro", 540, 540, t, 36.35, 64, VERDE, ancora="center")
    palavra_grande(base, "aperta", 540, 610, t, 36.87, 210, VERDE, ancora="center")


def b10_panetone(base, t, t0, t1):  # 12x de 6,92 — menos que um panetone
    fundo(base, VERDE)
    k = (t - t0) / (t1 - t0)
    ang = 3 * math.sin(2 * math.pi * t / 4.5)
    sp = R.o_panetone.rotate(ang, resample=Image.BICUBIC, expand=True)
    sp = escala(sp, 1.0 + 0.05 * k)
    colar(base, sp, 280 - sp.width / 2 - 40 * k, 900 - sp.height / 2)
    palavra_pequena(base, "são", 610, 380, t, 37.72, 54, BRANCO)
    palavra_grande(base, "12x", 600, 430, t, 38.01, 200, OURO)
    palavra_grande(base, "R$ 6,92", 600, 660, t, 39.02, 108, BRANCO)
    palavra_pequena(base, "ou R$ 67 à vista", 610, 830, t, 39.95, 42, BRANCO)
    pilula(base, "menos que um panetone por mês", 540, 1180, t, 40.67, 44, BRANCO, VERDE_ESC, ancora="center")


def b11(base, t, t0, t1):  # 3 bônus + garantia
    fundo(base, FUNDO_BRANCO)
    colar(base, rret(380, 760, 190, VERDE), 270 - 190, 800 - 380)
    colar(base, R.brilho_ouro, 270 - 420, 800 - 420, 0.55)
    objeto_3d(base, R.o_escudo, R.sombras["o_escudo"], 270, 800, t, amp_rot=7, periodo=3.4)
    pilula(base, "3 bônus incluídos", 560, 520, t, 42.93, 40, VERDE, BRANCO)
    pilula(base, "garantia de 7 dias", 560, 615, t, 44.16, 40, OURO, VERDE_ESC)
    palavra_pequena(base, "não gostou?", 565, 780, t, 45.84, 48, VERDE)
    palavra_grande(base, "devolvem", 560, 840, t, 46.78, 92, VERDE)
    palavra_grande(base, "tudo.", 560, 950, t, 47.31, 92, VERDE)


def b12(base, t, t0, t1):  # CTA: começa o ano novo já se mexendo
    tl = t - t0
    def atras():
        palavra_pequena(base, "começa o", 540, 380, t, 49.03, 64, BRANCO, ancora="center", sombra=True)
        palavra_grande(base, "ANO NOVO", 540, 450, t, 49.49, 170, OURO, ancora="center", sombra=True)
    cena_profundidade(base, R.bg_noite, R.p_celular, tl, t1 - t0, 560, H + 30, pan=(30, -30), deriva=-10,
                      atras=atras)
    pilula(base, "Toque em Saiba mais", 540, 1295, t, 47.99, 58, OURO, VERDE_ESC, ancora="center")


GLOW_ABAIXADA = (0.30, 0.64)  # posição relativa do joelho no recorte (ajustada após ver a imagem)

CENAS = [  # início, cena  (cada troca é corte seco de fundo + whoosh)
    (0.00, b1), (4.10, b2), (6.40, b3), (10.95, b4), (12.50, b5), (17.35, b6), (24.45, b7),
    (31.30, b8), (35.55, b9a), (37.65, b10_panetone), (42.70, b11), (47.90, b12),
]


# ------------------------------------------------------------------ legenda
NUMEROS = [
    (["cento", "e", "dezessete"], "117"), (["cento", "e", "vinte"], "120"),
    (["seis", "e", "noventa", "e", "dois"], "R$ 6,92"), (["quinze"], "15"), (["trinta"], "30"),
    (["doze"], "12"), (["três"], "3"), (["sete"], "7"),
]


def palavras_legenda():
    dados = json.loads(PALAVRAS.read_text(encoding="utf-8"))
    lista = dados["palavras"] if isinstance(dados, dict) else dados
    toks = []
    i = 0
    while i < len(lista):
        for seq, rep in NUMEROS:
            alvo = [w["t"].strip(".,:;!?").lower() for w in lista[i:i + len(seq)]]
            if alvo == seq:
                fim_txt = lista[i + len(seq) - 1]["t"]
                pont = fim_txt[len(fim_txt.rstrip(".,:;!?")):]
                toks.append({"t": rep + pont, "ini": lista[i]["ini"], "fim": lista[i + len(seq) - 1]["fim"]})
                i += len(seq)
                break
        else:
            toks.append(dict(lista[i]))
            i += 1
    blocos, atual = [], []
    for w in toks:
        atual.append(w)
        if w["t"][-1] in ".,:;!?" or len(atual) >= 4:
            blocos.append(atual)
            atual = []
    if atual:
        blocos.append(atual)
    for n, b in enumerate(blocos):
        prox = blocos[n + 1][0]["ini"] if n + 1 < len(blocos) else DUR
        b_ini, b_fim = b[0]["ini"], min(prox, b[-1]["fim"] + 0.8)
        for w in b:
            w["bloco"] = (b_ini, b_fim)
    return blocos


BLOCOS = None
F_LEG = None


def legenda(base, t):
    for b in BLOCOS:
        ini, fim = b[0]["bloco"]
        if ini <= t < fim:
            break
    else:
        return
    palavras = [w["t"].strip(".,:;!").upper() for w in b]
    tam = 54
    f = fonte("ExtraBold", tam)
    esp = f.getlength(" ")
    larg = [f.getlength(p) for p in palavras]
    total = sum(larg) + esp * (len(palavras) - 1)
    while total > 900 and tam > 38:
        tam -= 2
        f = fonte("ExtraBold", tam)
        esp = f.getlength(" ")
        larg = [f.getlength(p) for p in palavras]
        total = sum(larg) + esp * (len(palavras) - 1)
    padx, pady = 30, 18
    bw, bh = int(total + padx * 2), int(tam * 1.25 + pady * 2)
    p = ease(prog(t, ini, 0.12))
    caixa = rret(bw, bh, 24, VERDE_ESC, int(225 * p))
    d = ImageDraw.Draw(caixa)
    x = padx
    for w, txt, lw in zip(b, palavras, larg):
        ativa = w["ini"] <= t
        cor = OURO if (w["ini"] <= t < max(w["fim"], w["ini"] + 0.18)) else (BRANCO if ativa else (190, 210, 200))
        d.text((x, pady + tam * 0.02), txt, font=f, fill=cor + (int(255 * p),))
        x += lw + esp
    y = 1420 + 14 * (1 - p)
    colar(base, caixa, (W - bw) / 2, y)


# ------------------------------------------------------------------ render
def cena_em(t):
    for n in range(len(CENAS) - 1, -1, -1):
        if t >= CENAS[n][0]:
            t1 = CENAS[n + 1][0] if n + 1 < len(CENAS) else DUR
            return CENAS[n][1], CENAS[n][0], t1


def quadro(t):
    base = Image.new("RGBA", (W, H), FUNDO_BRANCO + (255,))
    f, t0, t1 = cena_em(t)
    f(base, t, t0, t1)
    legenda(base, t)
    return base.convert("RGB")


# Efeitos e trilha SÓ de bancos (Pixabay, licença de uso comercial, trilha sem Content ID).
# Regra do usuário: nunca usar efeito gerado por nós. Créditos em _biblioteca/audio_bancos/creditos.csv
BANCO = Path.home() / "Documents" / "Ofertas" / "_biblioteca" / "audio_bancos"
# arquivo -> instante do pico dentro do arquivo (medido com analisar.py), para o pico cair no tempo certo
PICO = {"whoosh_motion": 0.34, "whoosh_effect_1s": 0.36, "impacto_piano": 0.51, "impacto_boom_05": 0.18,
        "pop_bubble_06": 0.12, "tecla_curta": 0.08, "chime_festivo": 0.38, "twinkle_magico": 0.71}
TRILHA = BANCO / "musica" / "christmas_eve_penguin.mp3"   # "Christmas Eve" — penguinmusic (Pixabay)
TRILHA_INICIO = 2.41   # a batida forte da trilha (15,0 s) cai em "Muitas vezes não é a idade" (12,59 s)
# volume da trilha por trecho: a introdução da faixa é baixa (sobe), o miolo fica por baixo da voz e
# cresce na oferta e no CTA (42 s em diante) para fechar com emoção
TRILHA_VOLUME = "if(lt(t,12.4),0.5,if(lt(t,42),0.15,0.15+0.09*min((t-42)/6,1)))"


def eventos_sfx():
    ev = []
    for t_c, _ in CENAS[1:]:  # troca de fundo = whoosh; as duas trocas grandes (fim do gancho, CTA) mais abertas
        ev.append((t_c, "whoosh_effect_1s" if t_c in (4.10, 47.90) else "whoosh_motion", 0.25 if t_c in (4.10, 47.90) else 0.3))
    for t_ in (5.69, 9.66, 11.42, 13.86, 15.73, 16.21, 21.58, 22.53, 23.49, 28.42, 30.34, 32.85, 34.39,
               40.67, 42.93, 44.16, 47.99):
        ev.append((t_, "pop_bubble_06", 0.3))
    for t_ in (11.12, 25.75, 26.44, 27.17):
        ev.append((t_, "tecla_curta", 0.3))
    ev += [(3.16, "impacto_piano", 0.16), (17.52, "impacto_boom_05", 0.2), (36.87, "impacto_boom_05", 0.18),
           (38.01, "chime_festivo", 0.15), (49.49, "twinkle_magico", 1.0)]
    return [(max(0.0, t_ - PICO[a]), BANCO / "sfx" / f"{a}.mp3", v) for t_, a, v in ev]


def mixar_audio(destino: Path):
    ev = eventos_sfx()
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", str(AUDIO), "-i", str(TRILHA)]
    for _, arq, _ in ev:
        cmd += ["-i", str(arq)]
    filtros = [
        "[0:a]aresample=44100,apad=whole_dur=%.2f,asplit=2[v0][vchave]" % DUR,
        # trilha: entra suave, abaixa sozinha quando a voz fala (ducking) e sai em fade no fim
        f"[1:a]aresample=44100,atrim=start={TRILHA_INICIO},asetpts=PTS-STARTPTS,volume='{TRILHA_VOLUME}':eval=frame,"
        f"afade=t=in:d=0.8,afade=t=out:st={DUR - 1.8}:d=1.8,atrim=end={DUR}[mus]",
        "[vchave]aformat=channel_layouts=stereo[vk]",
        "[mus]aformat=channel_layouts=stereo[mus2]",
        "[mus2][vk]sidechaincompress=threshold=0.035:ratio=5:attack=40:release=450:makeup=1[musd]",
    ]
    nomes = ["[v0]", "[musd]"]
    for n, (t_, _, vol) in enumerate(ev, start=2):
        ms = int(t_ * 1000)
        filtros.append(f"[{n}:a]aresample=44100,volume={vol},adelay={ms}|{ms}[s{n}]")
        nomes.append(f"[s{n}]")
    filtros.append("".join(nomes) + f"amix=inputs={len(nomes)}:normalize=0:duration=first[mix]")
    cmd += ["-filter_complex", ";".join(filtros), "-map", "[mix]", "-ac", "2", "-t", str(DUR),
            "-c:a", "pcm_s16le", str(destino.with_suffix(".bruto.wav"))]
    subprocess.run(cmd, check=True)
    # ganho fixo até -14 LUFS (sem compressor na voz), com teto de pico
    med = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(destino.with_suffix(".bruto.wav")),
                          "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    integ = float(med.rsplit("I:", 1)[1].split("LUFS")[0])
    pico = float(med.rsplit("Peak:", 1)[1].split("dBFS")[0])
    ganho = min(-14.0 - integ, -1.0 - pico + 3.0)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(destino.with_suffix(".bruto.wav")), "-af",
                    f"volume={ganho:.2f}dB,alimiter=limit=0.84:attack=1:release=40:level=false",
                    "-c:a", "pcm_s16le", str(destino)], check=True)
    print(f"áudio: {integ:.1f} LUFS, pico {pico:.1f} dBFS, ganho {ganho:+.1f} dB", flush=True)


def main():
    global R, BLOCOS
    R = Recursos()
    BLOCOS = palavras_legenda()
    if "--quadros" in ARGS:
        for ts in ARGS[ARGS.index("--quadros") + 1].split(","):
            quadro(float(ts)).save(WORK / f"q_{float(ts):05.2f}.jpg", quality=88)
            print("quadro", ts, flush=True)
        return
    ate = float(ARGS[ARGS.index("--ate") + 1]) if "--ate" in ARGS else DUR
    wav = WORK / "n01_mix.wav"
    mixar_audio(wav)
    if "--so-audio" in ARGS:
        return
    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                            "-r", str(FPS), "-i", "-", "-i", str(wav), "-map", "0:v", "-map", "1:a",
                            "-c:v", "libx264", "-profile:v", "high", "-preset", "medium", "-crf", "17",
                            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-t", str(ate),
                            "-movflags", "+faststart", str(SAIDA)], stdin=subprocess.PIPE)
    n = int(ate * FPS)
    for i in range(n):
        enc.stdin.write(quadro(i / FPS).tobytes())
        if i % 150 == 0:
            print(f"quadro {i}/{n}", flush=True)
    enc.stdin.close()
    enc.wait()
    print("pronto:", SAIDA, flush=True)


if __name__ == "__main__":
    main()
