"""Legenda que acende antes da voz depois de uma pausa: põe o início de cada palavra no fim real do silêncio.

    python ajustar_pausas.py <pasta 05_audios> r1 r2 ... [--so-ver] [--forcar]

Os alinhadores esticam a palavra para dentro da pausa anterior. Lê <id>.mp3 e <id>.palavras.json
([{"palavra","inicio","fim"}]), guarda o original em antes_ajuste/ e grava o corrigido. Os casos ambíguos saem como CONFERIR: transcreva o trecho
depois do silêncio; se a palavra inteira estiver lá, rode com --forcar (vale para todos os listados daquele id).
"""
import json, shutil, subprocess, sys
from pathlib import Path
import numpy as np

sys.stdout.reconfigure(encoding="utf-8")
SR, HOP = 16000, 80            # janelas de 5 ms
MIN_SIL, MIN_ADIANTO, MIN_PALAVRA = .10, .12, .05


def silencios(audio):
    a = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", str(audio), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                                     capture_output=True, check=True).stdout, np.float32)
    n = len(a) // HOP
    db = 20 * np.log10(np.sqrt((a[:n * HOP].reshape(n, HOP) ** 2).mean(1)) + 1e-7)
    d = np.diff(np.r_[0, (db < np.percentile(db, 90) - 30).astype(int), 0])
    pares = [(i * HOP / SR, f * HOP / SR) for i, f in zip(np.where(d == 1)[0], np.where(d == -1)[0])]
    return [(i, f) for i, f in pares if f - i >= MIN_SIL]


def ajustar(palavras, sil, forcar=False):
    """Corrige o que é claro; com forcar, também os casos em dúvida (veja duvidas)."""
    mudou, limite = [], .27 if forcar else .15
    for k, w in enumerate(palavras):
        for s, f in sil:
            novo = round(f - .015, 3)
            # o silêncio acaba dentro da palavra, e o que vem antes dele nela é pouco (resto da palavra anterior)
            if w["inicio"] + MIN_ADIANTO <= novo <= w["fim"] - MIN_PALAVRA and s - w["inicio"] < limite:
                mudou.append((w["palavra"], w["inicio"], novo))
                w["inicio"] = novo
                if k:
                    palavras[k - 1]["fim"] = novo
    return mudou


def duvidas(palavras, sil):
    """Silêncio que começa 0,15 a 0,27 s depois do início: pode ser a pausa ou só um T/P/C no meio da palavra."""
    return [(w["palavra"], w["inicio"], round(f - .015, 3)) for w in palavras for s, f in sil
            if .15 <= s - w["inicio"] < .27 and f - .015 <= w["fim"] - MIN_PALAVRA]


if __name__ == "__main__":
    args = [x for x in sys.argv[1:] if not x.startswith("--")]
    pasta = Path(args[0])
    for id_ in args[1:]:
        js = pasta / f"{id_}.palavras.json"
        P = json.loads(js.read_text(encoding="utf-8"))
        sil = silencios(pasta / f"{id_}.mp3")
        for p, a, b in ajustar(P, sil, "--forcar" in sys.argv):
            print(f"{id_}  {p:<16} {a:6.2f} -> {b:6.2f}  (+{b - a:.2f} s)")
        for p, a, b in duvidas(P, sil):
            print(f"{id_}  CONFERIR {p:<12} {a:6.2f} ou {b:6.2f}")
        if "--so-ver" not in sys.argv:
            g = pasta / "antes_ajuste"; g.mkdir(exist_ok=True)
            if not (g / js.name).exists():
                shutil.copy2(js, g / js.name)
            js.write_text(json.dumps(P, ensure_ascii=False, indent=1), encoding="utf-8")
