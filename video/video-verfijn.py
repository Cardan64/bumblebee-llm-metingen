#!/usr/bin/env python3
"""video-verfijn.py — maakt een bestaande LTX-clip scherper met de IC-LoRA Refine-Details (LTX-2.5) — 20-12-2026.
Vereist videomodus 'hermes' (image local/comfyui:ltx25). Eén tegel: de clip wordt (lanczos) naar max 1024x576
geschaald en als referentie gebruikt; LTX bouwt dezelfde beelden opnieuw op met fijn detail. Geen geluid (LoRA
niet getraind op audio); het origineel geluid kan er met ffmpeg weer onder.
  video-verfijn.py <clip.mp4> [--naam X] [--seed N]
"""
import argparse, json, os, shutil, subprocess, sys, time, urllib.request, uuid
API = "http://127.0.0.1:8188"; INPUT = "/mnt/nvme/comfyui/input"; OUTPUT = "/mnt/nvme/comfyui/output"
POS = "sharp photographic detail, crisp natural texture, fine surface detail, clean edges, natural film grain, high resolution footage"
NEG = "blurry, soft, plastic, smeared detail, oversharpened halos, warped faces"
S8 = "1.0, 0.99375, 0.9875, 0.98125, 0.975, 0.909375, 0.725, 0.421875, 0.0"

def probe(p):
    o = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames",
        "-show_entries", "stream=width,height,nb_read_frames,r_frame_rate", "-of", "json", p]))["streams"][0]
    a, b = o["r_frame_rate"].split("/")
    return int(o["width"]), int(o["height"]), int(o["nb_read_frames"]), round(int(a) / int(b))

def doelmaat(w, h):  # binnen 1024x576 (of 576x1024), veelvoud van 32, verhouding behouden
    bw, bh = (1024, 576) if w >= h else (576, 1024)
    f = min(bw / w, bh / h)
    return int(w * f) // 32 * 32, int(h * f) // 32 * 32

def graaf(clip, W, H, n, fps, seed, naam):
    return {
        "1": {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": "ltx-2.5-22b-distilled-Q4_K_M.gguf"}},
        "5": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["1", 0], "lora_name": "ltx-2.5-22b-ic-lora-refine-details-1.0.safetensors", "strength_model": 1.0}},
        "6": {"class_type": "GetICLoRAParameters", "inputs": {"iclora_model": ["5", 0]}},
        "2": {"class_type": "CLIPLoaderMultiGPU", "inputs": {"clip_name": "gemma4-12b-with-proj-ltx-2.5-fp8-scaled.safetensors", "type": "ltxv", "device": "cuda:0"}},
        "3": {"class_type": "VAELoaderKJ", "inputs": {"vae_name": "ltx-2.5-video-vae-conv-bf16.safetensors", "device": "main_device", "weight_dtype": "bf16"}},
        "4": {"class_type": "VAELoaderKJ", "inputs": {"vae_name": "ltx-2.5-audio-vae-bf16.safetensors", "device": "main_device", "weight_dtype": "bf16"}},
        "10": {"class_type": "LoadVideo", "inputs": {"file": clip}},
        "11": {"class_type": "GetVideoComponents", "inputs": {"video": ["10", 0]}},
        "12": {"class_type": "ImageScale", "inputs": {"image": ["11", 0], "upscale_method": "lanczos", "width": W, "height": H, "crop": "center"}},
        "20": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": POS}},
        "21": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": NEG}},
        "22": {"class_type": "LTXVConditioning", "inputs": {"positive": ["20", 0], "negative": ["21", 0], "frame_rate": fps}},
        "30": {"class_type": "EmptyLTXVLatentVideo", "inputs": {"width": W, "height": H, "length": n, "batch_size": 1}},
        "31": {"class_type": "LTXVAddGuide", "inputs": {"positive": ["22", 0], "negative": ["22", 1], "vae": ["3", 0], "latent": ["30", 0],
               "image": ["12", 0], "frame_idx": 0, "strength": 1.0, "iclora_parameters": ["6", 0]}},
        "32": {"class_type": "LTXVEmptyLatentAudio", "inputs": {"frames_number": n, "frame_rate": fps, "batch_size": 1, "audio_vae": ["4", 0]}},
        "33": {"class_type": "LTXVConcatAVLatent", "inputs": {"video_latent": ["31", 2], "audio_latent": ["32", 0]}},
        "40": {"class_type": "RandomNoise", "inputs": {"noise_seed": seed}},
        "41": {"class_type": "CFGGuider", "inputs": {"model": ["5", 0], "positive": ["31", 0], "negative": ["31", 1], "cfg": 1.0}},
        "42": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "euler"}},
        "43": {"class_type": "ManualSigmas", "inputs": {"sigmas": S8}},
        "44": {"class_type": "SamplerCustomAdvanced", "inputs": {"noise": ["40", 0], "guider": ["41", 0], "sampler": ["42", 0], "sigmas": ["43", 0], "latent_image": ["33", 0]}},
        "45": {"class_type": "LTXVSeparateAVLatent", "inputs": {"av_latent": ["44", 0]}},
        "46": {"class_type": "LTXVCropGuides", "inputs": {"positive": ["31", 0], "negative": ["31", 1], "latent": ["45", 0]}},
        "50": {"class_type": "VAEDecodeTiled", "inputs": {"vae": ["3", 0], "samples": ["46", 2], "tile_size": 512, "overlap": 64, "temporal_size": 4096, "temporal_overlap": 8}},
        "60": {"class_type": "VHS_VideoCombine", "inputs": {"images": ["50", 0], "frame_rate": fps, "loop_count": 0,
               "filename_prefix": f"video/{naam}-verfijnd", "format": "video/h264-mp4", "pix_fmt": "yuv420p", "crf": 15,
               "save_metadata": True, "trim_to_audio": False, "pingpong": False, "save_output": True}},
    }

def vraag(pad, data=None):
    req = urllib.request.Request(API + pad, data=json.dumps(data).encode() if data else None, headers={"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=60))

def main():
    p = argparse.ArgumentParser(); p.add_argument("clip"); p.add_argument("--naam"); p.add_argument("--seed", type=int, default=42)
    p.add_argument("--alleen-json"); a = p.parse_args()
    bron = os.path.abspath(a.clip); w, h, n, fps = probe(bron)
    n = (n - 1) // 8 * 8 + 1; W, H = doelmaat(w, h)
    naam_in = "verfijn-" + os.path.basename(bron)
    shutil.copy2(bron, os.path.join(INPUT, naam_in))
    naam = a.naam or os.path.splitext(os.path.basename(bron))[0]
    g = graaf(naam_in, W, H, n, fps, a.seed, naam)
    if a.alleen_json: json.dump(g, open(a.alleen_json, "w"), indent=1); print("json:", a.alleen_json); return
    print(f"verfijn: {os.path.basename(bron)} {w}x{h} → {W}x{H}, {n} beelden @ {fps} fps", flush=True)
    t0 = time.time()
    try: pid = vraag("/prompt", {"prompt": g, "client_id": str(uuid.uuid4())})["prompt_id"]
    except urllib.error.HTTPError as e: sys.exit(f"WEIGERT: {e.read().decode()[:2500]}")
    while True:
        time.sleep(3); h_ = vraag(f"/history/{pid}").get(pid)
        if h_ and (h_.get("outputs") or h_.get("status", {}).get("status_str") == "error" or h_.get("status", {}).get("completed")): break
    st = h_.get("status", {})
    if st.get("status_str") != "success":
        for m in st.get("messages", []):
            if m[0] == "execution_error": sys.exit(f"FOUT {m[1].get('node_type')}: {m[1].get('exception_message')}"[:2500])
        sys.exit(f"mislukt: {st}")
    for uit in h_["outputs"].values():
        for v in uit.get("gifs", []) + uit.get("videos", []):
            print(f"KLAAR in {time.time() - t0:.0f} s: {os.path.join(OUTPUT, v.get('subfolder', ''), v['filename'])}", flush=True)

if __name__ == "__main__":
    main()
