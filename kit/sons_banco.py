#!/usr/bin/env python3
"""Efeitos sonoros e trilha SÓ de banco (Pixabay, licença de uso comercial sem atribuição obrigatória).

Regra do usuário (dez/2026): nunca usar efeito sonoro gerado por nós — soa artificial. Este script baixa os
efeitos e uma trilha emocional padrão para a biblioteca local e deixa versões já cortadas no pico em kit/sfx
(o montar.py usa whoosh.mp3 e pop.mp3; o estilo 3D explainer usa a biblioteca direto).

Os mp3 do Pixabay NÃO vão para o GitHub (a licença proíbe redistribuir o arquivo sozinho): ficam só na máquina.

Uso:
  python sons_banco.py                    # baixa o que faltar e prepara kit/sfx
  python sons_banco.py --atualizar-ofertas  # troca, nas ofertas, os efeitos gerados antigos pelos de banco
"""
from __future__ import annotations

import argparse
import hashlib
import shutil
import subprocess
from pathlib import Path

from comum import RAIZ_PADRAO, SFX_DIR, binario, configurar_saida, log

BANCO = RAIZ_PADRAO / "_biblioteca" / "audio_bancos"

# nome -> (url do mp3 no CDN do Pixabay, título no Pixabay)
EFEITOS = {
    "whoosh_motion": ("https://cdn.pixabay.com/audio/2025/09/16/audio_0213a49db7.mp3", "Whoosh Motion"),
    "whoosh_effect_1s": ("https://cdn.pixabay.com/audio/2025/09/16/audio_f5d5f66e48.mp3", "Whoosh Effect"),
    "pop_bubble_06": ("https://cdn.pixabay.com/audio/2025/05/29/audio_145c0e7b22.mp3", "Bubble Pop 06"),
    "tecla_curta": ("https://cdn.pixabay.com/audio/2025/01/25/audio_33947eea08.mp3", "keyboard typing one short 1"),
    "chime_festivo": ("https://cdn.pixabay.com/audio/2025/11/19/audio_653dfff9ab.mp3", "Festive Chime"),
    "twinkle_magico": ("https://cdn.pixabay.com/audio/2024/09/27/audio_13e824e22a.mp3", "Magic Twinkle"),
    "impacto_piano": ("https://cdn.pixabay.com/audio/2026/07/14/audio_8f98537420.mp3", "Cinematic Piano Hit"),
    "impacto_boom_05": ("https://cdn.pixabay.com/audio/2025/05/31/audio_be1e4daf3e.mp3", "Cinematic Impact Boom 05"),
}
# trilhas sem "Content ID Registered" (com Content ID o anúncio leva reivindicação)
MUSICAS = {
    "heavenly_grace": ("https://cdn.pixabay.com/download/audio/2026/04/10/audio_05f7716355.mp3",
                       "Heavenly Grace - JamesFrancoJr (emocional, esperançosa, cresce aos ~52 s)"),
    "christmas_eve_penguin": ("https://cdn.pixabay.com/download/audio/2023/12/21/audio_4f7a250a76.mp3",
                              "Christmas Eve - penguinmusic (Natal; intro calma, batida forte aos 15 s)"),
}
MUSICA_PADRAO = "heavenly_grace"

# arquivo do kit -> (efeito de banco, corte do início em s, ganho dB). O montar.py põe o whoosh 0,22 s antes do
# corte, então o corte deixa o pico do whoosh em ~0,22 s; os outros ficam com o pico logo no começo.
KIT = {
    "whoosh.mp3": ("whoosh_motion", 0.12, 0),
    "pop.mp3": ("pop_bubble_06", 0.10, -3),
    "click.mp3": ("tecla_curta", 0.06, -8),
    "ding.mp3": ("chime_festivo", 0.30, -6),
    "impacto.mp3": ("impacto_piano", 0.45, -6),
}
# MD5 dos efeitos antigos gerados por síntese (gerar_sfx.py) — só esses são trocados nas ofertas
GERADOS = {
    "click.mp3": "c587eb0892378265d36de47015b2bf2b", "ding.mp3": "3368cc68fc7cddc70c36d7a7ef9938c9",
    "glitch.mp3": "80de0045111911194fdbf0dfd2fa8412", "impacto.mp3": "5d9fd5ce5ad34e524f8211d3dca788d1",
    "notificacao.mp3": "ff31392fabac05c22dc06b18953c7427", "pop.mp3": "2c97abe0358c1834009f2828440f229a",
    "riser.mp3": "2e21d3dcef4bc5dc1f2c8174406d64bf", "swoosh.mp3": "4b3a54bc4adfb70ef43e07957d444344",
    "whoosh.mp3": "0a02014677ca85901f1dcf6f2f2d70e1",
}


def baixar(pasta: str, nome: str, url: str, titulo: str) -> Path:
    destino = BANCO / pasta / f"{nome}.mp3"
    if destino.exists():
        return destino
    destino.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([binario("curl"), "-L", "--fail", "-s", "-S", "-A", "Mozilla/5.0", "-o", str(destino), url],
                   check=True)
    cred = BANCO / "creditos.csv"
    if not cred.exists():
        cred.write_text("pasta,arquivo,titulo,origem,url_audio,content_id\n", encoding="utf-8")
    with cred.open("a", encoding="utf-8") as f:
        f.write(f'{pasta},{nome}.mp3,"{titulo}",pixabay,{url},nao\n')
    log(f"baixado {pasta}/{nome}.mp3")
    return destino


def garantir() -> None:
    for nome, (url, titulo) in EFEITOS.items():
        baixar("sfx", nome, url, titulo)
    for nome, (url, titulo) in MUSICAS.items():
        baixar("musica", nome, url, titulo)
    SFX_DIR.mkdir(exist_ok=True)
    for arq, (fonte, corte, ganho) in KIT.items():
        destino = SFX_DIR / arq
        if destino.exists() and md5(destino) not in GERADOS.values():
            continue
        subprocess.run([binario("ffmpeg"), "-v", "error", "-y", "-ss", f"{corte}", "-i",
                        str(BANCO / "sfx" / f"{fonte}.mp3"), "-af", f"volume={ganho}dB,afade=t=in:d=0.005",
                        "-ar", "44100", "-b:a", "192k", str(destino)], check=True)
    for arq, h in GERADOS.items():   # efeito sintético que não tem substituto de banco: sai do kit
        p = SFX_DIR / arq
        if arq not in KIT and p.exists() and md5(p) == h:
            p.unlink()


def md5(p: Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def atualizar_ofertas() -> None:
    for efeitos in RAIZ_PADRAO.glob("*/06_efeitos"):
        trocados = 0
        for p in efeitos.glob("*.mp3"):
            if GERADOS.get(p.name) == md5(p):
                if p.name in KIT:
                    shutil.copy2(SFX_DIR / p.name, p)
                else:
                    p.unlink()
                trocados += 1
        if not list(efeitos.glob("musica*.mp3")):
            shutil.copy2(BANCO / "musica" / f"{MUSICA_PADRAO}.mp3", efeitos / "musica_emocional.mp3")
            trocados += 1
        if trocados:
            log(f"{efeitos.parent.name}: {trocados} arquivo(s) trocados por som de banco")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--atualizar-ofertas", action="store_true")
    a = ap.parse_args()
    garantir()
    if a.atualizar_ofertas:
        atualizar_ofertas()
    log("sons de banco prontos")


if __name__ == "__main__":
    configurar_saida()
    main()
