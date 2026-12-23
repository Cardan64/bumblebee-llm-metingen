#!/usr/bin/env python3
"""video-maak.py — foto → korte video via ComfyUI (03-12). Alleen standaardbibliotheek.

Vereist: scripts/video-modus.sh aan  (ComfyUI op 127.0.0.1:8188).
Voorbeelden:
  video-maak.py foto.jpg "the woman smiles and turns her head slightly, hair moves in the wind"
  video-maak.py foto.jpg "slow camera push-in" --sec 4 --seed 7
  video-maak.py foto.jpg "..." --alleen-json wf.json     (workflow opslaan; in de ComfyUI-UI te slepen)

Model: LTX-2.3 distilled Q4_K_M, 8 stappen (videomodel op de 3060, tekst-encoder Gemma-3-12B op de P100).
Zie docker/comfyui/README.md.
De prompt werkt het best in het Engels: beschrijf de BEWEGING (wat beweegt, camera), niet de foto.
"""
import argparse, json, os, shutil, struct, sys, time, urllib.request, uuid

API = "http://127.0.0.1:8188"
INPUT = "/mnt/nvme/comfyui/input"
OUTPUT = "/mnt/nvme/comfyui/output"
NEG_LTX = "blurry, low quality, still frame, frozen, watermark, text, subtitles, distorted face, deformed hands"

# (breedte, hoogte) per oriëntatie; standaard ±0,4 MP (past op de 3060), groot ±0,6 MP
FORMATEN = {
    "ltx": {"liggend": (768, 512), "staand": (512, 768), "vierkant": (640, 640)},
    "ltx-groot": {"liggend": (1024, 576), "staand": (576, 1024), "vierkant": (768, 768)},
}


def afmeting(pad):
    """(breedte, hoogte) van PNG/JPEG zonder extra pakketten."""
    with open(pad, "rb") as f:
        kop = f.read(26)
        if kop[:8] == b"\x89PNG\r\n\x1a\n":
            return struct.unpack(">II", kop[16:24])
        f.seek(2)
        while True:
            b = f.read(1)
            while b and b != b"\xff":
                b = f.read(1)
            while b == b"\xff":
                b = f.read(1)
            if not b:
                break
            m = b[0]
            lengte = struct.unpack(">H", f.read(2))[0]
            if m in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                h, w = struct.unpack(">xHH", f.read(5))
                return w, h
            f.seek(lengte - 2, 1)
    raise SystemExit(f"kan afmeting van {pad} niet lezen (alleen JPEG/PNG)")


def orientatie(w, h):
    r = w / h
    return "liggend" if r > 1.15 else "staand" if r < 0.87 else "vierkant"


def ltx_graaf(foto, prompt, w, h, frames, fps, seed, tekst_gpu):
    sigmas = "1.0, 0.99375, 0.9875, 0.98125, 0.975, 0.909375, 0.725, 0.421875, 0.0"  # distilled, 8 stappen
    return {
        # Rekenen op de 3060; wat niet past schuift ComfyUI zelf naar het werkgeheugen (RAM).
        # (DisTorch2 met de P100 als donor werkt niet met ComfyUI v0.47.1: MultiGPU-importfout, 03-12.)
        "1": {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": "ltx-2.3-22b-distilled-Q4_K_M.gguf"}},
        "2": {"class_type": "DualCLIPLoaderGGUFMultiGPU", "inputs": {"clip_name1": "gemma-3-12b-it-qat-UD-Q4_K_XL.gguf",
              "clip_name2": "ltx-2.3-22b-distilled_embeddings_connectors.safetensors", "type": "ltxv", "device": tekst_gpu}},
        "3": {"class_type": "VAELoaderKJ", "inputs": {"vae_name": "ltx-2.3-22b-distilled_video_vae.safetensors", "device": "main_device", "weight_dtype": "bf16"}},
        "4": {"class_type": "VAELoaderKJ", "inputs": {"vae_name": "ltx-2.3-22b-distilled_audio_vae.safetensors", "device": "main_device", "weight_dtype": "bf16"}},
        "10": {"class_type": "LoadImage", "inputs": {"image": foto}},
        "11": {"class_type": "ImageScale", "inputs": {"image": ["10", 0], "upscale_method": "lanczos", "width": w, "height": h, "crop": "center"}},
        "12": {"class_type": "LTXVPreprocess", "inputs": {"image": ["11", 0], "img_compression": 18}},
        "20": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": prompt}},
        "21": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": NEG_LTX}},
        "22": {"class_type": "LTXVConditioning", "inputs": {"positive": ["20", 0], "negative": ["21", 0], "frame_rate": fps}},
        "30": {"class_type": "EmptyLTXVLatentVideo", "inputs": {"width": w, "height": h, "length": frames, "batch_size": 1}},
        "31": {"class_type": "LTXVImgToVideoInplace", "inputs": {"vae": ["3", 0], "image": ["12", 0], "latent": ["30", 0], "strength": 1.0, "bypass": False}},
        "32": {"class_type": "LTXVEmptyLatentAudio", "inputs": {"frames_number": frames, "frame_rate": fps, "batch_size": 1, "audio_vae": ["4", 0]}},
        "33": {"class_type": "LTXVConcatAVLatent", "inputs": {"video_latent": ["31", 0], "audio_latent": ["32", 0]}},
        "40": {"class_type": "RandomNoise", "inputs": {"noise_seed": seed}},
        "41": {"class_type": "CFGGuider", "inputs": {"model": ["1", 0], "positive": ["22", 0], "negative": ["22", 1], "cfg": 1.0}},
        "42": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "euler"}},
        "43": {"class_type": "ManualSigmas", "inputs": {"sigmas": sigmas}},
        "44": {"class_type": "SamplerCustomAdvanced", "inputs": {"noise": ["40", 0], "guider": ["41", 0], "sampler": ["42", 0], "sigmas": ["43", 0], "latent_image": ["33", 0]}},
        "45": {"class_type": "LTXVSeparateAVLatent", "inputs": {"av_latent": ["44", 0]}},
        "50": {"class_type": "VAEDecodeTiled", "inputs": {"vae": ["3", 0], "samples": ["45", 0], "tile_size": 512, "overlap": 64, "temporal_size": 4096, "temporal_overlap": 8}},
        "51": {"class_type": "LTXVAudioVAEDecode", "inputs": {"samples": ["45", 1], "audio_vae": ["4", 0]}},
        "52": {"audio": ["51", 0]},
    }


def ltx25_graaf(foto, prompt, w, h, frames, fps, seed, tekst_gpu):
    """LTX-2.5 distilled (20-12): twee fasen zoals het officiële template — halve resolutie 8 stappen,
    latent x2 opschalen, 3 stappen verfijnen. Encoder Gemma 4 (fp8, eigen omzetting). Vereist image local/comfyui:ltx25
    (videomodus 'hermes'). Getest 20-12: 87 s (vol) / 102 s (naast hulp) per 4 s-clip."""
    S8 = "1.0, 0.99375, 0.9875, 0.98125, 0.975, 0.909375, 0.725, 0.421875, 0.0"
    S3 = "0.85, 0.7250, 0.4219, 0.0"
    return {
        "1": {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": "ltx-2.5-22b-distilled-Q4_K_M.gguf"}},
        "2": {"class_type": "CLIPLoaderMultiGPU", "inputs": {"clip_name": "gemma4-12b-with-proj-ltx-2.5-fp8-scaled.safetensors",
              "type": "ltxv", "device": tekst_gpu}},
        "3": {"class_type": "VAELoaderKJ", "inputs": {"vae_name": "ltx-2.5-video-vae-conv-bf16.safetensors", "device": "main_device", "weight_dtype": "bf16"}},
        "4": {"class_type": "VAELoaderKJ", "inputs": {"vae_name": "ltx-2.5-audio-vae-bf16.safetensors", "device": "main_device", "weight_dtype": "bf16"}},
        "10": {"class_type": "LoadImage", "inputs": {"image": foto}},
        "11": {"class_type": "ImageScale", "inputs": {"image": ["10", 0], "upscale_method": "lanczos", "width": w, "height": h, "crop": "center"}},
        "12": {"class_type": "LTXVPreprocess", "inputs": {"image": ["11", 0], "img_compression": 18}},
        "20": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": prompt}},
        "21": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": NEG_LTX}},
        "22": {"class_type": "LTXVConditioning", "inputs": {"positive": ["20", 0], "negative": ["21", 0], "frame_rate": fps}},
        "30": {"class_type": "EmptyLTXVLatentVideo", "inputs": {"width": w // 2, "height": h // 2, "length": frames, "batch_size": 1}},
        "31": {"class_type": "LTXVImgToVideoInplace", "inputs": {"vae": ["3", 0], "image": ["12", 0], "latent": ["30", 0], "strength": 0.7, "bypass": False}},
        "32": {"class_type": "LTXVEmptyLatentAudio", "inputs": {"frames_number": frames, "frame_rate": fps, "batch_size": 1, "audio_vae": ["4", 0]}},
        "33": {"class_type": "LTXVConcatAVLatent", "inputs": {"video_latent": ["31", 0], "audio_latent": ["32", 0]}},
        "40": {"class_type": "RandomNoise", "inputs": {"noise_seed": seed}},
        "41": {"class_type": "LTXVDualCFGGuider", "inputs": {"model": ["1", 0], "positive": ["22", 0], "negative": ["22", 1], "video_cfg": 1.0, "audio_cfg": 1.0}},
        "42": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "euler_ancestral"}},
        "43": {"class_type": "ManualSigmas", "inputs": {"sigmas": S8}},
        "44": {"class_type": "SamplerCustomAdvanced", "inputs": {"noise": ["40", 0], "guider": ["41", 0], "sampler": ["42", 0], "sigmas": ["43", 0], "latent_image": ["33", 0]}},
        "45": {"class_type": "LTXVSeparateAVLatent", "inputs": {"av_latent": ["44", 0]}},
        "70": {"class_type": "LatentUpscaleModelLoader", "inputs": {"model_name": "ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors"}},
        "71": {"class_type": "LTXVLatentUpsampler", "inputs": {"samples": ["45", 0], "upscale_model": ["70", 0], "vae": ["3", 0]}},
        "72": {"class_type": "LTXVImgToVideoInplace", "inputs": {"vae": ["3", 0], "image": ["12", 0], "latent": ["71", 0], "strength": 1.0, "bypass": False}},
        "73": {"class_type": "LTXVConcatAVLatent", "inputs": {"video_latent": ["72", 0], "audio_latent": ["45", 1]}},
        "74": {"class_type": "RandomNoise", "inputs": {"noise_seed": 42}},
        "75": {"class_type": "ManualSigmas", "inputs": {"sigmas": S3}},
        "76": {"class_type": "SamplerCustomAdvanced", "inputs": {"noise": ["74", 0], "guider": ["41", 0], "sampler": ["42", 0], "sigmas": ["75", 0], "latent_image": ["73", 0]}},
        "77": {"class_type": "LTXVSeparateAVLatent", "inputs": {"av_latent": ["76", 0]}},
        "50": {"class_type": "VAEDecodeTiled", "inputs": {"vae": ["3", 0], "samples": ["77", 0], "tile_size": 512, "overlap": 64, "temporal_size": 4096, "temporal_overlap": 8}},
        "51": {"class_type": "LTXVAudioVAEDecode", "inputs": {"samples": ["77", 1], "audio_vae": ["4", 0]}},
        "52": {"audio": ["51", 0]},
    }


LORAS = {  # 20-12: LTX-2.5 LoRA's van Lightricks (scripts/ltx25-iclora-ophalen.sh)
    "cinemagraph": "ltx-2.5-22b-lora-cinemagraph-0.9.safetensors",
    "slowmo": "ltx-2.5-22b-lora-slow-motion-control-1.0.safetensors",
}


CINEMA_TRIGGER = "CINEMAGRAPH_MOTION, tripod locked-off static camera, zero camera movement, seamless natural loop, "


def ltx25_opties(g, start=True, eind=None, lora=None, lora_kracht=1.0, snelheid=None):
    """Past een ltx25_graaf aan (20-12, ronde 1 videopagina):
    start=False → tekst naar video (geen startbeeld); eind=<bestand in input> → eindbeeld als gids op het laatste beeld;
    lora=<sleutel uit LORAS> → stijl-LoRA op het videomodel (beide fasen).
    Beide LoRA's zijn image-to-video (modelkaarten Lightricks):
    - cinemagraph: triggerwoord CINEMAGRAPH_MOTION vooraan de prompt (zie CINEMA_TRIGGER), kracht 1,0–1,2.
    - slowmo: snelheid s (1 = gewoon, 0,5 = 2× trager, 0,2 = 5× trager): conditionering en audio-latent op
      fps/s (bewegings-fps), uitvoer blijft op fps; geen 'slow motion' in de prompt (officiële workflow)."""
    if not start:
        for k in ("31", "72"):
            g.pop(k)
        if not eind:
            for k in ("10", "11", "12"):
                g.pop(k)
    s1, s2 = (["31", 0], ["72", 0]) if start else (["30", 0], ["71", 0])
    if eind:
        w, h = g["11"]["inputs"]["width"], g["11"]["inputs"]["height"]
        if start:
            g["15"] = {"class_type": "LoadImage", "inputs": {"image": eind}}
        else:  # zonder startbeeld: nodes 10-12 hergebruiken voor het eindbeeld
            g["10"]["inputs"]["image"] = eind
        if start:
            g["16"] = {"class_type": "ImageScale", "inputs": {"image": ["15", 0], "upscale_method": "lanczos", "width": w, "height": h, "crop": "center"}}
            g["17"] = {"class_type": "LTXVPreprocess", "inputs": {"image": ["16", 0], "img_compression": 18}}
        eb = ["17", 0] if start else ["12", 0]
        g["35"] = {"class_type": "LTXVAddGuide", "inputs": {"positive": ["22", 0], "negative": ["22", 1], "vae": ["3", 0],
                   "latent": s1, "image": eb, "frame_idx": -1, "strength": 1.0}}
        g["46"] = {"class_type": "LTXVCropGuides", "inputs": {"positive": ["35", 0], "negative": ["35", 1], "latent": ["45", 0]}}
        g["80"] = {"class_type": "LTXVAddGuide", "inputs": {"positive": ["46", 0], "negative": ["46", 1], "vae": ["3", 0],
                   "latent": s2, "image": eb, "frame_idx": -1, "strength": 1.0}}
        g["78"] = {"class_type": "LTXVDualCFGGuider", "inputs": {"model": ["1", 0], "positive": ["80", 0], "negative": ["80", 1],
                   "video_cfg": 1.0, "audio_cfg": 1.0}}
        g["79"] = {"class_type": "LTXVCropGuides", "inputs": {"positive": ["80", 0], "negative": ["80", 1], "latent": ["77", 0]}}
        g["33"]["inputs"]["video_latent"] = ["35", 2]
        g["41"]["inputs"]["positive"] = ["35", 0]; g["41"]["inputs"]["negative"] = ["35", 1]
        g["71"]["inputs"]["samples"] = ["46", 2]
        g["73"]["inputs"]["video_latent"] = ["80", 2]
        g["76"]["inputs"]["guider"] = ["78", 0]
        g["50"]["inputs"]["samples"] = ["79", 2]
    else:
        g["33"]["inputs"]["video_latent"] = s1
        g["73"]["inputs"]["video_latent"] = s2
    if lora == "cinemagraph" and "CINEMAGRAPH_MOTION" not in g["20"]["inputs"]["text"]:
        g["20"]["inputs"]["text"] = CINEMA_TRIGGER + g["20"]["inputs"]["text"]
    if lora == "slowmo" and snelheid:
        bfps = round(g["22"]["inputs"]["frame_rate"] / max(snelheid, 0.01))
        g["22"]["inputs"]["frame_rate"] = bfps
        g["32"]["inputs"]["frame_rate"] = bfps
    if lora:
        g["5"] = {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["1", 0], "lora_name": LORAS[lora], "strength_model": lora_kracht}}
        for k in ("41", "78"):
            if k in g:
                g[k]["inputs"]["model"] = ["5", 0]
        if lora == "slowmo":  # 20-12: 654 MB-LoRA in fase 2 (volle resolutie) = OOM op de 3060 → fase 2 zonder LoRA
            if "78" not in g:  # fase 2 had dezelfde gids als fase 1; eigen gids zonder LoRA
                g["78"] = {"class_type": "LTXVDualCFGGuider", "inputs": dict(g["41"]["inputs"])}
                g["76"]["inputs"]["guider"] = ["78", 0]
            g["78"]["inputs"]["model"] = ["1", 0]
    return g


def vraag(pad, data=None):
    req = urllib.request.Request(API + pad, data=json.dumps(data).encode() if data is not None else None,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read() or b"{}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("foto"); p.add_argument("prompt")
    p.add_argument("--groot", action="store_true", help="±0,6 MP i.p.v. ±0,4 MP (trager, meer geheugen)")
    p.add_argument("--sec", type=float, default=5.0, help="lengte in seconden (standaard 5)")
    p.add_argument("--fps", type=int, default=24)
    p.add_argument("--seed", type=int, default=None, help="vast getal = herhaalbaar; leeg = willekeurig")
    p.add_argument("--orientatie", choices=["liggend", "staand", "vierkant"], help="standaard: zoals de foto")
    p.add_argument("--versie", choices=["23", "25"], default="23",
                   help="23 = LTX-2.3 (videomodus aan); 25 = LTX-2.5 twee fasen (videomodus hermes)")
    p.add_argument("--tekst-gpu", default=None,
                   help="waar de tekst-encoder draait (standaard: 2.3 → P100 cuda:1; 2.5 → 3060 cuda:0)")
    p.add_argument("--naam", help="naam van de uitvoer (standaard: fotonaam)")
    p.add_argument("--alleen-json", metavar="BESTAND", help="alleen de workflow (API-formaat) opslaan, niet draaien")
    p.add_argument("--eind", metavar="FOTO", help="eindbeeld (alleen --versie 25): de clip eindigt op deze foto")
    p.add_argument("--lora", choices=sorted(LORAS), help="effect-LoRA (alleen --versie 25)")
    p.add_argument("--lora-kracht", type=float, default=None, help="standaard 1,1 (cinemagraph) / 1,0 (slowmo)")
    p.add_argument("--snelheid", type=float, default=0.5, help="slowmo: 0,5 = 2× trager, 0,2 = 5× trager")
    a = p.parse_args()

    def naar_input(pad):
        bron = os.path.abspath(pad)
        if not os.path.isfile(bron):
            sys.exit(f"foto niet gevonden: {bron}")
        if os.path.dirname(bron) != INPUT:
            shutil.copy2(bron, os.path.join(INPUT, os.path.basename(bron)))
        return bron, os.path.basename(bron)

    t2v = a.foto == "-"  # 20-12: "-" = tekst naar video (geen startbeeld)
    if (t2v or a.eind or a.lora) and a.versie != "25":
        sys.exit("tekst naar video, eindbeeld en LoRA kunnen alleen met --versie 25")
    eind_in = naar_input(a.eind)[1] if a.eind else None
    if t2v:
        naam_in = None
        ori = a.orientatie or "liggend"
    else:
        bron, naam_in = naar_input(a.foto)
        w0, h0 = afmeting(bron)
        ori = a.orientatie or orientatie(w0, h0)
    w, h = FORMATEN["ltx-groot" if a.groot else "ltx"][ori]
    frames = int(round(a.sec * a.fps / 8)) * 8 + 1  # LTX wil 8n+1 beelden
    seed = a.seed if a.seed is not None else int.from_bytes(os.urandom(6), "big")
    naam = a.naam or (os.path.splitext(naam_in)[0] if naam_in else "tekst")

    if a.versie == "25":
        g = ltx25_graaf(naam_in or "leeg.png", a.prompt, w, h, frames, a.fps, seed, a.tekst_gpu or "cuda:0")
        kracht = a.lora_kracht if a.lora_kracht is not None else (1.1 if a.lora == "cinemagraph" else 1.0)
        ltx25_opties(g, start=not t2v, eind=eind_in, lora=a.lora, lora_kracht=kracht, snelheid=a.snelheid)
    else:
        g = ltx_graaf(naam_in, a.prompt, w, h, frames, a.fps, seed, a.tekst_gpu or "cuda:1")
    extra = g.pop("52")  # audio-koppeling (LTX maakt geluid; de webversie haalt het weg)
    g["60"] = {"class_type": "VHS_VideoCombine", "inputs": {"images": ["50", 0], "frame_rate": a.fps, "loop_count": 0,
               "filename_prefix": f"video/{naam}-ltx", "format": "video/h264-mp4", "pix_fmt": "yuv420p", "crf": 17,
               "save_metadata": True, "trim_to_audio": False, "pingpong": False, "save_output": True, **extra}}

    if a.alleen_json:
        json.dump(g, open(a.alleen_json, "w"), indent=1)
        print(f"workflow opgeslagen: {a.alleen_json}"); return

    print(f"ltx: {naam_in or 'tekst'}{' + eind ' + eind_in if eind_in else ''}{' + lora ' + a.lora if a.lora else ''} → {w}x{h} ({ori}), {frames} beelden = {frames / a.fps:.1f} s @ {a.fps} fps, seed {seed}")
    start = time.time()
    if a.lora == "slowmo":  # 20-12: slowmo zit op de grens van 12 GB (1 van 6 OOM) → eerst alles vrijgeven
        try:
            vraag("/free", {"unload_models": True, "free_memory": True}); time.sleep(3)
        except Exception:
            pass
    try:
        r = vraag("/prompt", {"prompt": g, "client_id": str(uuid.uuid4())})
    except urllib.error.HTTPError as e:
        sys.exit(f"ComfyUI weigert de workflow:\n{e.read().decode()[:3000]}")
    except urllib.error.URLError:
        sys.exit("ComfyUI niet bereikbaar. Eerst: scripts/video-modus.sh aan")
    pid = r["prompt_id"]
    while True:
        time.sleep(3)
        h_ = vraag(f"/history/{pid}").get(pid)
        if h_ and h_.get("status", {}).get("completed") is not None or (h_ and h_.get("outputs")):
            break
        if h_ and h_.get("status", {}).get("status_str") == "error":
            break
        print(f"\r  bezig… {time.time() - start:5.0f} s", end="", flush=True)
    print()
    st = h_.get("status", {})
    if st.get("status_str") != "success":
        for m in st.get("messages", []):
            if m[0] == "execution_error":
                sys.exit(f"FOUT in node {m[1].get('node_type')}: {m[1].get('exception_message')}")
        sys.exit(f"mislukt: {st}")
    for uit in h_["outputs"].values():
        for v in uit.get("gifs", []) + uit.get("images", []) + uit.get("videos", []):
            pad = os.path.join(OUTPUT, v.get("subfolder", ""), v["filename"])
            print(f"KLAAR in {time.time() - start:.0f} s: {pad}")
            print(f"Voor de website: scripts/video-voor-web.sh '{pad}'")


if __name__ == "__main__":
    main()
