#!/usr/bin/env python3
"""video-afwerken.py — maakt een clip klaar voor TikTok/YouTube met de ingebouwde ComfyUI-modellen — 20-12-2026.
  * SeedVR2 3B (int8): echte opschaling naar de eindmaat (bijv. 576x1024 → 1080x1920), detail opnieuw opgebouwd.
  * FILM: extra tussenbeelden (24 → 48 fps), vloeiender beweging.
Geluid gaat ongewijzigd mee. Vereist videomodus 'hermes' of 'aan' (ComfyUI op :8188).
  video-afwerken.py clip.mp4 --maat 1080x1920 [--geen-opschalen] [--vloeiend] [--naam X]
Modellen: models/diffusion_models/seedvr2_3b_int8_convrot, models/vae/seedvr2_ema_vae_fp16,
models/frame_interpolation/film_net_fp16 (Comfy-Org op Hugging Face, openbaar).
"""
import argparse, json, os, shutil, subprocess, sys, time, uuid
import urllib.error, urllib.request

API = "http://127.0.0.1:8188"; INPUT = "/mnt/nvme/comfyui/input"; OUTPUT = "/mnt/nvme/comfyui/output"


def graaf(clip, W, H, fps, opschalen=True, vloeiend=False, prefix="video/afgewerkt", seed=42, chunk=0):
    g = {
        "1": {"class_type": "LoadVideo", "inputs": {"file": clip}},
        "2": {"class_type": "GetVideoComponents", "inputs": {"video": ["1", 0]}},
        "3": {"class_type": "ImageScale", "inputs": {"image": ["2", 0], "upscale_method": "lanczos", "width": W, "height": H, "crop": "center"}},
    }
    beeld = ["3", 0]
    if opschalen:
        g.update({
            "10": {"class_type": "UNETLoader", "inputs": {"unet_name": "seedvr2_3b_int8_convrot.safetensors", "weight_dtype": "default"}},
            "11": {"class_type": "VAELoader", "inputs": {"vae_name": "seedvr2_ema_vae_fp16.safetensors"}},
            "12": {"class_type": "SeedVR2Preprocess", "inputs": {"resized_images": ["3", 0]}},
            "13": {"class_type": "VAEEncode", "inputs": {"pixels": ["12", 0], "vae": ["11", 0]}},
            "14": {"class_type": "SeedVR2TemporalChunk", "inputs": {"latent": ["13", 0], "temporal_overlap": 2, **({"chunking_mode": "manual", "chunking_mode.frames_per_chunk": chunk} if chunk else {"chunking_mode": "auto"})}},
            "15": {"class_type": "SeedVR2Conditioning", "inputs": {"model": ["10", 0], "vae_conditioning": ["14", 0]}},
            "16": {"class_type": "KSampler", "inputs": {"model": ["10", 0], "positive": ["15", 0], "negative": ["15", 1],
                   "latent_image": ["14", 0], "seed": seed, "steps": 1, "cfg": 1.0, "sampler_name": "euler",
                   "scheduler": "simple", "denoise": 1.0}},
            "17": {"class_type": "SeedVR2TemporalMerge", "inputs": {"latents": ["16", 0], "temporal_overlap": ["14", 1]}},
            "18": {"class_type": "VAEDecodeTiled", "inputs": {"samples": ["17", 0], "vae": ["11", 0], "tile_size": 512,
                   "overlap": 64, "temporal_size": 64, "temporal_overlap": 8}},
            "19": {"class_type": "SeedVR2PostProcessing", "inputs": {"images": ["18", 0], "original_resized_images": ["3", 0],
                   "color_correction_method": "lab"}},
        })
        beeld = ["19", 0]
    uit_fps = fps
    if vloeiend:
        g["20"] = {"class_type": "FrameInterpolationModelLoader", "inputs": {"model_name": "film_net_fp16.safetensors"}}
        g["21"] = {"class_type": "FrameInterpolate", "inputs": {"interp_model": ["20", 0], "images": beeld, "multiplier": 2}}
        beeld = ["21", 0]; uit_fps = fps * 2
    g["60"] = {"class_type": "VHS_VideoCombine", "inputs": {"images": beeld, "audio": ["2", 1], "frame_rate": uit_fps, "loop_count": 0,
               "filename_prefix": prefix, "format": "video/h264-mp4", "pix_fmt": "yuv420p", "crf": 15,
               "save_metadata": True, "trim_to_audio": False, "pingpong": False, "save_output": True}}
    return g


def vraag(pad, data=None):
    req = urllib.request.Request(API + pad, data=json.dumps(data).encode() if data else None, headers={"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=60))


def draai(g):
    try:
        pid = vraag("/prompt", {"prompt": g, "client_id": str(uuid.uuid4())})["prompt_id"]
    except urllib.error.HTTPError as e:
        sys.exit(f"WEIGERT: {e.read().decode()[:3000]}")
    while True:
        time.sleep(3)
        h_ = vraag(f"/history/{pid}").get(pid)
        if h_ and (h_.get("outputs") or h_.get("status", {}).get("status_str") == "error" or h_.get("status", {}).get("completed")):
            break
    st = h_.get("status", {})
    if st.get("status_str") != "success":
        for m in st.get("messages", []):
            if m[0] == "execution_error":
                sys.exit(f"FOUT {m[1].get('node_type')}: {m[1].get('exception_message')}"[:3000])
        sys.exit(f"mislukt: {st}")
    paden = [os.path.join(OUTPUT, v.get("subfolder", ""), v["filename"])
             for uit in h_["outputs"].values() for v in uit.get("gifs", []) + uit.get("videos", [])]
    for pad in paden:
        if pad.endswith("-audio.mp4"):
            return pad
    for pad in paden:
        if os.path.exists(pad[:-4] + "-audio.mp4"):
            return pad[:-4] + "-audio.mp4"
    return paden[0]


SEGMENT = 49   # beelden per SeedVR2-stuk: 121 in één keer liep OOM op de 3060 (test 20-12), 49 ging steeds goed


def aantal_beelden(p):
    return int(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames", "-show_entries",
                                        "stream=nb_read_frames", "-of", "csv=p=0", p]).strip())


def afwerken(bron, W, H, fps, opschalen=True, vloeiend=False, prefix="video/afgewerkt", chunk=0):
    stam = "afwerk-" + os.path.splitext(os.path.basename(bron))[0]
    n = aantal_beelden(bron) if opschalen else 0
    if not opschalen or n <= SEGMENT:
        shutil.copy2(bron, os.path.join(INPUT, stam + ".mp4"))
        return draai(graaf(stam + ".mp4", W, H, fps, opschalen, vloeiend, prefix, chunk=chunk))
    # SeedVR2 per stuk van 49 beelden (zonder FILM), stukken plakken (geluid van het origineel), daarna FILM over het geheel
    stukken = []
    for k, b in enumerate(range(0, n, SEGMENT)):
        e = min(b + SEGMENT, n)
        deel = os.path.join(INPUT, f"{stam}-s{k}.mp4")
        subprocess.run(["taskset", "-c", "0-3", "nice", "-n", "10", "ffmpeg", "-v", "error", "-y", "-threads", "4", "-filter_threads", "2", "-i", bron, "-vf", f"select=between(n\\,{b}\\,{e - 1}),setpts=N/({fps}*TB)",
                        "-af", f"atrim=start={b / fps:.4f}:end={e / fps:.4f},asetpts=PTS-STARTPTS",   # stuk houdt geluid (VHS verwacht audio)
                        "-c:a", "aac", "-c:v", "libx264", "-crf", "10", "-pix_fmt", "yuv420p", "-threads", "4", deel], check=True)
        stukken.append(draai(graaf(os.path.basename(deel), W, H, fps, True, False, f"{prefix}-s{k}", chunk=chunk)))
    lijst = os.path.join(INPUT, f"{stam}-lijst.txt")
    with open(lijst, "w") as f:
        f.writelines(f"file '{p}'\n" for p in stukken)
    heel = os.path.join(INPUT, f"{stam}-heel.mp4")
    subprocess.run(["taskset", "-c", "0-3", "nice", "-n", "10", "ffmpeg", "-v", "error", "-y", "-threads", "4", "-filter_threads", "2", "-f", "concat", "-safe", "0", "-i", lijst, "-i", bron,
                    "-map", "0:v", "-map", "1:a?", "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", "-c:a", "copy",
                    "-threads", "4", heel], check=True)
    if not vloeiend:
        return heel
    return draai(graaf(os.path.basename(heel), W, H, fps, False, True, prefix))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("clip"); p.add_argument("--maat", default="1080x1920")
    p.add_argument("--fps", type=int, default=24)
    p.add_argument("--geen-opschalen", action="store_true"); p.add_argument("--vloeiend", action="store_true")
    p.add_argument("--naam"); p.add_argument("--alleen-json")
    p.add_argument("--chunk", type=int, default=0, help="SeedVR2 beelden per chunk (4n+1); 0 = automatisch")
    a = p.parse_args()
    W, H = (int(x) for x in a.maat.lower().split("x"))
    bron = os.path.abspath(a.clip)
    naam = a.naam or os.path.splitext(os.path.basename(bron))[0]
    if a.alleen_json:
        json.dump(graaf("x.mp4", W, H, a.fps, not a.geen_opschalen, a.vloeiend), open(a.alleen_json, "w"), indent=1); return
    t0 = time.time()
    uit = afwerken(bron, W, H, a.fps, not a.geen_opschalen, a.vloeiend, f"video/{naam}-afgewerkt", chunk=a.chunk)
    print(f"KLAAR in {time.time() - t0:.0f} s: {uit}", flush=True)


if __name__ == "__main__":
    main()
