"""Verificador do vídeo pronto. Sai com código 1 se algo reprovar.
    python _work/checar.py <video> <id ou plano.json> [--guia]
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

import montar_mx as m

sys.stdout.reconfigure(encoding="utf-8")
ap = argparse.ArgumentParser()
ap.add_argument("video")
ap.add_argument("id")
ap.add_argument("--guia", action="store_true", help="confere contra a voz-guia (detectado sozinho nos vídeos do montar_mx)")
a = ap.parse_args()
falhas, avisos, bons = [], [], []


def item(ok, texto):
    (bons if ok else falhas).append(texto)


v = Path(a.video)
if not v.is_file():
    raise SystemExit(f"REPROVADO: vídeo não encontrado: {v}")
info = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(v)],
                                 capture_output=True, text=True, encoding="utf-8").stdout or "{}")
vid = next((s for s in info.get("streams", []) if s["codec_type"] == "video"), None)
aud = next((s for s in info.get("streams", []) if s["codec_type"] == "audio"), None)
if not vid or not aud:
    raise SystemExit("REPROVADO: falta a trilha de " + ("vídeo" if not vid else "áudio"))

plano, _ = m.carregar_plano(a.id)
marca = info["format"].get("tags", {}).get("comment", "")
guia = a.guia or "voz=guia" in marca
if guia:
    avisos.append("vídeo montado com a VOZ-GUIA: não serve como final")
ident = plano.get("id", a.id)
if "id=" in marca and f"id={ident};" not in marca:
    falhas.append(f"o vídeo foi montado como {marca!r}, não como {ident}")
_, palavras = m.narracao(ident, guia)
erros, av = m.validar(plano, palavras)
falhas += ["plano: " + e for e in erros]
avisos += ["plano: " + x for x in av]

# formato
item((vid["width"], vid["height"], vid["codec_name"], vid.get("pix_fmt")) == (1080, 1920, "h264", "yuv420p")
     and vid["r_frame_rate"] == "30/1",
     f"formato {vid['width']}x{vid['height']} {vid['codec_name']} {vid.get('pix_fmt')} {vid['r_frame_rate']} fps")
esperada = m.duracao_final(palavras)
dv, da = float(vid.get("duration", 0)), float(aud.get("duration", 0))
item(abs(dv - esperada) <= 0.07 and abs(da - esperada) <= 0.12,
     f"duração: imagem {dv:.2f} s, som {da:.2f} s, esperado {esperada:.2f} s (última palavra + {m.CAUDA} s)")

# quadro a quadro, em tamanho reduzido
LW, LH = 270, 480
LIMIAR = 0.3           # mudança mínima entre quadros; no vídeo bom só quadros isolados ficam abaixo
p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(v), "-an", "-vf", f"scale={LW}:{LH}:flags=area,format=gray",
                      "-f", "rawvideo", "-"], stdout=subprocess.PIPE)
# só imagem: fora da faixa, da etiqueta e da legenda, que mexem mesmo com o vídeo parado
livre = np.ones(LH, bool)
for y0, y1 in ((270, 610), (1015, 1255)):
    livre[y0 // 4:y1 // 4 + 1] = False
ant, n, pretos, parado, travas = None, 0, [], 0, []
while len(b := p.stdout.read(LW * LH)) == LW * LH:
    q = np.frombuffer(b, np.uint8).reshape(LH, LW)
    im = q[livre].astype(np.int16)
    if im.mean() < 14 or np.percentile(im, 98) < 30:
        pretos.append(n)
    if ant is not None:
        # parte que mais mudou (blocos): zoom lento ou respiração contam, ruído de compressão não
        dif = np.abs(im - ant)[: im.shape[0] // 16 * 16, : LW // 15 * 15]
        blocos = dif.reshape(im.shape[0] // 16, 16, LW // 15, 15).mean(axis=(1, 3))
        if np.percentile(blocos, 95) < LIMIAR:
            parado += 1
        else:
            if parado > 0.4 * m.FPS:
                travas.append((n - parado - 1, n - 1))
            parado = 0
    ant, n = im, n + 1
p.wait()
if parado > 0.4 * m.FPS:
    travas.append((n - parado - 1, n - 1))
item(n > 0 and not pretos, "sem quadro preto" if not pretos else
     f"{len(pretos)} quadro(s) preto(s), a partir de {pretos[0] / m.FPS:.2f} s")
item(n > 0 and not travas, "sem imagem congelada" if not travas else
     "imagem congelada em " + ", ".join(f"{x / m.FPS:.2f}–{y / m.FPS:.2f} s" for x, y in travas))

# textos: posição calculada pelo mesmo código da montagem e conferida nos pixels
if not erros:
    tx = m.Textos(plano, palavras)
    fora = set()
    for k in range(tx.ini[-1]):
        leg = tx.legenda(k / m.FPS)
        cx = [("faixa", tx.faixa.caixa, m.FAIXA_Y)] + [("etiqueta", c.caixa, (490, 600) if c.caixa[1] < 700 else (1020, 1096))
                                                       for c, _ in tx.etiquetas(k)]
        cx += [("legenda", leg.caixa, m.LEG_Y)] if leg else []
        for nome, (x0, y0, x1, y1), (ya, yb) in cx:
            if x0 < m.MARGEM or x1 > m.W - m.MARGEM or y0 < ya or y1 > yb:
                fora.add(f"{nome} em {k / m.FPS:.2f} s: x {x0}–{x1}, y {y0}–{y1}")
        for i, (na, A, _) in enumerate(cx):
            for nb, B, _ in cx[i + 1:]:
                if A[0] < B[2] and B[0] < A[2] and A[1] < B[3] and B[1] < A[3]:
                    fora.add(f"{na} e {nb} se encostam em {k / m.FPS:.2f} s")
    item(not fora, "textos dentro das margens e sem sobreposição" if not fora else
         f"texto fora do lugar ({len(fora)}): " + "; ".join(sorted(fora)[:4]))

    def quadro(k):
        b = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(0, k / m.FPS - 0.004):.4f}", "-i", str(v), "-frames:v", "1",
                            "-vf", "scale=in_color_matrix=bt709", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                           stdout=subprocess.PIPE).stdout
        return np.frombuffer(b, np.uint8).reshape(m.H, m.W, 3) if len(b) == m.W * m.H * 3 else None

    def presente(q, cam):
        """Diferença média entre o vídeo e o texto esperado, só onde o texto é opaco."""
        h, w = cam.alfa.shape[:2]
        op = cam.alfa[:, :, 0] > 253
        return float(np.abs(q[cam.y:cam.y + h, cam.x:cam.x + w][op].astype(np.float32) - cam.cor[op]).mean())
    q0 = quadro(0) if dv else None
    d0 = 999 if q0 is None else presente(q0, tx.faixa)
    item(d0 < 14, f"faixa no quadro 0 (diferença {d0:.1f})" if d0 < 14 else f"faixa AUSENTE ou diferente no quadro 0 ({d0:.1f})")
    ruins = []
    for g in tx.grupos[:: max(1, len(tx.grupos) // 8)] + [tx.grupos[-1]]:
        k = round((g["ini"] + g["fim"]) / 2 * m.FPS)
        q, leg = (quadro(k), tx.legenda(k / m.FPS)) if k < n else (None, None)
        if q is None or leg is None or presente(q, leg) > 22 or presente(q, tx.faixa) > 14:
            ruins.append(f"{k / m.FPS:.1f} s «{' '.join(g['textos'])}»")
    item(not ruins, "faixa e legenda conferem com a narração (amostras)" if not ruins else
         "faixa ou legenda não bate com o plano em: " + ", ".join(ruins))
    dito = " ".join(str(c.get(k) or "") for c in plano["cenas"] for k in ("texto", "texto2")) + " " + " ".join(plano["faixa"]["linhas"])
    ruim = re.findall(r"\b(solo|apenas|descuento|oferta|gratis|cura|dolor|sin equipo|series|repeticiones|acceso inmediato)\b", dito, re.I)
    if ruim:
        avisos.append("palavra a conferir com as decisões do diretor: " + ", ".join(sorted(set(ruim))))

# volume
r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(v), "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"],
                   capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
lufs = [float(x) for x in re.findall(r"I:\s+(-?[\d.]+) LUFS", r)]
pico = [float(x) for x in re.findall(r"Peak:\s+(-?[\d.]+) dBFS", r)]
item(bool(lufs) and abs(lufs[-1] + 14) <= 1, f"volume {lufs[-1] if lufs else '?'} LUFS (alvo -14 ±1)")
if pico and pico[-1] > -0.5:
    avisos.append(f"pico alto: {pico[-1]} dBTP")

for t, l in (("ok   ", bons), ("AVISO", avisos), ("FALHA", falhas)):
    for x in l:
        print(t, x)
print(f"{'REPROVADO' if falhas else 'APROVADO'}: {v.name}")
sys.exit(1 if falhas else 0)
