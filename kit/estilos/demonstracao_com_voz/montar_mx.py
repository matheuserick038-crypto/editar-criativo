"""Montagem dos anúncios verticais do México (1080x1920, 30 fps).

    python _work/montar_mx.py r1 [--guia] [--quadros 0,1.2,5] [--saida pasta]

Aceita um id (planos/<id>.json) ou o caminho de um plano. Documentação: time/25-montagem.md
"""
from __future__ import annotations

import argparse
import json
import math
import queue
import re
import subprocess
import sys
import threading
import time
import unicodedata
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

RAIZ = Path(__file__).resolve().parent.parent
WORK = RAIZ / "_work"
FONTES = Path.home() / ".claude/skills/editar-criativo/kit/fontes"
F_EXTRA, F_BOLD = FONTES / "Poppins-ExtraBold.ttf", FONTES / "Poppins-Bold.ttf"

W, H, FPS = 1080, 1920, 30
MARGEM = 65
FAIXA_Y = (285, 475)
LEG_Y = (1090, 1240)
CAUDA = 0.6                 # segundos depois da última palavra
ADIANTO = 0.05              # corte e legenda entram um nada antes da palavra
SLIDE = 7                   # quadros do deslize (efeito whoosh)
FOLGA = 1.045               # sobra de imagem usada pelo zoom lento
QUADRO_Y, QUADRO_LADO = 500, 1080
DIV_CIMA, DIV_BAIXO = (490, 1012), (1020, 1920)     # painéis da tela dividida
ROXO, LARANJA, TINTA, BRANCO = "#7C3AED", "#F97316", "#111111", "#FFFFFF"
cv2.setNumThreads(4)
# A imagem corre em NV12 (Y inteiro + UV pela metade), como sai e entra no H.264: metade da memória, sem ida e volta a RGB.
KY = np.float32([0.0722, 0.7152, 0.2126]) * 219 / 255                      # BGR -> Y (BT.709, faixa de TV)
KU = np.float32([0.5, -0.38543, -0.11457]) * 224 / 255
KV = np.float32([-0.04585, -0.45415, 0.5]) * 224 / 255
EXT_IMG = {".jpg", ".jpeg", ".png", ".webp"}


# ───────────────────────── plano e narração ─────────────────────────
def carregar_plano(alvo: str) -> tuple[dict, str]:
    """Devolve (plano, nome do arquivo de saída)."""
    p = Path(alvo)
    if p.suffix != ".json":
        p = RAIZ / "planos" / f"{alvo}.json"
    elif not p.is_file():
        p = next((b / alvo for b in (RAIZ, WORK) if (b / alvo).is_file()), p)
    if not p.is_file():
        raise SystemExit(f"ERRO: plano não encontrado: {p}")
    return json.loads(p.read_text(encoding="utf-8")), p.stem


def narracao(ident: str, guia: bool) -> tuple[Path, list[dict]]:
    pasta = RAIZ / "05_audios" / ("guia" if guia else "")
    js = pasta / f"{ident}.palavras.json"
    audio = next((pasta / f"{ident}{e}" for e in (".wav", ".mp3", ".m4a") if (pasta / f"{ident}{e}").is_file()), None)
    if not js.is_file() or audio is None:
        raise SystemExit(f"ERRO: falta a narração de {ident} em {pasta}" + ("" if guia else " (use --guia para a voz-guia)"))
    return audio, json.loads(js.read_text(encoding="utf-8"))


def caminho_midia(m: str) -> Path:
    p = Path(m)
    return p if p.is_absolute() else RAIZ / p


@lru_cache(None)
def sonda(arq: str) -> dict:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height,avg_frame_rate,color_space,duration:format=duration", "-of", "json", arq],
                       capture_output=True, text=True, encoding="utf-8")
    d = json.loads(r.stdout or "{}")
    if not d.get("streams"):
        raise SystemExit(f"ERRO: não consegui ler o vídeo {arq}: {r.stderr.strip()}")
    s = d["streams"][0]
    n, de = (s.get("avg_frame_rate") or "30/1").split("/")
    fps = float(n) / float(de) if float(de) else 30.0
    return {"fps": min(max(fps, 1), 60), "dur": float(s.get("duration") or d["format"].get("duration") or 0),
            "matriz": "bt601" if s.get("color_space") in ("smpte170m", "bt470bg") else "bt709"}


def duracao_final(palavras: list[dict]) -> float:
    """Última palavra + cauda, em quadros inteiros."""
    return round((palavras[-1]["fim"] + CAUDA) * FPS) / FPS


def validar(plano: dict, palavras: list[dict]) -> tuple[list[str], list[str]]:
    """(erros, avisos) do plano. Erro impede a montagem."""
    erros, avisos = [], []
    cenas = plano.get("cenas") or []
    if len(plano.get("faixa", {}).get("linhas", [])) != 3:
        erros.append("faixa precisa de exatamente 3 linhas")
    if not cenas:
        return erros + ["plano sem cenas"], avisos
    if cenas[0].get("desde") != 0:
        erros.append("a primeira cena precisa ter desde = 0")
    ant = -1
    for i, c in enumerate(cenas):
        d = c.get("desde")
        if not isinstance(d, int) or d <= ant or d >= len(palavras):
            erros.append(f"cena {i}: desde={d} fora de ordem ou fora da narração (0 a {len(palavras) - 1})")
        else:
            ant = d
        lay = c.get("layout", "cheia")
        if lay not in ("cheia", "quadro", "dividida"):
            erros.append(f"cena {i}: layout desconhecido {lay!r}")
        if lay == "dividida" and not c.get("midia2"):
            erros.append(f"cena {i}: tela dividida sem midia2")
        if c.get("texto2") and lay != "dividida":
            avisos.append(f"cena {i}: texto2 só aparece na tela dividida")
        if float(c.get("velocidade") or 1) <= 0:
            erros.append(f"cena {i}: velocidade precisa ser maior que zero")
        for k, ini in (("midia", "inicio"), ("midia2", "inicio2")):
            m = c.get(k)
            if not m:
                if k == "midia":
                    erros.append(f"cena {i}: sem midia")
                continue
            arq = caminho_midia(m)
            if not arq.is_file():
                erros.append(f"cena {i}: arquivo inexistente {m}")
            elif arq.suffix.lower() not in EXT_IMG:
                dur = sonda(str(arq))["dur"]
                if float(c.get(ini) or 0) > dur - 0.4:
                    erros.append(f"cena {i}: {ini}={c[ini]} passa do fim de {m} ({dur:.1f} s)")
    if plano.get("musica") and not caminho_midia(plano["musica"]).is_file():
        erros.append(f"música inexistente {plano['musica']}")
    if not erros:
        ini = inicios(plano, palavras)
        for i, (a, b) in enumerate(zip(ini, ini[1:])):
            s = (b - a) / FPS
            if s > 4.05 or s < 0.8:
                avisos.append(f"cena {i}: dura {s:.1f} s (o contrato pede 2 a 4 s)")
    return erros, avisos


def inicios(plano: dict, palavras: list[dict]) -> list[int]:
    """Quadro inicial de cada cena, mais o quadro final do vídeo."""
    r = [max(0, round((palavras[c["desde"]]["inicio"] - ADIANTO) * FPS)) for c in plano["cenas"]]
    r[0] = 0
    return r + [round(duracao_final(palavras) * FPS)]


# ───────────────────────── legenda: texto ─────────────────────────
UNID = {"cero": 0, "un": 1, "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7,
        "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12, "trece": 13, "catorce": 14, "quince": 15,
        "dieciseis": 16, "diecisiete": 17, "dieciocho": 18, "diecinueve": 19, "veinte": 20, "veintiuno": 21,
        "veintiun": 21, "veintidos": 22, "veintitres": 23, "veinticuatro": 24, "veinticinco": 25, "veintiseis": 26,
        "veintisiete": 27, "veintiocho": 28, "veintinueve": 29}
DEZ = {"treinta": 30, "cuarenta": 40, "cincuenta": 50, "sesenta": 60, "setenta": 70, "ochenta": 80, "noventa": 90}
CEM = {"cien": 100, "ciento": 100, "doscientos": 200, "trescientos": 300, "cuatrocientos": 400, "quinientos": 500,
       "seiscientos": 600, "setecientos": 700, "ochocientos": 800, "novecientos": 900}
PRECOS = {197, 297}
PONT = ".,;:"


def _nu(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower())
    return re.sub(r"[^a-z0-9]", "", "".join(c for c in s if not unicodedata.combining(c)))


def _numero(ps: list[str], i: int) -> tuple[int, int]:
    """Lê um número por extenso a partir de i. Devolve (valor, quantas palavras); 0 palavras = não é número."""
    def fecha(k):                                   # pontuação depois da palavra encerra o número
        return ps[k][-1] in ".,;:?!»"
    v, k = 0, i
    if _nu(ps[k]) in CEM:
        v, k = CEM[_nu(ps[k])], k + 1
        if fecha(k - 1) or k >= len(ps):
            return v, k - i
    if k < len(ps) and _nu(ps[k]) in DEZ:
        v, k = v + DEZ[_nu(ps[k])], k + 1
        if not fecha(k - 1) and k + 1 < len(ps) and _nu(ps[k]) == "y" and 0 < UNID.get(_nu(ps[k + 1]), 0) < 10:
            v, k = v + UNID[_nu(ps[k + 1])], k + 2
    elif k < len(ps) and _nu(ps[k]) in UNID:
        v, k = v + UNID[_nu(ps[k])], k + 1
    return v, k - i


def fichas(palavras: list[dict]) -> list[dict]:
    """Palavras da tela: número por extenso vira algarismo e ocupa o tempo de todas as palavras que o formam."""
    ps = [p["palavra"] for p in palavras]
    saida, i = [], 0
    while i < len(ps):
        v, n = _numero(ps, i)
        if n and (v >= 5):                          # "un solo pago", "dos maneras" continuam por extenso
            pre = re.match(r"^[¿¡«]*", ps[i]).group()
            t, fim = str(v), i + n
            if fim < len(ps) and _nu(ps[fim]) == "pesos" and ps[fim - 1][-1] not in PONT:
                t, fim = f"${v}", fim + 1
            elif v in PRECOS:
                t = f"${v}"
            t = pre + t + re.search(r"[^\w]*$", ps[fim - 1]).group()
        else:
            t, fim = ps[i], i + 1
        saida.append({"t": t, "ini": palavras[i]["inicio"], "fim": palavras[fim - 1]["fim"], "idx": i})
        i = fim
    k = 0
    while k + 2 < len(saida):                       # "10 a 15" anda junto na tela
        a, b, c = saida[k:k + 3]
        if a["t"].isdigit() and b["t"] == "a" and re.match(r"^\d+\W*$", c["t"]):
            saida[k:k + 3] = [{"t": f"{a['t']} a {c['t']}", "ini": a["ini"], "fim": c["fim"], "idx": a["idx"]}]
        k += 1
    return saida


FRACAS = {"de", "del", "la", "el", "los", "las", "y", "o", "con", "por", "en", "a", "al", "tu", "su", "un", "una",
          "se", "te", "no", "para", "que", "como", "es", "lo", "si", "esta", "ese", "esa", "son", "mas", "le", "sin"}


JUNTAS = {("plan", "completo"), ("solo", "pago"), ("ver", "detalles"), ("la", "foto")}


def visivel(g: list[dict]) -> list[str]:
    """Texto do bloco em caixa alta. Vírgula e dois-pontos ficam só no meio; no fim do bloco a quebra já é a pausa."""
    return [x["t"].rstrip(".;").upper() for x in g[:-1]] + [g[-1]["t"].rstrip(PONT).upper()]


def agrupar(fs: list[dict], plano: dict) -> list[dict]:
    """Blocos de 2 a 4 palavras por programação dinâmica: respeita a pontuação, não deixa artigo pendurado no
    fim nem palavra sozinha, e na tela dividida cabe em uma linha só."""
    cortes = {c["desde"]: c.get("layout", "cheia") for c in plano["cenas"]}
    so_uma = {c["desde"]: bool(c.get("legenda_uma")) for c in plano["cenas"]}
    lay, uma_l, atual, uma_at = [], [], "cheia", False
    bordas_cena = set(plano.get("quebras") or [])       # quebras pedidas no plano (índice da palavra que abre bloco)
    k0 = -1
    for f in fs:
        for d, l in cortes.items():
            if k0 < d <= f["idx"]:
                if (l == "dividida") != (atual == "dividida"):
                    bordas_cena.add(f["idx"])       # troca de/para dividida: o bloco não atravessa
                atual, uma_at = l, so_uma[d]
        k0 = f["idx"]
        lay.append(atual)
        uma_l.append(uma_at)
    n = len(fs)
    INF = 1e9
    custo, volta = [0.0] + [INF] * n, [0] * (n + 1)
    for j in range(1, n + 1):
        for i in range(max(0, j - 5), j):
            g = fs[i:j]
            if any(x["idx"] in bordas_cena for x in g[1:]):
                continue
            uma = lay[i] == "dividida" or any(uma_l[i:j]) or j - i == 5      # 5 palavras: só se couberem em uma linha
            linhas = quebrar(visivel(g), uma)
            if linhas is None and j - i > 1:
                continue
            c = {1: 0.0, 2: 1.0, 3: 0.0, 4: 0.6, 5: 4.0}[j - i]
            dura = (fs[j]["ini"] if j < n else fs[-1]["fim"] + 0.45) - g[0]["ini"]
            if dura < 0.5:                          # rápido demais para ler: junta ao vizinho
                c += 16.0 if dura < 0.3 else 5.0
            if j - i == 1:
                c = 1.5 if g[0]["t"].startswith("$") else 3.0 if len(g[0]["t"]) >= 9 else 7.0
            for a, b in zip(g, g[1:]):              # pontuação ou pausa no meio do bloco
                if re.search(r"[.?!:]»?$", a["t"]):
                    c += 14
                elif re.search(r"[,;]$", a["t"]):
                    c += 4
                c += 6 * max(0.0, min(b["ini"] - a["fim"], 1.0) - 0.2)
                if b["t"][0] in "¿¡":
                    c += 14
            ult = g[-1]["t"]
            if j < n and not re.search(r"[.,;:?!»]$", ult):
                c += 2.0
                if (_nu(ult), _nu(fs[j]["t"])) in JUNTAS:
                    c += 9.0
                if _nu(ult) in FRACAS:
                    c += 4.0
                if re.match(r"^\d+$", ult) and _nu(fs[j]["t"]) in ("videos", "ejercicios", "dias", "minutos", "a"):
                    c += 4.0
            if custo[i] + c < custo[j]:
                custo[j], volta[j] = custo[i] + c, i
    grupos, j = [], n
    while j > 0:
        i = volta[j]
        grupos.append({"fichas": fs[i:j], "uma": lay[i] == "dividida" or any(uma_l[i:j]) or j - i == 5})
        j = i
    grupos.reverse()
    for g, prox in zip(grupos, grupos[1:] + [None]):
        g["ini"] = max(0.0, g["fichas"][0]["ini"] - ADIANTO)
        fim = g["fichas"][-1]["fim"] + 0.45
        g["fim"] = min(fim, prox["fichas"][0]["ini"] - ADIANTO) if prox else fim
        if g is grupos[0] and g["ini"] < 0.5:
            g["ini"] = 0.0                          # o gancho já aparece no quadro 0
        g["textos"] = visivel(g["fichas"])
    for g in grupos:                                # mesma conta dos cortes: a legenda velha não invade a cena nova
        g["ini"], g["fim"] = round(g["ini"] * FPS) / FPS, round(g["fim"] * FPS) / FPS
    return grupos


# ───────────────────────── desenho de texto ─────────────────────────
S = 2                                               # tudo é desenhado no dobro e reduzido: borda lisa


@lru_cache(None)
def fonte(arq: Path, tam: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(arq), tam * S)


def larg(t: str, arq: Path, tam: int) -> float:
    return fonte(arq, tam).getlength(t) / S


def cap(arq: Path, tam: int) -> float:
    b = fonte(arq, tam).getbbox("H", anchor="ls")
    return -b[1] / S


class Camada:
    """Recorte RGBA pronto para compor (pré-multiplicado) com a posição na tela."""

    def __init__(self, img: Image.Image, x: int, y: int, caixa: tuple | None = None):
        a = np.asarray(img, dtype=np.float32)
        x0, y0 = max(0, -x), max(0, -y)
        a = a[y0:min(a.shape[0], H - y), x0:min(a.shape[1], W - x)]
        ly, lx = a[:, :, 3].max(axis=1).nonzero()[0], a[:, :, 3].max(axis=0).nonzero()[0]
        a = a[ly[0]:ly[-1] + 1, lx[0]:lx[-1] + 1]                # só a área com desenho
        x0, y0 = x0 + int(lx[0]), y0 + int(ly[0])
        self.x, self.y, self.caixa = x + x0, y + y0, caixa       # caixa = texto/forma sem a sombra
        self.alfa = a[:, :, 3:4]
        self.cor = a[:, :, 2::-1] * (self.alfa / 255.0)          # BGR pré-multiplicado (o verificador usa)
        px, py = self.x % 2, self.y % 2                          # alinha ao par, por causa do UV
        h, w = a.shape[:2]
        borda = (py, (h + py) % 2, px, (w + px) % 2)
        c = cv2.copyMakeBorder(self.cor, *borda, cv2.BORDER_CONSTANT)
        al = cv2.copyMakeBorder(self.alfa[:, :, 0] / 255.0, *borda, cv2.BORDER_CONSTANT)
        meio = (c.shape[1] // 2, c.shape[0] // 2)
        uv = cv2.resize(np.dstack([c @ KU + 128 * al, c @ KV + 128 * al]), meio, interpolation=cv2.INTER_AREA)
        a2 = cv2.resize(al, meio, interpolation=cv2.INTER_AREA)
        # (linha, coluna, 1 - alfa, cor) de cada plano
        self.planos = ((self.y - py, self.x - px, 1 - al, c @ KY + 16 * al),
                       ((self.y - py) // 2, (self.x - px) // 2, np.dstack([1 - a2, 1 - a2]), uv))

    def compor(self, q: tuple, forca: float = 1.0) -> None:
        for plano, (y, x, inv, cor) in zip(q, self.planos):
            if forca < 0.999:
                inv, cor = 1 - (1 - inv) * forca, cor * forca
            roi = plano[y:y + inv.shape[0], x:x + inv.shape[1]]
            roi[:] = cv2.convertScaleAbs(cv2.add(cv2.multiply(roi, inv, dtype=cv2.CV_32F), cor))


def para_bgr(q: tuple) -> np.ndarray:
    y = (q[0].astype(np.float32) - 16) * 255 / 219
    uv = (cv2.resize(q[1], (q[0].shape[1], q[0].shape[0]), interpolation=cv2.INTER_LINEAR).astype(np.float32) - 128) * 255 / 224
    u, v = uv[:, :, 0], uv[:, :, 1]
    return np.clip(np.dstack([y + 1.8556 * u, y - 0.18732 * u - 0.46812 * v, y + 1.5748 * v]) + 0.5, 0, 255).astype(np.uint8)


def _tela(w: int, h: int) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    return img, ImageDraw.Draw(img)


def _final(img: Image.Image, dy: int, raio: int, op: float, escala: float = 1.0) -> Image.Image:
    """Reduz, aplica sombra suave e (opcional) escala em torno do centro."""
    img = img.resize((img.width // S, img.height // S), Image.LANCZOS)
    s = Image.new("RGBA", img.size, (0, 0, 0, 0))
    s.putalpha(img.getchannel("A").point(lambda v: int(v * op)))
    fundo = Image.new("RGBA", img.size, (0, 0, 0, 0))
    fundo.alpha_composite(s.filter(ImageFilter.GaussianBlur(raio)), (0, dy))
    fundo.alpha_composite(img)
    if abs(escala - 1) > 1e-3:
        w, h = fundo.size
        m = fundo.resize((max(1, round(w * escala)), max(1, round(h * escala))), Image.LANCZOS)
        fundo = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ox, oy = (w - m.width) // 2, (h - m.height) // 2
        if ox >= 0 and oy >= 0:
            fundo.paste(m, (ox, oy))
        else:
            fundo.paste(m.crop((-min(ox, 0), -min(oy, 0), -min(ox, 0) + w, -min(oy, 0) + h)), (max(ox, 0), max(oy, 0)))
    return fundo


def _ajusta(t: str, arq: Path, tam: int, maximo: float) -> int:
    while tam > 24 and larg(t, arq, tam) > maximo:
        tam -= 1
    return tam


def desenhar_faixa(f: dict) -> Camada:
    """Título em duas linhas e o preço numa tarja invertida, com o valor maior que tudo."""
    cor, ct = f.get("cor") or LARANJA, f.get("cor_texto") or TINTA
    l1, l2, l3 = f["linhas"]
    m = 40
    x0, y0 = MARGEM, FAIXA_Y[0]
    w, h = W - 2 * MARGEM, FAIXA_Y[1] - FAIXA_Y[0]
    img, d = _tela(w + 2 * m, h + 2 * m)
    d.rounded_rectangle([m * S, m * S, (m + w) * S - 1, (m + h) * S - 1], radius=34 * S, fill=cor)
    cx = m + w / 2
    tam = min(_ajusta(l1, F_EXTRA, 50, w - 64), _ajusta(l2, F_EXTRA, 50, w - 64))
    for t, base in ((l1, m + 52), (l2, m + 103)):
        d.text((cx * S, base * S), t, font=fonte(F_EXTRA, tam), fill=ct, anchor="ms")
    # tarja do preço: "Desde | $197 MXN | · Pago único"
    mt = re.search(r"\$\s?\d[\d.,]*(?:\s?MXN)?", l3)
    partes = [(l3, 1)] if not mt else [(l3[:mt.start()].strip(), 0), (mt.group(), 1), (l3[mt.end():].strip(), 0)]
    partes = [p for p in partes if p[0]]
    escuro = sum(int(ct.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)) < 380
    fundo, valor, resto = (ct, "#FFB020" if cor.upper() == LARANJA else cor, BRANCO) if escuro else (ct, cor, TINTA)
    tg, tp = 46, 34
    gap = 14
    def total():
        return sum(larg(t, F_EXTRA if v else F_BOLD, tg if v else tp) for t, v in partes) + gap * (len(partes) - 1)
    while total() > w - 100:
        tg, tp = tg - 1, tp - 1
    lt = total() + 56
    cy0, cy1 = m + 121, m + h - 12
    d.rounded_rectangle([(cx - lt / 2) * S, cy0 * S, (cx + lt / 2) * S, cy1 * S], radius=int((cy1 - cy0) / 2 * S), fill=fundo)
    x, base = cx - total() / 2, (cy0 + cy1) / 2 + cap(F_EXTRA, tg) / 2
    for t, v in partes:
        a, tm = (F_EXTRA, tg) if v else (F_BOLD, tp)
        by = base if v else (cy0 + cy1) / 2 + cap(F_BOLD, tp) / 2
        d.text((x * S, by * S), t, font=fonte(a, tm), fill=valor if v else resto, anchor="ls")
        x += larg(t, a, tm) + gap
    return Camada(_final(img, 6, 11, 0.38), x0 - m, y0 - m, (x0, y0, x0 + w, y0 + h))


@lru_cache(None)
def desenhar_etiqueta(texto: str, y0: int, alt: int, escala: float = 1.0) -> Camada:
    texto = " ".join(texto.split())
    m, pad = 36, 34
    tam = _ajusta(texto, F_EXTRA, round(alt * 0.55), W - 2 * MARGEM - 2 * pad)
    w = math.ceil(larg(texto, F_EXTRA, tam)) + 2 * pad
    img, d = _tela(w + 2 * m, alt + 2 * m)
    d.rounded_rectangle([m * S, m * S, (m + w) * S - 1, (m + alt) * S - 1], radius=alt * S // 2, fill=BRANCO)
    d.text(((m + w / 2) * S, (m + alt / 2 + cap(F_EXTRA, tam) / 2) * S), texto, font=fonte(F_EXTRA, tam),
           fill=TINTA, anchor="ms")
    x = (W - w) // 2
    return Camada(_final(img, 5, 9, 0.42, escala), x - m, y0 - m, (x, y0, x + w, y0 + alt))


TAM_LEG, GAP, PADX, ALT_LINHA, ENTRE = 64, 25, 12, 68, 8
LARG_LEG = W - 2 * MARGEM - 2 * PADX


@lru_cache(None)
def _quebrar(ts: tuple, uma: bool):
    def lw(a):
        return sum(larg(t, F_EXTRA, TAM_LEG) for t in a) + GAP * (len(a) - 1)
    if lw(ts) <= LARG_LEG:
        return (ts,)
    if uma:
        return None
    ops = [(max(lw(ts[:k]), lw(ts[k:])), k) for k in range(1, len(ts))]
    ops = [o for o in ops if o[0] <= LARG_LEG]
    if not ops:
        return None
    k = min(ops)[1]
    return ts[:k], ts[k:]


def quebrar(ts: list[str], uma: bool = False):
    return _quebrar(tuple(ts), uma)


@lru_cache(None)
def desenhar_legenda(ts: tuple, ativo: int, uma: bool, cor_caixa: str, cor_ativa: str, escala: float) -> Camada:
    linhas = _quebrar(ts, uma)
    tam, gap = TAM_LEG, GAP
    if linhas is None:                              # palavra única maior que a linha: encolhe
        linhas = (ts,)
        while tam > 30 and sum(larg(t, F_EXTRA, tam) for t in ts) + gap * (len(ts) - 1) > LARG_LEG:
            tam -= 1
    topo = LEG_Y[0] - 40
    img, d = _tela(W, LEG_Y[1] - LEG_Y[0] + 80)
    centro = 1172 if uma else (LEG_Y[0] + LEG_Y[1]) / 2
    alt = ALT_LINHA * len(linhas) + ENTRE * (len(linhas) - 1)
    y, k = centro - alt / 2 - topo, 0
    x_min, x_max = W, 0
    f, c = fonte(F_EXTRA, tam), cap(F_EXTRA, tam)
    marcas = []
    for ln in linhas:
        ws = [larg(t, F_EXTRA, tam) for t in ln]
        x = (W - sum(ws) - gap * (len(ln) - 1)) / 2
        base = y + ALT_LINHA / 2 + c / 2
        x_min, x_max = min(x_min, x - PADX), max(x_max, x + sum(ws) + gap * (len(ln) - 1) + PADX)
        for t, w in zip(ln, ws):
            marcas.append((t, x, base, w, y, k == ativo))
            x, k = x + w + gap, k + 1
        y += ALT_LINHA + ENTRE
    for t, x, base, w, y, at in marcas:             # primeiro os brancos, depois a caixa por cima do contorno deles
        if not at:
            d.text((x * S, base * S), t, font=f, fill=BRANCO, anchor="ls", stroke_width=5 * S, stroke_fill="#0E0E12")
    for t, x, base, w, y, at in marcas:
        if at:
            d.rounded_rectangle([(x - PADX) * S, y * S, (x + w + PADX) * S, (y + ALT_LINHA) * S], radius=15 * S, fill=cor_caixa)
            d.text((x * S, base * S), t, font=f, fill=cor_ativa, anchor="ls")
    a = np.asarray(img)[:, :, 3].max(axis=1).nonzero()[0]
    caixa = (math.floor(x_min), topo + int(a[0]) // S, math.ceil(x_max), topo + math.ceil((int(a[-1]) + 1) / S))
    return Camada(_final(img, 5, 7, 0.55, escala), 0, topo, caixa)


# ───────────────────────── textos no tempo ─────────────────────────
class Textos:
    """Faixa, etiquetas e legenda: função pura do tempo (o verificador usa a mesma classe)."""

    def __init__(self, plano: dict, palavras: list[dict]):
        self.plano, self.ini = plano, inicios(plano, palavras)
        self.faixa = desenhar_faixa(plano["faixa"])
        self.grupos = agrupar(fichas(palavras), plano)
        roxa = (plano["faixa"].get("cor") or "").upper() == ROXO
        self.cores = (LARANJA, TINTA) if roxa else (ROXO, BRANCO)

    def legenda(self, t: float):
        for g in self.grupos:
            if g["ini"] <= t < g["fim"]:
                at = 0
                for k, f in enumerate(g["fichas"]):
                    if t >= f["ini"] - ADIANTO:
                        at = k
                q = int((t - g["ini"]) * FPS + 1e-6)
                return desenhar_legenda(tuple(g["textos"]), at, g["uma"], *self.cores, (0.93, 0.98)[q] if q < 2 else 1.0)
        return None

    def etiquetas(self, n: int) -> list[tuple[Camada, float]]:
        i = max(k for k, a in enumerate(self.ini[:-1]) if a <= n)
        c, q = self.plano["cenas"][i], n - self.ini[i]
        div = c.get("layout") == "dividida"
        saida = []
        for chave, y, alt in (("texto", 503, 68) if div else ("texto", 512, 80), ("texto2", 1027, 66)):
            t = c.get(chave)
            if not t or (chave == "texto2" and not div):
                continue
            ant = self.plano["cenas"][i - 1] if i else None
            segue = i == 0 or (ant.get(chave) == t and (ant.get("layout") == "dividida") == div)
            e, a = ((0.86, .45), (0.95, .8), (1.03, 1), (1.015, 1))[q] if q < 4 and not segue else (1.0, 1.0)
            saida.append((desenhar_etiqueta(t, y, alt, e), a))
        return saida

    def camadas(self, n: int) -> list[tuple[Camada, float]]:
        leg = self.legenda(n / FPS)
        return [(self.faixa, 1.0)] + self.etiquetas(n) + ([(leg, 1.0)] if leg else [])


# ───────────────────────── mídia ─────────────────────────
class Fonte:
    """Quadros de uma mídia já cortada em w x h (com folga para o zoom). Se a mídia é curta para a cena,
    desacelera até 0,72x; se ainda faltar, faz vai e volta com a virada amaciada."""

    def __init__(self, arq: Path, inicio: float, vel: float, need: int, w: int, h: int,
                 foco=(0.5, 0.5), zoom: float = 1.0, cobre: tuple | None = None):
        self.w, self.h = round(w * FOLGA / 2) * 2, round(h * FOLGA / 2) * 2
        cw, ch = cobre or (w, h)
        cw, ch = round(cw * FOLGA * zoom / 2) * 2, round(ch * FOLGA * zoom / 2) * 2
        iw_, lado = self.w, 0
        if zoom < 1 and cw < self.w and arq.suffix.lower() not in EXT_IMG:      # afasta: laterais viram espelho da própria parede
            _v = cv2.VideoCapture(str(arq))        # vídeo largo (16:9) já cobre as laterais: não precisa de espelho
            _iw, _ih = _v.get(cv2.CAP_PROP_FRAME_WIDTH), _v.get(cv2.CAP_PROP_FRAME_HEIGHT)
            _v.release()
            if not _iw or self.w * min(_iw / cw, _ih / ch) > _iw + 1:
                lado = math.ceil((self.w - cw) / 4) * 2
                iw_ = self.w - 2 * lado
        fx, fy = foco
        self.modo, self.proc, self.buf, self.nota = "direto", None, [], ""
        # corta antes de ampliar: o ffmpeg só processa os pixels que aparecem
        r = f"min(iw/{cw}\\,ih/{ch})"
        corte = (f"crop={iw_}*{r}:{self.h}*{r}:(iw-ow)*{fx:.4f}:(ih-oh)*{fy:.4f},"
                 f"scale={iw_}:{self.h}:flags=lanczos:out_color_matrix=bt709:out_range=tv" + "{m},setsar=1")
        if lado:
            corte += f",format=yuv420p,pad={self.w}:{self.h}:{lado}:0,fillborders=left={lado}:right={lado}:mode=mirror"
        if arq.suffix.lower() in EXT_IMG:
            self.modo = "parada"
            cmd = ["ffmpeg", "-v", "error", "-i", str(arq), "-vf", corte.format(m=""), "-frames:v", "1"]
            self._abrir(cmd)
            self.buf = [self._ler()]
            self.fechar()
            return
        s = sonda(str(arq))
        self.fps = min(s["fps"], 30.0) if s["fps"] > 31 else s["fps"]
        disp = s["dur"] - inicio - 1.5 / self.fps
        usa = need / FPS * vel
        if disp < usa:
            if disp / usa >= 0.72:
                vel *= disp / usa * 0.995
                self.nota = f"desacelerada para {vel:.2f}x"
            else:
                self.modo = "vaivem"
                self.nota = f"vai e volta (há {disp:.1f} s para {usa:.1f} s)"
        self.vel = vel
        cmd = ["ffmpeg", "-v", "fatal", "-threads", "4", "-ss", f"{inicio:.3f}", "-i", str(arq), "-an", "-vf",
               f"fps={self.fps:.5f}," + corte.format(m=f":in_color_matrix={s['matriz']}")]
        if self.modo == "vaivem":
            cmd += ["-t", f"{disp:.3f}"]
        self._abrir(cmd)
        if self.modo == "vaivem":
            while (q := self._ler()) is not None:
                self.buf.append(q)
            self.fechar()
            if len(self.buf) < 6:
                raise SystemExit(f"ERRO: trecho curto demais em {arq.name}")
        else:
            self.pos, self.ant, self.cur = 0, None, self._ler()
            if self.cur is None:
                raise SystemExit(f"ERRO: sem quadros em {arq.name} a partir de {inicio} s")

    def _abrir(self, cmd):
        self.proc = subprocess.Popen(cmd + ["-f", "rawvideo", "-pix_fmt", "nv12", "-"], stdout=subprocess.PIPE, bufsize=0)

    def _ler(self):
        n = self.w * self.h * 3 // 2
        b = bytearray(n)
        v, k = memoryview(b), 0
        while k < n:
            r = self.proc.stdout.readinto(v[k:])
            if not r:
                return None
            k += r
        t = np.frombuffer(b, np.uint8)
        return t[:self.w * self.h].reshape(self.h, self.w), t[self.w * self.h:].reshape(self.h // 2, self.w // 2, 2)

    def fechar(self):
        if self.proc:
            self.proc.stdout.close()
            self.proc.kill()
            self.proc.wait()
            self.proc = None

    @staticmethod
    def _mistura(a, b, f):
        """Nas velocidades normais usa o quadro mais próximo (nítido); só mistura em câmera lenta."""
        return tuple(cv2.addWeighted(x, 1 - f, y, f, 0) for x, y in zip(a, b))

    def quadro(self, n: int) -> tuple:
        if self.modo == "parada":
            return self.buf[0]
        p = n / FPS * self.fps * self.vel
        lenta = self.vel * self.fps < 21
        if self.modo == "vaivem":
            ult = len(self.buf) - 1
            r = min(4.0, ult / 4)                   # virada: arredonda o bico da onda triangular
            u = p % (2 * ult)
            tri = u if u <= ult else 2 * ult - u
            for alvo, s in ((0, 1), (ult, -1)):
                d = abs(tri - alvo)
                if d < r and p > r:
                    tri = alvo + s * (d * d / (2 * r) + r / 2)
            p = min(max(tri, 0), ult)
            i, f = int(p), p - int(p)
            if lenta and 0.12 < f < 0.88 and i < ult:
                return self._mistura(self.buf[i], self.buf[i + 1], f)
            return self.buf[min(ult, int(p + 0.5))]
        alvo = int(p) + 1 if lenta else int(p + 0.5)
        while self.pos < alvo:
            q = self._ler()
            if q is None:
                break
            self.ant, self.cur, self.pos = self.cur, q, self.pos + 1
        if lenta and self.pos == alvo and self.ant is not None:
            f = p - int(p)
            return self.ant if f < 0.12 else self.cur if f > 0.88 else self._mistura(self.ant, self.cur, f)
        return self.cur


@lru_cache(None)
def _mascara_quadro() -> tuple[np.ndarray, np.ndarray]:
    """Alfa (Y e UV) com os cantos arredondados do quadro 1:1 e sombra (reduzida) que ele joga no fundo."""
    m = Image.new("L", (W * S, H * S), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, QUADRO_Y * S, W * S - 1, (QUADRO_Y + QUADRO_LADO) * S - 1], radius=48 * S, fill=255)
    m = m.resize((W, H), Image.LANCZOS)
    s = m.filter(ImageFilter.GaussianBlur(26)).resize((108, 192), Image.BILINEAR)
    a = np.asarray(m, np.float32)[QUADRO_Y:QUADRO_Y + QUADRO_LADO] / 255
    a2 = cv2.resize(a, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
    return a, a2[:, :, None], 1 - 0.45 * np.asarray(s, np.float32) / 255


RAIO = 50


@lru_cache(None)
def _granulado() -> np.ndarray:
    """Ruído mínimo que evita faixas de cor no fundo desfocado."""
    return np.random.default_rng(7).uniform(-0.8, 0.8, (H, W)).astype(np.float32)


def _escuro(y: np.ndarray, uv: np.ndarray, forca: float) -> tuple[np.ndarray, np.ndarray]:
    """Miniatura desfocada, escurecida e com menos cor (float), base dos fundos."""
    y = cv2.GaussianBlur(y.astype(np.float32), (0, 0), 7)
    uv = cv2.GaussianBlur(uv.astype(np.float32), (0, 0), 7)
    return (y - 16) * forca + 21, (uv - 128) * forca * 0.12


def _ampliar(p: np.ndarray, w: int, y0: int, y1: int, k: float) -> np.ndarray:
    """Amplia k vezes só as linhas y0..y1 do resultado."""
    M = np.float32([[k, 0, (k - 1) / 2], [0, k, (k - 1) / 2 - y0]])
    return cv2.warpAffine(p, M, (w, y1 - y0), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


class Cena:
    def __init__(self, i: int, c: dict, dur: int, need: int):
        self.i, self.c, self.dur, self.lay = i, c, dur, c.get("layout", "cheia")
        vel = float(c.get("velocidade") or 1)

        def abre(k, w, h, cobre=None):
            suf = "2" if k == "midia2" else ""
            return Fonte(caminho_midia(c[k]), float(c.get("inicio" + suf) or 0), vel, need, w, h,
                         c.get("foco" + suf) or (0.5, 0.5), float(c.get("zoom" + suf) or 1), cobre)
        if self.lay == "cheia":
            self.f = [abre("midia", W, H)]
        elif self.lay == "quadro":
            self.f = [abre("midia", QUADRO_LADO, QUADRO_LADO)]
        else:                                       # as duas metades na mesma escala, para comparar de verdade
            hb = DIV_BAIXO[1] - DIV_BAIXO[0]
            self.f = [abre("midia", W, DIV_CIMA[1] - DIV_CIMA[0], (W, hb)), abre("midia2", W, hb, (W, hb))]

    def notas(self):
        return [f.nota for f in self.f if f.nota]

    def _zoom(self, img, n, w, h):
        """Aproxima ou afasta ~1% por segundo, com posição fracionária (sem tremido)."""
        curso = min(0.04, 0.011 * self.dur / FPS) if self.f[0].modo != "parada" else 0.042
        p = min(1.0, n / max(1, self.dur))
        z = 1 + curso * (p if self.i % 2 == 0 else 1 - p)
        s = z / FOLGA
        saida = []
        for t, d in zip(img, (1, 2)):               # Y em cúbica; UV já é suave, linear basta
            a, b = w // d, h // d
            M = np.float32([[s, 0, (a - 1) / 2 - s * (t.shape[1] - 1) / 2], [0, s, (b - 1) / 2 - s * (t.shape[0] - 1) / 2]])
            saida.append(cv2.warpAffine(t, M, (a, b), flags=cv2.INTER_CUBIC if d == 1 else cv2.INTER_LINEAR,
                                        borderMode=cv2.BORDER_REFLECT))
        return tuple(saida)

    def quadro(self, n: int) -> tuple:
        if self.lay == "cheia":
            return self._zoom(self.f[0].quadro(n), n, W, H)
        Y, UV = np.empty((H, W), np.uint8), np.empty((H // 2, W // 2, 2), np.uint8)
        if self.lay == "quadro":
            L = QUADRO_LADO
            y, uv = self._zoom(self.f[0].quadro(n), n, L, L)
            x = round(L * (1 - W / H) / 4) * 2
            py, puv = _escuro(cv2.resize(y[:, x:L - x], (108, 192), interpolation=cv2.INTER_AREA),
                              cv2.resize(uv[:, x // 2:(L - x) // 2], (108, 192), interpolation=cv2.INTER_AREA), 0.46)
            m, m2, s = _mascara_quadro()
            py, puv = (py - 16) * s + 16, puv * s[:, :, None] + 128
            # o desfoque só é calculado onde aparece: acima, abaixo e atrás dos cantos
            for a, b in ((0, QUADRO_Y + RAIO), (QUADRO_Y + L - RAIO, H)):
                Y[a:b] = cv2.convertScaleAbs(cv2.add(_ampliar(py, W, a, b, 10), _granulado()[a:b]))
                UV[a // 2:b // 2] = cv2.convertScaleAbs(_ampliar(puv, W // 2, a // 2, b // 2, 5))
            for fundo, q, mm, d in ((Y, y, m, 1), (UV, uv, m2, 2)):
                carta = fundo[QUADRO_Y // d:(QUADRO_Y + L) // d]
                for f in (slice(0, RAIO // d), slice((L - RAIO) // d, L // d)):     # só os cantos precisam de mistura
                    q[f] = (carta[f] * (1 - mm[f]) + q[f] * mm[f] + 0.5).astype(np.uint8)
                carta[:] = q
            return Y, UV
        (a0, a1), (b0, b1) = DIV_CIMA, DIV_BAIXO
        cima = self._zoom(self.f[0].quadro(n), n, W, a1 - a0)
        baixo = self._zoom(self.f[1].quadro(n), n, W, b1 - b0)
        py, puv = _escuro(*(cv2.resize(t, (108, 52), interpolation=cv2.INTER_AREA) for t in cima), 0.42)
        Y[:a0] = cv2.convertScaleAbs(cv2.add(cv2.resize(py, (W, a0)), _granulado()[:a0]))
        UV[:a0 // 2] = cv2.convertScaleAbs(cv2.resize(puv + 128, (W // 2, a0 // 2)))
        Y[a1:b0], UV[a1 // 2:b0 // 2] = 235, 128
        for t, d in ((0, 1), (1, 2)):
            alvo = (Y, UV)[t]
            alvo[a0 // d:a1 // d], alvo[b0 // d:b1 // d] = cima[t], baixo[t]
        return Y, UV

    def fechar(self):
        for f in self.f:
            f.fechar()


def imagens(plano: dict, ini: list[int], quero: set[int] | None = None, aviso=print):
    """Gera (n, imagem) em ordem, sem textos. Com `quero`, só os quadros pedidos."""
    cenas = plano["cenas"]
    desliza = [i > 0 and (c.get("transicao") == "deslize" or (c.get("transicao") is None and c.get("efeito") == "whoosh"))
               for i, c in enumerate(cenas)] + [False]
    ant = None
    for i, c in enumerate(cenas):
        a, b = ini[i], ini[i + 1]
        usa_prox = desliza[i + 1]
        serve = quero is None or any(a <= q < b + (SLIDE if usa_prox else 0) for q in quero)
        cena = Cena(i, c, b - a, b - a + (SLIDE if usa_prox else 0)) if serve else None
        for nota in (cena.notas() if cena else []):
            aviso(f"  cena {i}: {Path(c['midia']).name} {nota}")
        for n in range(a, b):
            if quero is not None and n not in quero:
                continue
            q = cena.quadro(n - a)
            k = n - a
            if desliza[i] and k < SLIDE and ant:
                p = 1 - (1 - (k + 1) / (SLIDE + 1)) ** 3
                x = round(W * p / 2) * 2
                v = int(W * 3 * (1 - (k + 1) / (SLIDE + 1)) ** 2 / (SLIDE + 1) * 0.45) | 1
                junto = [np.concatenate(par, axis=1)[:, x // d:(x + W) // d] for par, d in zip(zip(ant[0].quadro(n - ant[1]), q), (1, 2))]
                q = tuple(cv2.blur(np.ascontiguousarray(t), (max(1, v // d), 1)) for t, d in zip(junto, (1, 2)))
            yield n, q
        if ant:
            ant[0].fechar()
        ant = (cena, a) if cena else None
    if ant:
        ant[0].fechar()


# ───────────────────────── som ─────────────────────────
def som(plano: dict, ident: str, nome: str, narr: Path, ini: list[int], dur: float, tmp: Path) -> tuple[Path, str]:
    eventos = [{"t": round(a / FPS + float(c.get("efeito_em") or 0), 3), "tipo": c["efeito"]} for a, c in zip(ini, plano["cenas"])
               if c.get("efeito") and c["efeito"] != "null"]
    ev, wav = tmp / f"{nome}.eventos.json", tmp / f"{nome}.wav"
    ev.write_text(json.dumps(eventos, ensure_ascii=False, indent=1), encoding="utf-8")
    mix = WORK / "mix.py"
    if mix.is_file():
        r = subprocess.run([sys.executable, str(mix), ident, str(narr), str(ev), f"{dur:.3f}", str(wav)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode == 0 and wav.is_file():
            return wav, "mix.py"
        raise SystemExit(f"ERRO: mix.py falhou\n{r.stdout[-800:]}\n{r.stderr[-1500:]}")
    # sem mix.py: narração pura, no mesmo volume final
    med = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(narr), "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json",
                          "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    j = json.loads(med[med.rindex("{"):med.rindex("}") + 1])
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(narr), "-af",
                    f"volume={-14 - float(j['input_i']):.2f}dB,alimiter=limit=0.84:level=false,aresample=48000,"
                    f"apad,atrim=0:{dur:.3f}", "-ac", "2", str(wav)], check=True)
    return wav, "narração pura (mix.py ainda não existe)"


# ───────────────────────── principal ─────────────────────────
def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("alvo")
    ap.add_argument("--guia", action="store_true")
    ap.add_argument("--quadros", help="tempos em segundos: grava só estes quadros em PNG")
    ap.add_argument("--saida")
    a = ap.parse_args()
    t0 = time.time()
    plano, nome = carregar_plano(a.alvo)
    ident = plano.get("id", nome)
    narr, palavras = narracao(ident, a.guia)
    erros, avisos = validar(plano, palavras)
    for x in avisos:
        print("AVISO:", x)
    if erros:
        raise SystemExit("\n".join("ERRO: " + e for e in erros))
    pasta = Path(a.saida) if a.saida else WORK / "teste"
    pasta.mkdir(parents=True, exist_ok=True)
    tx = Textos(plano, palavras)
    total = tx.ini[-1]

    def pronto(n, q):
        for cam, forca in tx.camadas(n):
            cam.compor(q, forca)
        return q

    if a.quadros:
        quero = {min(total - 1, max(0, round(float(x.replace(",", ".")) * FPS))) for x in a.quadros.split(",")}
        for n, q in imagens(plano, tx.ini, quero):
            arq = pasta / f"{nome}_{n / FPS:06.2f}.png"
            ok, b = cv2.imencode(".png", para_bgr(pronto(n, q)))
            arq.write_bytes(b.tobytes())
            print(arq)
        return

    tmp = WORK / "teste" / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    dur = total / FPS
    wav, origem = som(plano, ident, nome, narr, tx.ini, dur, tmp)
    saida, parcial = pasta / f"{nome}.mp4", tmp / f"{nome}.parcial.mp4"
    enc = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "nv12", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
         "-i", str(wav), "-map", "0:v", "-map", "1:a", "-vf",
         # sem isto o ffmpeg supõe BT.601 na entrada e escurece o laranja
         "setparams=colorspace=bt709:color_primaries=bt709:color_trc=bt709:range=tv,format=yuv420p",
         "-c:v", "libx264", "-preset", "faster", "-crf", "17", "-profile:v", "high", "-g", "60",
         "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
         "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-t", f"{dur:.4f}",
         "-metadata", f"comment=id={ident};voz={'guia' if a.guia else 'final'}", "-movflags", "+faststart", str(parcial)],
        stdin=subprocess.PIPE)
    fila: queue.Queue = queue.Queue(maxsize=12)
    feitos, falha = 0, []

    def escreve():
        nonlocal feitos
        while (par := fila.get()) is not None:
            try:
                for plano_cor in pronto(*par):
                    enc.stdin.write(plano_cor.data)
                feitos += 1
            except OSError:
                pass                                # o código de saída do ffmpeg conta o erro
            except Exception as e:                  # esvazia a fila para não travar quem produz
                falha.append(e)
    esc = threading.Thread(target=escreve)
    esc.start()
    try:
        for n, q in imagens(plano, tx.ini):
            fila.put((n, q))
    finally:
        fila.put(None)
        esc.join()
        enc.stdin.close()
        cod = enc.wait()
    if falha:
        raise falha[0]
    if cod or feitos != total:
        raise SystemExit(f"ERRO: codificação falhou (código {cod}, {feitos}/{total} quadros)")
    parcial.replace(saida)
    print(f"OK {saida}  {dur:.2f} s, {len(plano['cenas'])} cenas, som: {origem}, feito em {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
