"""Renderiza legendas palavra-a-palavra e a faixa de gancho como PNG transparentes (Pillow).

Estilos de legenda:
  caixa_roxa       palavra falada dentro de uma caixa roxa, demais em branco com contorno
  palavra_amarela  palavra falada em amarelo, sem fundo
"""
from __future__ import annotations

import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from comum import LARGURA, fonte

ROXO = (124, 58, 237, 255)
AMARELO = (255, 214, 10, 255)
BRANCO = (255, 255, 255, 255)
PRETO = (0, 0, 0, 255)
TINTA = (14, 14, 18, 255)        # contorno quase preto (preto puro fica "chapado")
VERMELHO = (225, 29, 42, 255)

ALTURA_CANVAS_LEGENDA = 360
TAM_LEGENDA = 78
TAM_GANCHO = 60
LARGURA_UTIL = 940
CONTORNO = 6                     # contorno médio + sombra suave: legível em fundo branco sem ficar "chapado"
POP = (0.82, 0.94, 1.04)         # escala dos 3 primeiros quadros de cada grupo de legenda (efeito "pop")


def _fonte(tipo: str, tamanho: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(fonte(tipo), tamanho)


def _sombra(camada: Image.Image, deslocamento: int = 6, raio: int = 7, opacidade: int = 150) -> Image.Image:
    """Sombra projetada suave a partir do canal alfa da camada."""
    alfa = camada.getchannel("A").point(lambda v: v * opacidade // 255)
    sombra = Image.new("RGBA", camada.size, (0, 0, 0, 0))
    sombra.putalpha(alfa)
    sombra = sombra.filter(ImageFilter.GaussianBlur(raio))
    fundo = Image.new("RGBA", camada.size, (0, 0, 0, 0))
    fundo.alpha_composite(sombra, (0, deslocamento))
    fundo.alpha_composite(camada)
    return fundo


def _escalar(img: Image.Image, escala: float) -> Image.Image:
    """Redimensiona o conteúdo em torno do centro, mantendo o tamanho do canvas."""
    if abs(escala - 1.0) < 1e-3:
        return img
    w, h = img.size
    nw, nh = max(int(w * escala), 1), max(int(h * escala), 1)
    menor = img.resize((nw, nh), Image.LANCZOS)
    saida = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    saida.alpha_composite(menor.crop((max((nw - w) // 2, 0), max((nh - h) // 2, 0),
                                      max((nw - w) // 2, 0) + min(w, nw), max((nh - h) // 2, 0) + min(h, nh))),
                          (max((w - nw) // 2, 0), max((h - nh) // 2, 0)))
    return saida


def agrupar(palavras: list[dict], max_palavras: int = 3, max_chars: int = 18) -> list[list[dict]]:
    grupos, atual = [], []
    for p in palavras:
        texto = p["t"]
        tamanho = sum(len(x["t"]) + 1 for x in atual) + len(texto)
        if atual and (len(atual) >= max_palavras or tamanho > max_chars):
            grupos.append(atual)
            atual = []
        atual.append(p)
        if re.search(r"[.!?;:]$", texto):
            grupos.append(atual)
            atual = []
    if atual:
        grupos.append(atual)
    return grupos


def _quebrar_linhas(textos: list[str], f: ImageFont.FreeTypeFont, espaco: int, largura: int) -> list[list[int]]:
    linhas, atual, w = [], [], 0
    for i, t in enumerate(textos):
        lw = f.getlength(t)
        if atual and w + espaco + lw > largura:
            linhas.append(atual)
            atual, w = [], 0
        w += (espaco if atual else 0) + lw
        atual.append(i)
    if atual:
        linhas.append(atual)
    return linhas


def render_legenda(textos: list[str], ativo: int, estilo: str, destino: Path, escala: float = 1.0) -> None:
    textos = [re.sub(r"(?<!\.)[,;:.]$", "", t).upper() for t in textos]  # mantém ? ! e reticências
    f = _fonte("legenda", TAM_LEGENDA)
    espaco = int(TAM_LEGENDA * 0.30)
    img = Image.new("RGBA", (LARGURA, ALTURA_CANVAS_LEGENDA), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    linhas = _quebrar_linhas(textos, f, espaco + 8, LARGURA_UTIL)
    asc, desc = f.getmetrics()
    altura_linha = asc + desc + 6
    y = (ALTURA_CANVAS_LEGENDA - altura_linha * len(linhas)) // 2
    for linha in linhas:
        # espaço igual para todas as palavras (a linha não "pula" quando a caixa muda de palavra); um pouco
        # maior na caixa roxa para a caixa não encostar na vizinha
        esp = espaco + (8 if estilo == "caixa_roxa" else 0)
        larguras = [f.getlength(textos[i]) for i in linha]
        total = sum(larguras) + esp * (len(linha) - 1)
        x = (LARGURA - total) / 2
        for i, lw in zip(linha, larguras):
            if i == ativo and estilo == "caixa_roxa":
                topo, base = y + desc * 0.55, y + asc + desc * 0.35
                d.rounded_rectangle([x - 15, topo - 6, x + lw + 15, base + 4], radius=16, fill=ROXO)
                d.text((x, y), textos[i], font=f, fill=BRANCO)
            else:
                cor = AMARELO if (i == ativo and estilo == "palavra_amarela") else BRANCO
                d.text((x, y), textos[i], font=f, fill=cor, stroke_width=CONTORNO, stroke_fill=TINTA)
            x += lw + esp
        y += altura_linha
    _escalar(_sombra(img), escala).save(destino)


def cor_rgba(valor, padrao=BRANCO) -> tuple[int, int, int, int]:
    """Aceita '#RRGGBB' ou [r, g, b] (do JSON do lote)."""
    if not valor:
        return padrao
    if isinstance(valor, str):
        v = valor.lstrip("#")
        return int(v[0:2], 16), int(v[2:4], 16), int(v[4:6], 16), 255
    return tuple(valor[:3]) + (255,)


def _quebrar_equilibrado(pals: list[str], f: ImageFont.FreeTypeFont, espaco: int, largura: int) -> list[list[int]]:
    """Mesma quantidade de linhas da quebra comum, mas com linhas de tamanho parecido
    (evita palavra sozinha na última linha: 'ANÚNCIO PRONTO EM 1 / MINUTO' → 'ANÚNCIO PRONTO / EM 1 MINUTO')."""
    linhas = _quebrar_linhas(pals, f, espaco, largura)
    if len(linhas) < 2:
        return linhas
    limite = largura
    while limite > 200:
        tentativa = _quebrar_linhas(pals, f, espaco, limite - 10)
        if len(tentativa) != len(linhas):
            break
        linhas, limite = tentativa, limite - 10
    return linhas


def render_faixa(texto: str, destino: Path, cor=VERMELHO, cor_texto=BRANCO, caixa_alta: bool = True,
                 tamanho: int = TAM_GANCHO) -> tuple[int, int]:
    """Faixa (gancho, CTA ou faixa fixa): caixa colorida com texto centralizado. '\\n' força quebra de linha.
    Devolve (largura, altura)."""
    f = _fonte("gancho", tamanho)
    texto = texto.upper() if caixa_alta else texto
    espaco = int(tamanho * 0.3)
    palavras, linhas = [], []
    for trecho in texto.split("\n"):
        base = len(palavras)
        pals = trecho.split()
        palavras += pals
        linhas += [[base + i for i in ln] for ln in _quebrar_equilibrado(pals, f, espaco, 880)]
    asc, desc = f.getmetrics()
    altura_linha = asc + desc + 4
    larg_linhas = [f.getlength(" ".join(palavras[i] for i in ln)) for ln in linhas]
    pad_x, pad_y = 34, 18
    m = 16                                  # margem transparente para a sombra
    w = int(max(larg_linhas) + 2 * pad_x)
    h = int(altura_linha * len(linhas) + 2 * pad_y)
    img = Image.new("RGBA", (w + 2 * m, h + 2 * m), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([m, m, m + w - 1, m + h - 1], radius=min(22, h // 2), fill=cor)
    y = m + pad_y - int(desc * 0.25)        # Poppins tem descendente alto: compensa para centralizar
    for ln, lw in zip(linhas, larg_linhas):
        d.text((m + (w - lw) / 2, y), " ".join(palavras[i] for i in ln), font=f, fill=cor_texto)
        y += altura_linha
    img = _sombra(img, deslocamento=5, raio=8, opacidade=120)
    img.save(destino)
    return img.size


def render_cartao(texto: str, destino: Path, titulo: str = "PERGUNTA FREQUENTE") -> tuple[int, int]:
    """Cartão branco de pergunta (formato FAQ): título pequeno cinza + pergunta em preto."""
    f = _fonte("gancho", 60)
    ft = _fonte("gancho", 32)
    pals = texto.split()
    espaco = int(60 * 0.28)
    linhas = _quebrar_linhas(pals, f, espaco, 820)
    asc, desc = f.getmetrics()
    alt_l = asc + desc + 6
    at, dt = ft.getmetrics()
    pad = 44
    larg = [f.getlength(" ".join(pals[i] for i in ln)) for ln in linhas]
    w = int(max(max(larg), ft.getlength(titulo)) + 2 * pad)
    w = max(w, 640)
    h = int(pad + at + dt + 18 + alt_l * len(linhas) + pad)
    img = Image.new("RGBA", (w + 16, h + 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([10, 12, w + 10, h + 12], radius=34, fill=(0, 0, 0, 90))  # sombra
    d.rounded_rectangle([0, 0, w, h], radius=34, fill=BRANCO)
    d.ellipse([pad, pad + 2, pad + at - 4, pad + at - 2], fill=ROXO)
    d.text((pad + at + 8, pad), titulo, font=ft, fill=(110, 110, 120, 255))
    y = pad + at + dt + 18
    for ln in linhas:
        d.text((pad, y), " ".join(pals[i] for i in ln), font=f, fill=(17, 17, 17, 255))
        y += alt_l
    img.save(destino)
    return img.size


def render_rotulo(texto: str, destino: Path, tamanho: int = 60) -> tuple[int, int]:
    """Rótulo pequeno sobre o exercício (ex.: '12 reps', '8 x lado'): branco com contorno, sem caixa."""
    f = _fonte("legenda", tamanho)
    contorno = CONTORNO
    m = 14
    w = int(f.getlength(texto)) + 2 * contorno + 8 + 2 * m
    asc, desc = f.getmetrics()
    h = asc + desc + 2 * contorno + 2 * m
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(img).text((m + contorno + 4, m + contorno), texto, font=f, fill=BRANCO,
                             stroke_width=contorno, stroke_fill=TINTA)
    _sombra(img).save(destino)
    return w, h


def trilha_legendas(palavras: list[dict], estilo: str, duracao_total: float, pasta: Path) -> Path:
    """Gera PNGs + roteiro ffconcat (imagem e duração). Devolve o caminho do .txt."""
    pasta.mkdir(parents=True, exist_ok=True)
    vazio = pasta / "vazio.png"
    Image.new("RGBA", (LARGURA, ALTURA_CANVAS_LEGENDA), (0, 0, 0, 0)).save(vazio)
    eventos: list[tuple[Path, float]] = []  # (imagem, instante de início)
    grupos = agrupar(palavras)
    n = 0
    for gi, grupo in enumerate(grupos):
        fim_grupo = grupos[gi + 1][0]["ini"] if gi + 1 < len(grupos) else grupo[-1]["fim"] + 0.35
        textos = [p["t"] for p in grupo]
        for wi, p in enumerate(grupo):
            if wi == 0:
                # entrada do grupo com "pop" (3 quadros crescendo), se couber antes da próxima palavra
                prox = grupo[1]["ini"] if len(grupo) > 1 else fim_grupo
                if prox - p["ini"] > (len(POP) + 2) / 30:
                    for k, esc in enumerate(POP):
                        arq = pasta / f"leg_{n:04d}_pop{k}.png"
                        render_legenda(textos, wi, estilo, arq, escala=esc)
                        eventos.append((arq, p["ini"] + k / 30))
                    arq = pasta / f"leg_{n:04d}.png"
                    render_legenda(textos, wi, estilo, arq)
                    eventos.append((arq, p["ini"] + len(POP) / 30))
                    n += 1
                    continue
            arq = pasta / f"leg_{n:04d}.png"
            render_legenda(textos, wi, estilo, arq)
            eventos.append((arq, p["ini"]))
            n += 1
        # se houver silêncio longo até o próximo grupo, esconde a legenda
        if gi + 1 < len(grupos) and fim_grupo - grupo[-1]["fim"] > 0.7:
            eventos.append((vazio, grupo[-1]["fim"] + 0.35))
    if not eventos or eventos[0][1] > 0:
        eventos.insert(0, (vazio, 0.0))
    eventos.append((vazio, min(duracao_total, max(e[1] for e in eventos) + 0.01)))
    linhas = ["ffconcat version 1.0"]
    for (img, ini), (_prox, prox_ini) in zip(eventos, eventos[1:] + [(vazio, duracao_total)]):
        dur = max(prox_ini - ini, 1 / 30)
        linhas.append(f"file '{img.as_posix()}'")
        linhas.append(f"duration {dur:.3f}")
    linhas.append(f"file '{vazio.as_posix()}'")
    roteiro = pasta / "legendas.ffconcat"
    roteiro.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    return roteiro
