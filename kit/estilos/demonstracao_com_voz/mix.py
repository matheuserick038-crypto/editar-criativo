#!/usr/bin/env python3
"""Mixagem: narração + trilha com ducking + efeitos.

Uso: python _work/mix.py <id> <narracao.mp3> <eventos.json> <duracao> <saida.wav>
eventos.json: [{"t": 3.2, "tipo": "whoosh"}]  (tipos: whoosh, pop, toque). O PICO do efeito cai em t.
Saída: WAV 48 kHz estéreo 24 bits, -14 LUFS por ganho fixo. A voz não recebe compressor. Se o ganho fixo
levar o pico real acima de -1 dBTP, um limitador segura só esses instantes, e o relatório diz quanto.
"""
import json, re, subprocess, sys
from pathlib import Path
import numpy as np
from scipy.ndimage import minimum_filter1d, uniform_filter1d
from scipy.signal import resample_poly

O = Path(__file__).resolve().parent.parent
SR = 48000
TRILHA = {"r1": "a", "r3": "a", "r5": "a", "r2": "b", "r4": "b", "r6": "b"}   # troque aqui a trilha de cada id
EFEITOS = {"whoosh": -8.0, "pop": -9.0, "toque": -9.0}   # dB em relação à voz; o teto é -6
SOB_VOZ = -22.0      # trilha sob a voz (LUFS da trilha menos LUFS da voz)
NA_PAUSA = 3.0       # quanto a trilha sobe quando a voz para
NO_FIM = 1.0         # quanto sobe no trecho final
TETO_TRILHA = -16.5  # nem na cauda sem voz a trilha chega mais perto da voz que isto
# EQ só da trilha: tira subgrave, embolo (300 Hz) e a faixa de clareza da fala (1 a 4 kHz)
EQ_TRILHA = "highpass=f=80,equalizer=f=300:t=o:w=1.5:g=-5,equalizer=f=2200:t=o:w=2:g=-7"
FIM_S = 4.0          # duração do trecho final
ATAQUE, SOLTA = 0.04, 0.45
ALVO, TETO = -14.0, -1.0


def ler(arq, af="anull"):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(arq), "-af", af, "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"],
                       capture_output=True, check=True).stdout
    return np.frombuffer(r, np.float32).reshape(-1, 2).astype(np.float64)


def medir(x):
    """(LUFS integrado, pico real dBTP) pelo ebur128 do ffmpeg."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-f", "f64le", "-ar", str(SR), "-ac", "2", "-i", "-",
                        "-af", "ebur128=peak=true", "-f", "null", "-"], input=x.tobytes(), capture_output=True).stderr.decode()
    r = r[r.rfind("Summary"):]
    return float(re.search(r"I:\s+(\S+) LUFS", r)[1]), float(re.search(r"Peak:\s+(\S+) dBFS", r)[1])


def lin(d):
    return 10 ** (np.asarray(d) / 20)


def db(x):
    return 20 * np.log10(np.maximum(x, 1e-9))


def rms(x, seg):
    return np.sqrt(np.maximum(uniform_filter1d(np.mean(x ** 2, axis=1), int(seg * SR), mode="constant"), 0))


def caber(x, n):
    x = x[:n]
    return np.vstack((x, np.zeros((n - len(x), 2))))


def ducking(voz):
    """Sidechain: 1 = voz presente, 0 = pausa; ataque rápido, volta lenta (calculado a cada 5 ms)."""
    p = SR // 200
    e = db(rms(voz, 0.03)[::p])
    alvo = np.clip((e - (np.percentile(e, 90) - 34)) / 10, 0, 1)
    ka, ks = 1 - np.exp(-0.005 / ATAQUE), 1 - np.exp(-0.005 / SOLTA)
    r, s = np.empty_like(alvo), 1.0
    for i, a in enumerate(alvo):
        s += (a - s) * (ka if a > s else ks)
        r[i] = s
    return np.interp(np.arange(len(voz)), np.arange(len(r)) * p, r)


def limitar(x):
    """Segura só o que passa do teto (pico real, 4x), com olhada à frente de 3 ms."""
    pico = np.abs(resample_poly(x, 4, 1, axis=0)).max(1)[:4 * len(x)].reshape(-1, 4).max(1)
    g = np.minimum(1, lin(TETO - 0.15) / np.maximum(pico, 1e-9))
    j = int(0.006 * SR) | 1
    g = uniform_filter1d(minimum_filter1d(g, 2 * j + 1), j)
    return x * g[:, None], -float(db(g.min())), float(np.mean(g < 0.9999)) * 100


def misturar(id_, narracao, eventos, dur):
    n = round(dur * SR)
    bruta = ler(narracao)
    if len(bruta) > n + 0.05 * SR and np.abs(bruta[n:]).max() > 0.01:
        raise SystemExit(f"a narração ({len(bruta)/SR:.2f} s) não cabe em {dur} s: a fala seria cortada")
    voz = caber(bruta, n)
    lv, _ = medir(voz)
    voz *= lin(-16 - lv)                                     # nível de trabalho; o ganho final é fixo no fim
    lv = -16.0

    tr = ler(O / "06_efeitos" / f"trilha_{TRILHA[id_]}.mp3", EQ_TRILHA)
    x = SR // 2
    while len(tr) < n:                                       # vídeo maior que a trilha: repete com emenda de 0,5 s
        r = np.linspace(0, 1, x)[:, None]
        tr = np.vstack((tr[:-SR - x], tr[-SR - x:-SR] * (1 - r) + tr[:x] * r, tr[x:]))
    tr = tr[:n]
    t = np.arange(n) / SR
    curva = NA_PAUSA * (1 - ducking(voz)) + NO_FIM * np.clip((t - (dur - FIM_S)) / 1.0, 0, 1)
    tr = tr * lin(curva)[:, None]
    dentro = rms(voz, 0.4) > lin(-16 - 20)
    ref = medir(tr[dentro])[0]                               # nível da trilha só onde há voz
    tr *= lin(lv + SOB_VOZ - ref)
    k = int(np.nonzero(np.abs(voz).max(1) > lin(-45))[0][-1]) + SR // 20      # fim da última palavra
    cauda = n - k
    if cauda > 0.5 * SR:
        sobra = medir(tr[k:])[0] - (lv + TETO_TRILHA)
        if sobra > 0:
            tr[k:] *= lin(-sobra * np.clip(np.arange(cauda) / (0.1 * SR), 0, 1))[:, None]
    tr *= np.clip((dur - t) / 0.35, 0, 1)[:, None]           # sai em 0,35 s

    fx = np.zeros((n, 2))
    pv, rv = np.abs(voz).max(), np.percentile(rms(voz, 0.05)[dentro], 90)
    for ev in eventos:
        if not ev.get("tipo"):
            continue
        s = ler(O / "06_efeitos" / f"{ev['tipo']}.mp3")
        k = int(np.abs(s).max(1).argmax())
        g = min(pv / np.abs(s).max(), rv / rms(s, 0.05).max()) * lin(EFEITOS[ev["tipo"]])
        i = round(ev["t"] * SR) - k
        a, b = max(0, i), min(n, i + len(s))
        if b > a:
            fx[a:b] += s[a - i:b - i] * g
    if np.abs(fx).max() > pv * lin(-6):                      # efeitos sobrepostos também respeitam -6 dB
        fx *= pv * lin(-6) / np.abs(fx).max()

    soma = voz + tr + fx
    g = lin(ALVO - medir(soma)[0])
    final, segurou, parte = soma * g, 0.0, 0.0
    if medir(final)[1] > TETO:
        final, segurou, parte = limitar(final)
    return final, dict(voz=voz * g, trilha=tr * g, fx=fx * g, dentro=dentro, segurou=segurou, parte=parte, k=k)


def relatorio(final, p):
    l, tp = medir(final)
    d = p["dentro"]
    lv, lt = medir(p["voz"][d])[0], medir(p["trilha"][d])[0]
    v, m = db(rms(p["voz"], 2.0)), db(rms(p["trilha"], 2.0))
    dif = (v - m)[SR:-SR:SR // 2][d[SR:-SR:SR // 2]]
    r = {"lufs": l, "pico_dbtp": tp, "trilha_abaixo_da_voz_lu": round(lv - lt, 1),
         "janelas_2s_db": [round(float(dif.min()), 1), round(float(dif.max()), 1)],
         "limitador_db": round(p["segurou"], 1), "limitador_%tempo": round(p["parte"], 2)}
    if len(final) - p["k"] > 0.5 * SR:
        r["cauda_trilha_abaixo_da_voz_lu"] = round(lv - medir(p["trilha"][p["k"]:])[0], 1)
    if np.abs(p["fx"]).max() > 0:
        r["efeito_abaixo_da_voz_db_pico"] = round(float(db(np.abs(p["voz"]).max()) - db(np.abs(p["fx"]).max())), 1)
    return r


if __name__ == "__main__":
    if len(sys.argv) != 6:
        raise SystemExit(__doc__)
    sys.stdout.reconfigure(encoding="utf-8")
    id_, nar, evs, dur, saida = sys.argv[1:]
    final, partes = misturar(id_, nar, json.loads(Path(evs).read_text(encoding="utf-8")), float(dur))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f64le", "-ar", str(SR), "-ac", "2", "-i", "-",
                    "-c:a", "pcm_s24le", saida], input=final.tobytes(), check=True)
    print(id_, "trilha", TRILHA[id_], json.dumps(relatorio(final, partes), ensure_ascii=False))
