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


def post(wf):
    req = urllib.request.Request(URL + "/prompt", data=json.dumps({"prompt": wf}).encode(),
                                 headers={"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req))["prompt_id"]


so = sys.argv[2].split(",") if len(sys.argv) > 2 else list(IMAGENS)
fila = {post(fluxo(n, *IMAGENS[n])): n for n in so}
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
