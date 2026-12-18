"""Monta a VSL vsl01 do 117 Exercícios BR (16:9, ~4 min) para a página de vendas.

Base em gravação real: b-roll do Pixabay em tela cheia (pan lento, gradiente para o texto), a gravação da área de
membros do usuário dentro de um celular, cards verde/branco com os números e a oferta, legenda queimada com a
palavra falada em dourado. Trilha em duas partes (problema reflexivo → solução esperançosa) e efeitos só de banco.

Uso: python montar_vsl.py <pasta_oferta> [--quadros 1.0,5.2,...] [--so-audio] [--ate SEG]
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

W, H, FPS = 1920, 1080, 30
OFERTA = Path(sys.argv[1])
ARGS = sys.argv[2:]
BR = OFERTA / "02_brutos"
WORK = OFERTA / "_work" / "vsl"
FONTES = Path.home() / ".claude/skills/editar-criativo/kit/fontes"
BANCO = Path.home() / "Documents" / "Ofertas" / "_biblioteca" / "audio_bancos"
AUDIO = OFERTA / "05_audios" / "vsl02.mp3"            # Francisca: só pt-BR (a Thalita multilíngue escorregava p/ sotaque)
PALAVRAS = OFERTA / "05_audios" / "vsl02.palavras.json"
PALAVRAS_BASE = OFERTA / "05_audios" / "vsl01.palavras.json"  # os tempos dos planos foram marcados nesta narração
CAPA = OFERTA / "04_imagens" / "capa_a01.png"
ESCUDO = OFERTA / "04_imagens" / "natal3d" / "recortes" / "o_escudo2.png"
SAIDA = OFERTA / "01_prontos" / "vsl02_117_exercicios_16x9.mp4"


def _palavras(arq):
    d = json.loads(arq.read_text(encoding="utf-8"))
    return d["palavras"] if isinstance(d, dict) else d


_BASE, _NOVA = _palavras(PALAVRAS_BASE), _palavras(PALAVRAS)
assert len(_BASE) == len(_NOVA), "as duas narrações precisam ter o mesmo texto"
_XS = np.array([0.0] + [w["ini"] for w in _BASE] + [_BASE[-1]["fim"]])
_YS = np.array([0.0] + [w["ini"] for w in _NOVA] + [_NOVA[-1]["fim"]])


def R(t):
    """leva um tempo marcado na narração base para a narração atual (mesma palavra, novo instante)."""
    if t >= _XS[-1]:
        return float(_YS[-1] + (t - _XS[-1]))
    return float(np.interp(t, _XS, _YS))


DUR = _NOVA[-1]["fim"] + 1.0

VERDE = (14, 77, 58)
VERDE_ESC = (8, 46, 35)
BRANCO = (255, 255, 255)
FUNDO_BRANCO = (250, 249, 245)
OURO = (242, 193, 78)
VERMELHO = (226, 68, 68)
CINZA = (205, 214, 210)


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


def colar(base, spr, x, y, alpha=1.0):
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
        pedaco.putalpha(pedaco.getchannel("A").point(lambda v: int(v * alpha)))
    base.alpha_composite(pedaco, (x + sx0, y + sy0))


def escala(spr, s):
    if abs(s - 1) < 0.002:
        return spr
    return spr.resize((max(1, int(spr.width * s)), max(1, int(spr.height * s))), Image.BILINEAR)


@lru_cache(maxsize=None)
def texto_spr(txt, peso, tam, cor, sombra=True):
    f = fonte(peso, tam)
    x0, y0, x1, y1 = f.getbbox(txt)
    pad = int(tam * 0.25)
    w, h = x1 - x0 + pad * 2, y1 - y0 + pad * 2
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if sombra:
        sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(sh).text((pad - x0, pad - y0 + tam * 0.05), txt, font=f, fill=(0, 0, 0, 150))
        img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(tam * 0.07)))
    ImageDraw.Draw(img).text((pad - x0, pad - y0), txt, font=f, fill=cor + (255,))
    img.info["pad"] = pad
    return img


# elementos de texto: cada um é (função, kwargs); a função recebe (base, t)
def G(txt, t0, x, y, tam, cor=BRANCO, ancora="left", sombra=True, peso="Black"):
    """palavra grande: escala 0,9 -> 1 no tempo da palavra."""
    t0 = R(t0)
    def f(base, t):
        if t < t0:
            return
        p = ease(prog(t, t0, 0.22))
        spr = texto_spr(txt, peso, tam, cor, sombra)
        sp = escala(spr, 0.9 + 0.1 * p)
        pad = spr.info["pad"] * (0.9 + 0.1 * p)
        xx = x - sp.width / 2 if ancora == "center" else x - pad
        colar(base, sp, xx, y - pad + (spr.height - sp.height) / 2, p)
    return f


def Pq(txt, t0, x, y, tam, cor=BRANCO, ancora="left", sombra=True, peso="Bold"):
    """palavra pequena: sobe e aparece."""
    t0 = R(t0)
    def f(base, t):
        if t < t0:
            return
        p = ease(prog(t, t0, 0.3))
        spr = texto_spr(txt, peso, tam, cor, sombra)
        pad = spr.info["pad"]
        xx = x - spr.width / 2 if ancora == "center" else x - pad
        colar(base, spr, xx, y - pad + 22 * (1 - p), p)
    return f


PILULAS = []  # tempos das pílulas, para o pop


def Pl(txt, t0, x, y, tam=40, fundo=OURO, cor=VERDE_ESC, ancora="left"):
    """pílula cresce da esquerda e o texto é digitado."""
    t0 = R(t0)
    PILULAS.append(t0)
    fnt = fonte("ExtraBold", tam)
    x0, y0, x1, y1 = fnt.getbbox(txt)
    padx, pady = int(tam * 0.6), int(tam * 0.34)
    wf, hf = x1 - x0 + padx * 2, int(tam * 1.0) + pady * 2

    def f(base, t):
        if t < t0:
            return
        p = ease(prog(t, t0, 0.25))
        w = max(hf, int(wf * p))
        img = Image.new("RGBA", (wf + 12, hf + 14), (0, 0, 0, 0))
        sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle((4, 8, w, hf + 4), radius=hf // 2, fill=(0, 0, 0, 70))
        img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(5)))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((2, 2, w, hf), radius=hf // 2, fill=fundo + (255,))
        n = int(clamp((t - t0 - 0.12) / 0.025, 0, len(txt)))
        if n:
            d.text((2 + padx - x0, 2 + (hf - (y1 - y0)) / 2 - y0), txt[:n], font=fnt, fill=cor + (255,))
        colar(base, img, x - wf / 2 if ancora == "center" else x, y)
    return f


def Riscar(t0, x0, x1, y, cor=VERMELHO, esp=10):
    t0 = R(t0)
    def f(base, t):
        if t < t0:
            return
        p = ease(prog(t, t0, 0.3))
        ImageDraw.Draw(base).line((x0, y, x0 + (x1 - x0) * p, y), fill=cor + (255,), width=esp)
    return f


def Linha(t0, x, y, rotulo, valor, tam=50):
    """linha da oferta: rótulo à esquerda, valor dourado à direita, separador fino."""
    t0 = R(t0)
    PILULAS.append(t0)

    def f(base, t):
        if t < t0:
            return
        p = ease(prog(t, t0, 0.3))
        a = texto_spr(rotulo, "Bold", tam, BRANCO, False)
        b = texto_spr(valor, "Black", tam, OURO, False)
        dy = 20 * (1 - p)
        colar(base, a, x - a.info["pad"], y - a.info["pad"] + dy, p)
        colar(base, b, W - x - b.width + b.info["pad"], y - b.info["pad"] + dy, p)
        ImageDraw.Draw(base).line((x, y + tam * 1.45, x + (W - 2 * x) * p, y + tam * 1.45), fill=(255, 255, 255, 60),
                                  width=2)
    return f


def Citacao(t0, linhas, x, y, tam=52):
    t0 = R(t0)
    def f(base, t):
        if t < t0:
            return
        for i, ln in enumerate(linhas):
            ti = t0 + i * 0.5
            if t < ti:
                break
            p = ease(prog(t, ti, 0.35))
            spr = texto_spr(ln, "Bold", tam, VERDE_ESC, False)
            colar(base, spr, x - spr.info["pad"], y + i * tam * 1.35 - spr.info["pad"] + 16 * (1 - p), p)
    return f


def rret(w, h, r, cor, alpha=255):
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(img).rounded_rectangle((0, 0, w - 1, h - 1), radius=r, fill=cor + (alpha,))
    return img


def sombra_spr(spr, desf=22, forca=0.45, dy=18):
    a = spr.getchannel("A").point(lambda v: int(v * forca))
    sh = Image.new("RGBA", (spr.width + desf * 4, spr.height + desf * 4), (0, 0, 0, 0))
    preto = Image.new("RGBA", spr.size, (0, 0, 0, 255))
    preto.putalpha(a)
    sh.alpha_composite(preto, (desf * 2, desf * 2 + dy))
    return sh.filter(ImageFilter.GaussianBlur(desf))


# ------------------------------------------------------------------ fundos e vídeo
def gradiente_radial(c_centro, c_borda):
    yy, xx = np.mgrid[0:H, 0:W]
    d = np.sqrt(((xx - W * 0.5) / (W * 0.75)) ** 2 + ((yy - H * 0.45) / (H * 0.85)) ** 2)
    d = np.clip(d, 0, 1)[..., None]
    arr = np.array(c_centro) * (1 - d) + np.array(c_borda) * d
    return Image.fromarray(arr.astype(np.uint8), "RGB").convert("RGBA")


FUNDO_VERDE = gradiente_radial((22, 96, 72), VERDE_ESC)
FUNDO_CLARO = gradiente_radial((255, 255, 252), (236, 234, 226))


def _escurecer_broll():
    a = np.zeros((H, W), np.float32)
    xx = np.linspace(1, 0, W)[None, :] ** 1.6
    yy = np.linspace(0, 1, H)[:, None] ** 2.2
    a = np.clip(0.62 * xx + 0.70 * yy, 0, 0.82) * 255
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    img.putalpha(Image.fromarray(a.astype(np.uint8)))
    return img


SOMBRA_BROLL = _escurecer_broll()
FOLGA = (96, 54)


class Leitor:
    def __init__(self, arq, w, h, ss=0.0, grade=True):
        self.w, self.h = w, h
        vf = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={FPS}"
        if grade:
            vf += ",eq=contrast=1.05:saturation=1.08"
        self.p = subprocess.Popen(["ffmpeg", "-v", "error", "-stream_loop", "-1", "-ss", str(ss), "-i", str(arq),
                                   "-vf", vf, "-an", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                                  stdout=subprocess.PIPE)
        self.ultimo = Image.new("RGB", (w, h), VERDE)

    def quadro(self):
        n = self.w * self.h * 3
        dados = self.p.stdout.read(n)
        if len(dados) == n:
            self.ultimo = Image.frombytes("RGB", (self.w, self.h), dados)
        return self.ultimo

    def fechar(self):
        try:
            self.p.kill()
        except OSError:
            pass


CEL_W, CEL_H = 470, 836
CEL_X, CEL_Y = 1235, 112


def _moldura_celular():
    borda = 16
    corpo = rret(CEL_W + borda * 2, CEL_H + borda * 2, 64, (18, 18, 20))
    ImageDraw.Draw(corpo).rounded_rectangle((3, 3, corpo.width - 4, corpo.height - 4), radius=62,
                                            outline=(70, 70, 76, 255), width=3)
    mascara = Image.new("L", (CEL_W, CEL_H), 0)
    ImageDraw.Draw(mascara).rounded_rectangle((0, 0, CEL_W - 1, CEL_H - 1), radius=48, fill=255)
    return corpo, mascara, sombra_spr(corpo, 30, 0.55, 26), borda


CEL_CORPO, CEL_MASCARA, CEL_SOMBRA, CEL_BORDA = _moldura_celular()


@lru_cache(maxsize=None)
def capa_card():
    img = Image.open(CAPA).convert("RGB").crop((175, 670, 905, 1760))
    img = img.resize((int(img.width * 560 / img.height), 560), Image.LANCZOS).convert("RGBA")
    m = Image.new("L", img.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, img.width - 1, img.height - 1), radius=28, fill=255)
    img.putalpha(m)
    return img, sombra_spr(img, 26, 0.55, 22)


@lru_cache(maxsize=None)
def escudo():
    img = Image.open(ESCUDO).convert("RGBA")
    img = img.resize((int(img.width * 520 / img.height), 520), Image.LANCZOS)
    return img, sombra_spr(img, 26, 0.5, 24)


# ------------------------------------------------------------------ plano a plano
BIB = Path.home() / "Documents" / "Ofertas" / "_biblioteca" / "videos"


def B(n):
    arq = BR / f"pixabay_video_{n}.mp4"
    return arq if arq.exists() else BIB / f"pixabay_video_{n}.mp4"


A = {k: BR / f"area_{k}.mp4" for k in ("inicio", "modulos", "lista_modulos", "exercicios", "aula", "aula_2")}
X = 120  # margem do texto
C = W / 2

# (início, tipo, fonte, ss, elementos)   tipo: broll | cel | verde | claro | produto | escudo
PLANOS = [
    (0.0, "broll", B(1059), 2.2, [G("UM TESTE SIMPLES", 0.3, X, 640, 104)]),
    (3.0, "broll", B(32937), 1, [Pq("de pé, pés juntos", 3.1, X, 560, 54), G("MÃOS NO CHÃO", 5.4, X, 630, 118),
                                 Pl("sem dobrar os joelhos", 6.9, X, 790)]),
    (8.2, "broll", B(51784), 10, [Pq("pra muita gente…", 8.3, X, 560, 54), G("A MÃO NÃO PASSA", 9.5, X, 630, 96),
                                  G("DA CANELA", 10.2, X, 740, 96, OURO), Pl("e a lombar reclama", 11.2, X, 880, 38,
                                                                           VERMELHO, BRANCO)]),
    (12.7, "verde", None, 0, [Pq("fica comigo nos próximos", 14.5, C, 330, 60, ancora="center"),
                              G("4 MINUTOS", 15.8, C, 420, 200, OURO, "center")]),
    (17.3, "broll", B(61699), 2, [G("NÃO APARECE", 17.8, X, 600, 96), G("DE UM DIA PRO OUTRO", 18.7, X, 710, 96, OURO)]),
    (20.0, "broll", B(84885), 0, [Pq("aparece nas pequenas coisas", 20.0, X, 600, 58),
                                  Pl("amarrar o sapato", 23.1, X, 690, 44),
                                  Pl("e se apoiar na parede", 24.9, X, 790, 44, BRANCO, VERDE_ESC)]),
    (26.2, "broll", B(22597), 1, [Pl("levantar do sofá em 2 etapas", 26.3, X, 760, 44)]),
    (29.0, "broll", B(49421), 1, [Pl("subir a escada no corrimão", 29.1, X, 760, 44)]),
    (31.7, "broll", B(8252), 2, [Pq("virar pra olhar pra trás", 31.8, X, 640, 58),
                                   Pl("e o pescoço trava", 34.9, X, 740, 44, VERMELHO, BRANCO)]),
    (36.4, "broll", B(28043), 0, [G("8 HORAS SENTADO", 36.9, X, 660, 110)]),
    (39.4, "broll", B(83875), 1, [Pq("e no fim do dia…", 38.5, X, 600, 58),
                                  G("CORPO ENFERRUJADO", 40.9, X, 680, 100, OURO)]),
    (42.7, "claro", None, 0, [Pq("e aí acontece uma coisa curiosa", 42.8, C, 380, 60, VERDE, "center", False),
                              G("A GENTE SE ADAPTA", 45.6, C, 470, 140, VERDE, "center", False)]),
    (47.0, "broll", B(34473), 2, [Pl("para de agachar", 47.0, X, 560, 46), Pl("evita o chão", 48.4, X, 660, 46),
                                  Pl("escolhe o elevador", 49.7, X, 760, 46)]),
    (51.3, "broll", B(6096), 1, [Pl("deixa de brincar no chão", 51.4, X, 660, 46),
                                 Pl("deixa de caminhar", 54.4, X, 760, 46, BRANCO, VERDE_ESC)]),
    (56.4, "broll", B(61699), 9, [G("“É NORMAL”", 57.5, X, 620, 120), G("“É DA IDADE”", 58.4, X, 740, 120, OURO)]),
    (59.5, "verde", None, 0, [Pq("só que muitas vezes…", 59.6, C, 300, 60, ancora="center"),
                              G("NÃO É A IDADE", 60.9, C, 390, 210, OURO, "center"),
                              Pq("é o corpo parado tempo demais", 62.5, C, 650, 58, ancora="center"),
                              Pq("na mesma posição, todo santo dia", 64.7, C, 730, 46, CINZA, "center")]),
    (67.2, "claro", None, 0, [Pq("quem percebe isso costuma tentar", 67.3, C, 360, 60, VERDE, "center", False),
                              G("3 JEITOS", 69.5, C, 450, 200, VERDE, "center", False)]),
    (70.6, "broll", B(222279), 1, [Pl("1 · vídeo solto, sem ordem", 70.7, X, 760, 48)]),
    (77.0, "broll", B(39376), 1, [Pl("2 · academia sem mobilidade", 77.2, X, 760, 48)]),
    (81.3, "broll", B(1057), 1, [Pl("3 · parar tudo e esperar passar", 81.4, X, 760, 48)]),
    (84.5, "verde", None, 0, [Pq("o problema dos três é o mesmo", 84.6, C, 330, 60, ancora="center"),
                              G("FALTA UM CAMINHO", 86.6, C, 420, 150, OURO, "center"),
                              Pq("alongar sem ordem não constrói nada", 87.8, C, 640, 54, ancora="center")]),
    (90.6, "claro", None, 0, [Pq("o erro mais comum", 90.7, C, 250, 60, VERDE, "center", False),
                              G("MOBILIDADE SEM", 93.6, C, 350, 140, VERDE, "center", False),
                              G("ESTABILIDADE", 94.8, C, 500, 140, VERDE, "center", False),
                              G("DÁ LESÃO", 95.5, C, 650, 140, VERMELHO, "center", False)]),
    (96.3, "produto", None, 0, [Pq("foi pra isso que existe o", 96.4, 780, 320, 56),
                                G("117 EXERCÍCIOS", 98.0, 780, 400, 124, OURO),
                                Pq("de Mobilidade e Estabilidade", 99.6, 780, 570, 60)]),
    (101.6, "verde", None, 0, [Pq("não é uma lista solta", 101.8, C, 250, 60, ancora="center"),
                               G("MÉTODO EM 3 FASES", 103.9, C, 340, 140, OURO, "center"),
                               Pl("FASE 01 · Mobilidade articular", 104.4, C, 560, 46, BRANCO, VERDE_ESC, "center"),
                               Pl("FASE 02 · Estabilidade e controle", 104.7, C, 660, 46, BRANCO, VERDE_ESC, "center"),
                               Pl("FASE 03 · Mobilidade e desempenho", 105.0, C, 760, 46, BRANCO, VERDE_ESC, "center")]),
    (105.6, "broll", B(293082), 1, [Pl("FASE 01", 105.9, X, 500, 42), G("MOBILIDADE ARTICULAR", 106.8, X, 590, 92),
                                    Pl("ombro", 109.6, X, 760, 44, BRANCO, VERDE_ESC),
                                    Pl("quadril", 110.4, X + 230, 760, 44, BRANCO, VERDE_ESC),
                                    Pl("coluna", 111.3, X + 480, 760, 44, BRANCO, VERDE_ESC)]),
    (113.0, "broll", B(445), 2, [Pl("FASE 02", 113.2, X, 500, 42), G("ESTABILIDADE E CONTROLE", 114.3, X, 590, 88),
                                    Pl("equilíbrio", 116.4, X, 760, 44, BRANCO, VERDE_ESC),
                                    Pl("postura", 117.4, X + 330, 760, 44, BRANCO, VERDE_ESC)]),
    (119.6, "broll", B(35009), 1, [Pl("FASE 03", 120.0, X, 500, 42), G("MOBILIDADE E DESEMPENHO", 121.0, X, 590, 88),
                                   Pl("amplitude + força", 123.5, X, 760, 44, BRANCO, VERDE_ESC),
                                   Pl("menos risco", 125.8, X + 470, 760, 44, BRANCO, VERDE_ESC)]),
    (126.9, "cel", A["lista_modulos"], 0, [G("117", 127.4, X, 250, 200, OURO), Pq("exercícios", 128.3, X, 470, 64),
                                           Pq("por categoria", 129.3, X, 560, 64),
                                           Pq("sem repetição", 131.2, X, 650, 64, OURO)]),
    (132.4, "cel", A["exercicios"], 0, [Pq("cada um já vem com", 132.5, X, 300, 56),
                                        Pl("série", 133.5, X, 400, 50), Pl("repetição", 134.2, X, 500, 50),
                                        Pl("descanso", 135.1, X, 600, 50)]),
    (136.6, "cel", A["exercicios"], 4.2, [G("ABRE,", 137.1, X, 300, 120), G("ESCOLHE", 137.8, X, 440, 120),
                                          G("E SEGUE", 138.7, X, 580, 120, OURO),
                                          Pl("sem improvisar", 139.6, X, 760, 46, BRANCO, VERDE_ESC)]),
    (141.0, "broll", B(151297), 1, [G("15 A 30 MIN", 142.0, X, 560, 130, OURO),
                                    Pl("sem equipamento", 144.5, X, 740, 46),
                                    Pq("a grande maioria usa só o peso do corpo", 146.6, X, 860, 44)]),
    (148.2, "broll", B(293082), 9, [Pl("na sala", 149.1, X, 640, 46), Pl("no quarto", 149.9, X, 740, 46),
                                    Pl("antes do trabalho", 150.6, X, 840, 46)]),
    (151.9, "cel", A["aula"], 0, [Pq("pra não ficar dúvida", 152.0, X, 260, 56),
                                  G("+120 AULAS", 154.5, X, 350, 130, OURO), G("EM VÍDEO", 155.5, X, 500, 130),
                                  Pq("com o professor", 156.3, X, 670, 60)]),
    (156.9, "cel", A["aula_2"], 0, [G("+120 AULAS", 154.5, X, 350, 130, OURO), G("EM VÍDEO", 155.5, X, 500, 130),
                                    Pq("com o professor", 156.3, X, 670, 60),
                                    Pl("cada movimento mostrado", 157.7, X, 770, 46, BRANCO, VERDE_ESC)]),
    (158.8, "cel", A["modulos"], 0, [Pq("e ainda vem um", 158.9, X, 300, 56),
                                     G("CRONOGRAMA", 159.7, X, 390, 110, OURO), G("SEMANAL", 160.3, X, 520, 110),
                                     Pq("o que fazer em cada dia da semana", 161.9, X, 690, 46)]),
    (164.4, "depo", None, 0, [Pq("relato que está na página", 164.6, 260, 250, 46, VERDE, sombra=False),
                              Citacao(169.1, ["“Trabalho sentada o dia inteiro e os",
                                              "exercícios de mobilidade articular",
                                              "passaram a fazer parte da minha rotina.”"], 260, 380, 56),
                              Pq("Helena Ribeiro · contadora, Porto Alegre", 166.1, 260, 640, 44, (120, 120, 120),
                                 sombra=False, peso="Bold")]),
    (176.3, "verde", None, 0, [Pq("o que vem no acesso", 176.4, C, 120, 56, OURO, "center"),
                               Linha(178.8, 260, 250, "Guia dos 117 exercícios", "R$ 97"),
                               Linha(184.2, 260, 360, "+120 aulas em vídeo com o professor", "R$ 97"),
                               Linha(188.2, 260, 470, "Cronograma semanal de mobilidade", "R$ 27"),
                               Linha(191.0, 260, 580, "3 bônus incluídos", "R$ 105"),
                               Pq("Emagrecimento e Definição  ·  Guia CORE  ·  40 Planos de Treino Pesado", 193.1, 260,
                                  680, 34, CINZA)]),
    (200.8, "verde", None, 0, [Pq("tudo isso daria", 200.9, C, 300, 60, ancora="center"),
                               G("R$ 326", 201.8, C, 390, 200, BRANCO, "center"),
                               Riscar(204.2, C - 340, C + 340, 520),
                               Pq("e nem os R$ 147 da tabela", 205.5, C, 660, 56, CINZA, "center")]),
    (207.4, "claro", None, 0, [Pq("sai por", 207.5, C, 210, 64, VERDE, "center", False),
                               G("12x R$ 6,92", 207.9, C, 300, 210, VERDE, "center", False),
                               Pq("ou R$ 67 à vista", 210.9, C, 560, 68, VERDE_ESC, "center", False),
                               Pl("pagamento único", 213.5, 330, 700, 44, VERDE, BRANCO),
                               Pl("sem mensalidade", 214.6, 780, 700, 44, VERDE, BRANCO),
                               Pl("acesso pra sempre", 216.0, 1230, 700, 44, OURO, VERDE_ESC)]),
    (217.4, "escudo", None, 0, [Pq("o risco fica do lado de cá", 217.6, 860, 260, 56),
                                G("7 DIAS", 219.8, 860, 340, 190, OURO),
                                Pq("de garantia incondicional", 220.7, 860, 560, 60),
                                Pl("100% de volta", 229.3, 860, 680, 46),
                                Pl("sem perguntas e sem burocracia", 230.3, 860, 780, 46, BRANCO, VERDE_ESC)]),
    (232.6, "cel", A["inicio"], 0, [G("ACESSO", 232.8, X, 280, 120, OURO), G("IMEDIATO", 233.4, X, 420, 120),
                                    Pq("no WhatsApp e no e-mail", 233.7, X, 590, 58),
                                    Pl("primeiro treino hoje à noite", 237.6, X, 700, 46)]),
    (240.2, "cta", None, 0, [G("CLIQUE NO BOTÃO", 240.3, C, 300, 150, BRANCO, "center"),
                             G("ABAIXO DO VÍDEO", 241.1, C, 470, 150, OURO, "center")]),
]
PLANOS = [(R(p[0]),) + tuple(p[1:]) for p in PLANOS]
TROCAS_FORTES = [p[0] for p in PLANOS if p[1] not in ("broll",)] + [R(105.6)]


def plano_em(t):
    for n in range(len(PLANOS) - 1, -1, -1):
        if t >= PLANOS[n][0]:
            return n


_leitores: dict = {}


def leitor(n, arq, w, h, ss):
    for k in list(_leitores):
        if k != n:
            _leitores.pop(k).fechar()
    if n not in _leitores:
        _leitores[n] = Leitor(arq, w, h, ss)
    return _leitores[n]


def seta(base, t, t0, x, y):
    if t < t0:
        return
    p = ease(prog(t, t0, 0.3))
    dy = 18 * math.sin(2 * math.pi * (t - t0) / 1.0)
    d = ImageDraw.Draw(base)
    a = int(255 * p)
    d.polygon([(x - 70, y + dy), (x + 70, y + dy), (x, y + 90 + dy)], fill=OURO + (a,))
    d.rectangle((x - 26, y - 70 + dy, x + 26, y + dy), fill=OURO + (a,))


def quadro(t):
    n = plano_em(t)
    t0, tipo, arq, ss, elementos = PLANOS[n]
    t1 = PLANOS[n + 1][0] if n + 1 < len(PLANOS) else DUR
    k = (t - t0) / max(t1 - t0, 0.1)
    if tipo == "broll":
        fr = leitor(n, arq, W + FOLGA[0], H + FOLGA[1], ss).quadro()
        dx, dy = (FOLGA[0] * k, FOLGA[1] * k) if n % 2 == 0 else (FOLGA[0] * (1 - k), FOLGA[1] * 0.5)
        base = fr.crop((int(dx), int(dy), int(dx) + W, int(dy) + H)).convert("RGBA")
        base.alpha_composite(SOMBRA_BROLL)
    elif tipo == "claro" or tipo == "depo":
        base = FUNDO_CLARO.copy()
        if tipo == "depo":
            card = rret(1500, 640, 40, BRANCO)
            colar(base, sombra_spr(card, 30, 0.18, 20), 210 - 60, 170 - 60)
            colar(base, card, 210, 170)
            ImageDraw.Draw(base).text((1540, 120), "”", font=fonte("Black", 300), fill=OURO + (255,))
    else:
        base = FUNDO_VERDE.copy()
    if tipo == "cel":
        fr = leitor(n, arq, CEL_W, CEL_H, ss).quadro().convert("RGBA")
        flut = 8 * math.sin(2 * math.pi * t / 4.0)
        colar(base, CEL_SOMBRA, CEL_X - CEL_BORDA - 60, CEL_Y - CEL_BORDA - 60 + flut)
        colar(base, CEL_CORPO, CEL_X - CEL_BORDA, CEL_Y - CEL_BORDA + flut)
        tela = Image.new("RGBA", (CEL_W, CEL_H), (0, 0, 0, 0))
        tela.paste(fr, (0, 0), CEL_MASCARA)
        colar(base, tela, CEL_X, CEL_Y + flut)
    elif tipo == "produto":
        cp, sh = capa_card()
        s = 0.94 + 0.06 * ease(prog(t, t0, 0.5))
        flut = 10 * math.sin(2 * math.pi * t / 4.5)
        colar(base, escala(sh, s), 200 - 52, 170 - 52 + flut)
        colar(base, escala(cp, s), 200, 170 + flut)
    elif tipo == "escudo":
        es, sh = escudo()
        ang = 4 * math.sin(2 * math.pi * t / 3.6)
        flut = 12 * math.sin(2 * math.pi * t / 4.2)
        e2 = es.rotate(ang, resample=Image.BICUBIC, expand=True)
        colar(base, sh, 230 - 52, 200 - 52 + flut + 30)
        colar(base, e2, 230, 200 + flut)
    elif tipo == "cta":
        seta(base, t, R(241.6), C, 790)
        aviso = texto_spr("Este material é informativo e não substitui acompanhamento profissional.", "Bold", 26,
                          CINZA, False)
        colar(base, aviso, C - aviso.width / 2, 1010)
    for el in elementos:
        el(base, t)
    if tipo != "cta":
        legenda(base, t, tipo in ("claro", "depo"))
    return base.convert("RGB")


# ------------------------------------------------------------------ legenda
NUMEROS = [
    (["trezentos", "e", "vinte", "e", "seis", "reais"], "R$ 326"),
    (["cento", "e", "quarenta", "e", "sete"], "147"),
    (["seis", "e", "noventa", "e", "dois"], "R$ 6,92"),
    (["sessenta", "e", "sete", "reais"], "R$ 67"),
    (["noventa", "e", "sete", "reais"], "R$ 97"),
    (["cento", "e", "cinco", "reais"], "R$ 105"),
    (["cento", "e", "dezessete"], "117"), (["cento", "e", "vinte"], "120"),
    (["noventa", "e", "sete"], "97"), (["vinte", "e", "sete"], "27"),
    (["doze", "vezes"], "12x"), (["cem", "por", "cento"], "100%"), (["quatro", "minutos"], "4 minutos"),
    (["sete", "dias"], "7 dias"), (["oito"], "8"), (["quinze"], "15"), (["trinta"], "30"), (["quarenta"], "40"),
]


def palavras_legenda():
    dados = json.loads(PALAVRAS.read_text(encoding="utf-8"))
    lista = dados["palavras"] if isinstance(dados, dict) else dados
    toks, i = [], 0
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
        if w["t"][-1] in ".,:;!?" or len(atual) >= 5:
            blocos.append(atual)
            atual = []
    if atual:
        blocos.append(atual)
    for n, b in enumerate(blocos):
        prox = blocos[n + 1][0]["ini"] if n + 1 < len(blocos) else DUR
        for w in b:
            w["bloco"] = (b[0]["ini"], min(prox, b[-1]["fim"] + 0.7))
    return blocos


BLOCOS = palavras_legenda()


@lru_cache(maxsize=4096)
def legenda_spr(nb, ativa, claro=False):
    b = BLOCOS[nb]
    palavras = [w["t"].strip(".,:;!?") for w in b]
    tam = 52
    f = fonte("ExtraBold", tam)
    esp = f.getlength(" ") + (0 if claro else 8)
    larg = [f.getlength(p) for p in palavras]
    total = int(sum(larg) + esp * (len(palavras) - 1))
    img = Image.new("RGBA", (total + 40, int(tam * 1.6)), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    x = 20
    for i, (p, lw) in enumerate(zip(palavras, larg)):
        if claro:
            cor = (196, 132, 18) if i == ativa else VERDE_ESC
            d.text((x, 6), p, font=f, fill=cor + (255,))
        else:
            cor = OURO if i == ativa else BRANCO
            d.text((x, 6), p, font=f, fill=cor + (255,), stroke_width=5, stroke_fill=(10, 20, 16, 255))
        x += lw + esp
    return img


def legenda(base, t, claro=False):
    for nb, b in enumerate(BLOCOS):
        ini, fim = b[0]["bloco"]
        if ini <= t < fim:
            break
    else:
        return
    ativa = -1
    for i, w in enumerate(b):
        if w["ini"] <= t:
            ativa = i
    spr = legenda_spr(nb, ativa, claro)
    p = ease(prog(t, ini, 0.12))
    colar(base, spr, (W - spr.width) / 2, 952 + 10 * (1 - p), p)


# ------------------------------------------------------------------ áudio (só banco)
PICO = {"whoosh_motion": 0.34, "whoosh_effect_1s": 0.36, "impacto_piano": 0.51, "impacto_boom_05": 0.18,
        "pop_bubble_06": 0.12, "chime_festivo": 0.38, "twinkle_magico": 0.71}
TRILHA_A = BANCO / "musica" / "emotional_piano_atlas.mp3"   # problema: reflexiva (sem Content ID)
TRILHA_B = BANCO / "musica" / "heavenly_grace.mp3"          # solução até o CTA: esperançosa (sem Content ID)
VIRADA = R(96.0)


def eventos_sfx():
    ev = [(t_, "whoosh_motion", 0.22) for t_ in TROCAS_FORTES if t_ > 1]
    ev += [(t_, "pop_bubble_06", 0.22) for t_ in sorted(set(PILULAS))]
    ev += [(R(a), b, v) for a, b, v in [
        (60.9, "impacto_piano", 0.16), (95.5, "impacto_piano", 0.16), (98.0, "impacto_boom_05", 0.14),
        (207.9, "chime_festivo", 0.14), (219.8, "twinkle_magico", 0.9), (15.8, "impacto_boom_05", 0.12)]]
    return [(max(0.0, t_ - PICO[a]), BANCO / "sfx" / f"{a}.mp3", v) for t_, a, v in ev]


def mixar_audio(destino: Path):
    ev = eventos_sfx()
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", str(AUDIO), "-i", str(TRILHA_A), "-i", str(TRILHA_B)]
    for _, arq, _ in ev:
        cmd += ["-i", str(arq)]
    va = "if(lt(t,92),0.20,0.20)"
    vb = f"if(lt(t,{R(200):.1f}),0.15,0.15+0.08*min((t-{R(200):.1f})/10,1))"
    filtros = [
        "[0:a]aresample=44100,apad=whole_dur=%.2f,asplit=2[v0][vk0]" % DUR,
        f"[1:a]aresample=44100,volume='{va}':eval=frame,afade=t=in:d=1.5,afade=t=out:st={VIRADA - 1.2}:d=2.4,"
        f"atrim=end={VIRADA + 1.3},apad=whole_dur={DUR}[ma]",
        f"[2:a]aresample=44100,atrim=end={DUR - VIRADA},afade=t=in:d=1.6,"
        f"afade=t=out:st={DUR - VIRADA - 2.5}:d=2.5,adelay={int(VIRADA * 1000)}|{int(VIRADA * 1000)},"
        f"volume='{vb}':eval=frame,apad=whole_dur={DUR}[mb]",
        "[ma][mb]amix=inputs=2:normalize=0,aformat=channel_layouts=stereo[mus]",
        "[vk0]aformat=channel_layouts=stereo[vk]",
        "[mus][vk]sidechaincompress=threshold=0.035:ratio=5:attack=40:release=500:makeup=1[musd]",
    ]
    nomes = ["[v0]", "[musd]"]
    for n, (t_, _, vol) in enumerate(ev, start=3):
        ms = int(t_ * 1000)
        filtros.append(f"[{n}:a]aresample=44100,volume={vol},adelay={ms}|{ms}[s{n}]")
        nomes.append(f"[s{n}]")
    filtros.append("".join(nomes) + f"amix=inputs={len(nomes)}:normalize=0:duration=first[mix]")
    bruto = destino.with_suffix(".bruto.wav")
    cmd += ["-filter_complex", ";".join(filtros), "-map", "[mix]", "-ac", "2", "-t", str(DUR),
            "-c:a", "pcm_s16le", str(bruto)]
    subprocess.run(cmd, check=True)
    med = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(bruto), "-af", "ebur128=peak=true", "-f", "null", "-"],
                         capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    integ = float(med.rsplit("I:", 1)[1].split("LUFS")[0])
    ganho = -14.0 - integ
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(bruto), "-af",
                    f"volume={ganho:.2f}dB,alimiter=limit=0.84:attack=1:release=40:level=false",
                    "-c:a", "pcm_s16le", str(destino)], check=True)
    print(f"áudio: {integ:.1f} LUFS -> ganho {ganho:+.1f} dB", flush=True)


# ------------------------------------------------------------------ main
def main():
    WORK.mkdir(parents=True, exist_ok=True)
    if "--quadros" in ARGS:
        for ts in ARGS[ARGS.index("--quadros") + 1].split(","):
            t = float(ts)
            n = plano_em(t)
            _leitores.clear()
            # posiciona o leitor no tempo certo do plano
            t0, tipo, arq, ss, _ = PLANOS[n]
            if tipo in ("broll", "cel"):
                w, h = (W + FOLGA[0], H + FOLGA[1]) if tipo == "broll" else (CEL_W, CEL_H)
                _leitores[n] = Leitor(arq, w, h, ss + (t - t0))
            quadro(t).save(WORK / f"q_{t:06.2f}.jpg", quality=88)
            for l in _leitores.values():
                l.fechar()
            _leitores.clear()
            print("quadro", ts, flush=True)
        return
    ate = float(ARGS[ARGS.index("--ate") + 1]) if "--ate" in ARGS else DUR
    wav = WORK / "vsl01_mix.wav"
    mixar_audio(wav)
    if "--so-audio" in ARGS:
        return
    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                            "-r", str(FPS), "-i", "-", "-i", str(wav), "-map", "0:v", "-map", "1:a",
                            "-c:v", "libx264", "-profile:v", "high", "-preset", "medium", "-crf", "18",
                            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-t", str(ate),
                            "-movflags", "+faststart", str(SAIDA)], stdin=subprocess.PIPE)
    n = int(ate * FPS)
    for i in range(n):
        enc.stdin.write(quadro(i / FPS).tobytes())
        if i % 300 == 0:
            print(f"quadro {i}/{n}", flush=True)
    enc.stdin.close()
    enc.wait()
    for l in _leitores.values():
        l.fechar()
    print("pronto:", SAIDA, flush=True)


if __name__ == "__main__":
    main()
