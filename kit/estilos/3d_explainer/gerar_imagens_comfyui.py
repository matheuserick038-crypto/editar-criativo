"""Gera as imagens do criativo de Natal no ComfyUI local (SDXL) e copia para 04_imagens/natal3d."""
import json, shutil, sys, time, urllib.request
from pathlib import Path

URL = "http://127.0.0.1:8188"
COMFY_OUT = Path(__import__("os").environ.get("COMFY_DIR") or Path.home() / "ComfyUI") / "output"
DEST = Path(sys.argv[1])
DEST.mkdir(parents=True, exist_ok=True)

MULHER = ("brazilian woman in her early fifties, short wavy brown hair, natural makeup, friendly face, "
          "realistic skin texture")
RECORTE = "isolated on plain light gray seamless studio background, soft even studio lighting, sharp focus, photo, 85mm"
NEG_PESSOA = ("cartoon, illustration, painting, deformed, extra fingers, extra limbs, bad hands, bad anatomy, "
              "blurry, lowres, text, watermark, logo, cropped head")
NEG_OBJ = "person, hands, text, watermark, logo, blurry, lowres, background clutter, shadow on wall"

IMAGENS = {
    "bg_sala_noite": (832, 1216, 11,
        "cozy brazilian living room at night decorated for christmas, tall decorated christmas tree with warm "
        "fairy lights, wrapped gifts on the floor under the tree, beige sofa, warm lamp light, no people, "
        "interior photography, 35mm, cinematic, warm tones",
        "people, person, text, watermark, lowres, blurry, cartoon"),
    "bg_sala_dia": (832, 1216, 12,
        "bright cozy living room in the morning, small christmas tree in the corner, rolled yoga mat on wooden "
        "floor, green plants, big window with soft natural light, no people, interior photography, 35mm",
        "people, person, text, watermark, lowres, blurry, cartoon"),
    "p_lista": (832, 1216, 21,
        f"waist up photo of a {MULHER}, wearing a cozy red knit sweater, holding a long handwritten christmas "
        f"gift list and a pen, looking at the list thoughtfully, {RECORTE}", NEG_PESSOA),
    "p_abaixada": (832, 1216, 22,
        f"full body photo of a {MULHER}, wearing a cozy red knit sweater and blue jeans, crouching down low on "
        f"the floor and picking up a small wrapped christmas gift box with both hands, side view, {RECORTE}",
        NEG_PESSOA),
    "p_alongando": (832, 1216, 23,
        f"full body photo of a {MULHER}, wearing comfortable gray sportswear and sneakers, standing and doing a "
        f"gentle side stretch with one arm raised over her head, relaxed smile, {RECORTE}", NEG_PESSOA),
    "p_alongando2": (832, 1216, 41,
        f"full body photo of a {MULHER}, average body, wearing a loose lilac t-shirt and gray leggings, barefoot, "
        f"standing and stretching both arms straight up over her head with fingers interlaced, eyes closed, "
        f"peaceful smile, morning stretch, {RECORTE}", NEG_PESSOA + ", muscular, bodybuilder, hands on hips"),
    "p_celular": (832, 1216, 24,
        f"waist up photo of a {MULHER}, wearing a cozy red knit sweater, smiling and looking at a smartphone in "
        f"her hands, happy, {RECORTE}", NEG_PESSOA),
    "o_presente": (1024, 1024, 31,
        "3d render of a red christmas gift box with a shiny gold satin ribbon and big bow, glossy, soft studio "
        "lighting, isolated on pure white background, product shot, octane render, high detail", NEG_OBJ),
    "o_presente2": (1024, 1024, 51,
        "3d render of a closed square gift box wrapped in glossy red paper, tied with a gold satin ribbon and a "
        "gold bow on top, the whole box fully visible and centered, soft studio lighting, isolated on pure white "
        "background, product shot, octane render", NEG_OBJ + ", cropped, cut off"),
    "p_celular2": (832, 1216, 52,
        f"waist up photo of a {MULHER}, wearing a cozy red knit sweater, holding a smartphone in front of her "
        f"chest with both hands, looking down at the screen and smiling, centered, whole body inside the frame "
        f"with space around her, {RECORTE}", NEG_PESSOA + ", phone call, phone at ear"),
    "o_ampulheta": (1024, 1024, 32,
        "3d render of an elegant golden hourglass with sand falling, glossy gold metal and glass, soft studio "
        "lighting, isolated on pure white background, product shot, octane render", NEG_OBJ),
    "o_panetone": (1024, 1024, 33,
        "3d render of a tall italian panettone christmas cake with candied fruit, golden brown top, appetizing, "
        "soft studio lighting, isolated on pure white background, product shot, octane render", NEG_OBJ),
    "o_escudo": (1024, 1024, 34,
        "3d render of a glossy gold shield badge with a big white check mark in the center, soft studio "
        "lighting, isolated on pure white background, icon, octane render", NEG_OBJ),
}


# ---- rodada 2 (depois da avaliação do agente avaliador-imagens): mesma mulher em todas, objetos em fundo cinza
M2 = ("52 year old brazilian woman, olive skin, brown eyes, chin-length wavy dark brown hair with a few gray "
      "strands, side part, small gold hoop earrings, light natural makeup, realistic skin with fine wrinkles")
CINZA = "plain mid gray studio background, soft studio lighting"
NEG_P2 = NEG_PESSOA + ", fused fingers, six fingers, missing fingers, extra hands, mitten hands"
R2 = {
    "p2_abaixada": (832, 1216, [201, 202, 203],
        f"full body photo of a {M2}, wearing a red knit sweater and blue jeans, kneeling on one knee on the floor, "
        f"one hand pressing on her knee to stand up, other hand holding a small wrapped red gift, slight effort on "
        f"her face, side view, entire body in frame including feet, {RECORTE}",
        NEG_P2 + ", laughing, big smile, large box, cropped feet"),
    "p2_alongando": (832, 1216, [211, 212, 213],
        f"full body photo of a {M2}, wearing a loose lilac long sleeve t-shirt and gray leggings, barefoot, standing "
        f"straight, both arms raised straight above her head with palms pressed together, gentle overhead stretch, "
        f"eyes closed, soft smile, front view, whole body in frame from head to feet, {RECORTE}",
        NEG_P2 + ", arms spread wide, waving, cheering, dancing, cut off hands, cropped feet, gray hair, white hair, muscular"),
    "p2_celular": (832, 1216, [221, 222, 223],
        f"waist up photo of a {M2}, wearing a red knit v-neck sweater, holding a smartphone in one hand in front of "
        f"her chest, thumb on the screen, other arm relaxed down, looking at the phone screen with a warm smile, "
        f"centered with space around her, {RECORTE}",
        NEG_P2 + ", both hands on phone, tangled fingers, phone call, phone at ear, looking at camera"),
    "o2_presente": (1024, 1024, [231, 232],
        "3d render of a single red gift box, cube shape, glossy red wrapping paper, thin flat gold ribbon crossing the "
        "top and down the sides, small neat gold bow on top center, three-quarter view from slightly above, small "
        f"object centered with lots of empty space around, {CINZA}, soft shadow under the box, clean 3d icon, blender",
        "white box, white paper, open box, cropped, cut off, close-up, multiple boxes, melted, liquid metal, chrome, "
        "deformed ribbon, extra ribbons, big bow, text, watermark, logo, person, hands, blurry, lowres"),
    "o2_panetone": (1024, 1024, [241, 242],
        "product photo of a whole traditional italian panettone, tall dome shaped sweet bread in a brown paper baking "
        "mold, golden brown domed top, raisins and candied fruit on the crust, uncut, standing alone, front view, "
        f"entire object in frame with space around, {CINZA}, sharp focus",
        "cake, frosting, icing, white cake, layered cake, cake stand, plate, slice, sliced, cut, ribbon, bow, "
        "christmas ornaments, cropped, text, watermark, logo, person, hands, blurry, lowres"),
    "o2_escudo": (1024, 1024, [251, 252],
        "3d render of a glossy polished gold shield badge icon, simple bevelled rim, smooth empty center, front view, "
        f"centered with space around, {CINZA}, clean 3d icon",
        "text, letters, symbol, cross, x mark, check mark, emblem, engraving, logo, cropped, blurry, lowres, watermark"),
    "bg2_sala_dia": (832, 1216, [261],
        "bright cozy living room in the morning, small christmas tree with red ornaments next to the big window, warm "
        "fairy lights on the window frame, rolled green yoga mat on wooden floor, plants, soft natural light, no "
        "people, interior photography, 35mm", "people, person, text, watermark, lowres, blurry, cartoon"),
}
for _nome, (_w, _h, _seeds, _pos, _neg) in R2.items():
    for _i, _s in enumerate(_seeds, 1):
        IMAGENS[f"{_nome}_{_i}"] = (_w, _h, _s, _pos, _neg)


def fluxo(nome, w, h, seed, pos, neg):
    return {
        "4": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": "sd_xl_base_1.0.safetensors"}},
        "5": {"class_type": "EmptyLatentImage", "inputs": {"width": w, "height": h, "batch_size": 1}},
        "6": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["4", 1], "text": pos}},
        "7": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["4", 1], "text": neg}},
        "3": {"class_type": "KSampler", "inputs": {"model": ["4", 0], "positive": ["6", 0], "negative": ["7", 0],
              "latent_image": ["5", 0], "seed": seed, "steps": 24, "cfg": 6.5,
              "sampler_name": "dpmpp_2m", "scheduler": "karras", "denoise": 1}},
        "8": {"class_type": "VAEDecode", "inputs": {"samples": ["3", 0], "vae": ["4", 2]}},
        "9": {"class_type": "SaveImage", "inputs": {"images": ["8", 0], "filename_prefix": f"natal3d_{nome}"}},
    }


# ---- rodada 3: mesmo rosto em todas as cenas com IPAdapter Plus Face (referência = ref_rosto.png na pasta input
# do ComfyUI, recortada da mulher que já está no vídeo). Sem insightface (DLL bloqueada pelo Smart App Control).
REF_ROSTO = "ref_rosto.png"
PESO_ROSTO = 0.8
R3 = {
    "p3_lista": (832, 1216, [301, 302, 303],
        f"waist up photo of a {M2}, wearing a cozy red knit turtleneck sweater, holding a sheet of white paper with a "
        f"short handwritten list in one hand and a pen in the other, looking down at the paper, thoughtful face, {RECORTE}",
        NEG_P2 + ", book, notebook, looking at camera, big smile, readable text"),
    "p3_alongando": (832, 1216, [311, 312, 313],
        f"full body photo of a {M2}, wearing a loose lilac long sleeve t-shirt and gray leggings, barefoot, standing, "
        f"doing a gentle side stretch, right arm raised over her head and bending to the side, left hand on her hip, "
        f"calm happy face, front view, whole body in frame from head to feet, {RECORTE}",
        NEG_P2 + ", crop top, bare belly, midriff, cheering, dancing, cut off hands, cropped feet, gray hair, muscular"),
    "p3_celular": (832, 1216, [321, 322, 323],
        f"waist up photo of a {M2}, wearing a red knit v-neck sweater, holding a smartphone in her right hand in front "
        f"of her chest, looking down at the phone screen with a warm smile, left arm relaxed down, {RECORTE}",
        NEG_P2 + ", both hands on phone, tangled fingers, phone call, phone at ear, looking at camera"),
}
ROSTO = set()
for _nome, (_w, _h, _seeds, _pos, _neg) in R3.items():
    for _i, _s in enumerate(_seeds, 1):
        IMAGENS[f"{_nome}_{_i}"] = (_w, _h, _s, _pos, _neg)
        ROSTO.add(f"{_nome}_{_i}")


def fluxo_rosto(nome, w, h, seed, pos, neg):
    wf = fluxo(nome, w, h, seed, pos, neg)
    wf["20"] = {"class_type": "IPAdapterModelLoader", "inputs": {"ipadapter_file": "ip-adapter-plus-face_sdxl_vit-h.safetensors"}}
    wf["21"] = {"class_type": "CLIPVisionLoader", "inputs": {"clip_name": "CLIP-ViT-H-14-laion2B-s32B-b79K.safetensors"}}
    wf["22"] = {"class_type": "LoadImage", "inputs": {"image": REF_ROSTO}}
    wf["23"] = {"class_type": "IPAdapterAdvanced", "inputs": {
        "model": ["4", 0], "ipadapter": ["20", 0], "image": ["22", 0], "clip_vision": ["21", 0],
        "weight": PESO_ROSTO, "weight_type": "linear", "combine_embeds": "concat",
        "start_at": 0.3, "end_at": 1.0, "embeds_scaling": "V only"}}
    wf["3"]["inputs"]["model"] = ["23", 0]
    return wf


# ---- rodada 3b: o SDXL não obedece pose (celular na mão, braços para cima). Então parte de uma imagem que já tem a
# pose certa (img2img, denoise parcial) e o IPAdapter troca o rosto. Imagem base copiada para ComfyUI/input.
BASE_POSE = {  # nome -> (imagem base em input/, denoise, sementes, prompt, negativo)
    "p4_celular": ("pose_celular.png", 0.55, [401, 402], R3["p3_celular"][3], R3["p3_celular"][4]),
    "p4_alongando": ("pose_alongando.png", 0.62, [411, 412],
        f"full body photo of a {M2}, wearing a loose lilac long sleeve t-shirt that covers her belly and gray "
        f"leggings, barefoot, standing, stretching with both arms raised over her head, eyes closed, calm smile, "
        f"whole body in frame from head to feet, {RECORTE}", R3["p3_alongando"][4]),
    "p4_lista": ("pose_lista.png", 0.55, [421, 422], R3["p3_lista"][3], R3["p3_lista"][4]),
}
for _nome, (_img, _dn, _seeds, _pos, _neg) in BASE_POSE.items():
    for _i, _s in enumerate(_seeds, 1):
        IMAGENS[f"{_nome}_{_i}"] = (0, 0, _s, _pos, _neg)


def fluxo_pose(nome, w, h, seed, pos, neg):
    img, dn = BASE_POSE[nome.rsplit("_", 1)[0]][:2]
    wf = fluxo_rosto(nome, 64, 64, seed, pos, neg)
    wf["30"] = {"class_type": "LoadImage", "inputs": {"image": img}}
    wf["31"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["30", 0], "vae": ["4", 2]}}
    wf["3"]["inputs"]["latent_image"] = ["31", 0]
    wf["3"]["inputs"]["denoise"] = dn
    del wf["5"]
    return wf


def post(wf):
    req = urllib.request.Request(URL + "/prompt", data=json.dumps({"prompt": wf}).encode(),
                                 headers={"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req))["prompt_id"]


so = sys.argv[2].split(",") if len(sys.argv) > 2 else list(IMAGENS)
def escolher(n):
    if n.rsplit("_", 1)[0] in BASE_POSE:
        return fluxo_pose
    return fluxo_rosto if n in ROSTO else fluxo


fila = {post(escolher(n)(n, *IMAGENS[n])): n for n in so}
t0 = time.time()
while fila:
    time.sleep(5)
    for pid, nome in list(fila.items()):
        h = json.load(urllib.request.urlopen(f"{URL}/history/{pid}"))
        if pid not in h:
            continue
        st = h[pid].get("status", {}).get("status_str")
        imgs = [i for o in h[pid]["outputs"].values() for i in o.get("images", [])]
        if st == "success" and imgs:
            shutil.copy2(COMFY_OUT / imgs[0]["subfolder"] / imgs[0]["filename"], DEST / f"{nome}.png")
            print(f"ok {nome}  {time.time() - t0:.0f}s", flush=True)
        else:
            print(f"ERRO {nome}: {json.dumps(h[pid].get('status'))[:500]}", flush=True)
        del fila[pid]
print("fim", flush=True)
