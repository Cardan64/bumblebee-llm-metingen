#!/usr/bin/env python3
"""video-film.py — maakt van één foto en een paar scèneregels een langere video (TikTok/YouTube) — 20-12-2026.

Werkwijze (officiële LTX-2.5-uitleg 'extend', ltx.io): scène 1 = beeld-naar-video vanaf de foto; elke volgende
scène wordt gestuurd door de laatste 17 beelden van de vorige (LTXVAddGuide, frame 0), zodat beweging en beeld
doorlopen. Die 17 overlapbeelden worden er bij het plakken weer afgeknipt. Een regel die met 'KNIP:' begint, is
een nieuw shot vanaf de foto (harde overgang; minder verloop over lange films). Optioneel per scène Refine-Details
(IC-LoRA, scherper). Het eind: ffmpeg plakt alles, schaalt naar 1080x1920 (TikTok) of 1920x1080 (YouTube).

Vereist videomodus 'hermes' (scripts/video-modus.sh hermes). Hermes blijft werken op hulp.

  video-film.py foto.jpg scenes.txt [--formaat tiktok|youtube] [--sec 5] [--verfijn] [--seed N] [--naam X]

scenes.txt: één scène per regel, Engels werkt het best (leeg/# = overslaan). Voorbeeld:
  The dog looks up and slowly wags its tail, camera slowly pushes in.
  The dog turns its head toward the camera and tilts it curiously.
  KNIP: Close-up of the dog's face, ears moving in the wind, shallow depth of field.
"""
import argparse, importlib.util, json, os, shutil, subprocess, sys, time, uuid
import urllib.error, urllib.request

HIER = os.path.dirname(os.path.abspath(__file__))
INPUT = "/mnt/nvme/comfyui/input"; OUTPUT = "/mnt/nvme/comfyui/output"
OVERLAP = 17                                    # beelden (8n+1) die de volgende scène sturen
FORMATEN = {"tiktok": (576, 1024, 1080, 1920), "youtube": (1024, 576, 1920, 1080)}
MAXMAAT = {"tiktok": (720, 1280), "youtube": (1280, 720)}   # SeedVR2 naar 720p, daarna lanczos: bijna gelijk aan 1080p, 2,4× sneller (test 20-12)

def laad(naam, bestand):
    spec = importlib.util.spec_from_file_location(naam, os.path.join(HIER, bestand))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

vm = laad("video_maak", "video-maak.py")
vv = laad("video_verfijn", "video-verfijn.py")
vaf = laad("video_afwerken", "video-afwerken.py")
vr = laad("video_regie", "video-regie.py")


def vervolg_graaf(gids, prompt, w, h, frames, fps, seed):
    """Zoals vm.ltx25_graaf, maar het startbeeld is vervangen door een gids van 17 beelden (vorige scène)."""
    g = vm.ltx25_graaf("leeg.png", prompt, w, h, frames, fps, seed, "cuda:0")
    for k in ("10", "11", "12", "31", "72"):
        g.pop(k)
    g.update({
        "13": {"class_type": "LoadVideo", "inputs": {"file": gids}},
        "14": {"class_type": "GetVideoComponents", "inputs": {"video": ["13", 0]}},
        "15": {"class_type": "ImageScale", "inputs": {"image": ["14", 0], "upscale_method": "lanczos", "width": w, "height": h, "crop": "center"}},
        "16": {"class_type": "LTXVPreprocess", "inputs": {"image": ["15", 0], "img_compression": 18}},
        # fase 1 (halve resolutie): gids vooraan, daarna eraf knippen
        "31": {"class_type": "LTXVAddGuide", "inputs": {"positive": ["22", 0], "negative": ["22", 1], "vae": ["3", 0],
               "latent": ["30", 0], "image": ["16", 0], "frame_idx": 0, "strength": 1.0}},
        "46": {"class_type": "LTXVCropGuides", "inputs": {"positive": ["31", 0], "negative": ["31", 1], "latent": ["45", 0]}},
        # fase 2 (volle resolutie): zelfde gids opnieuw
        "72": {"class_type": "LTXVAddGuide", "inputs": {"positive": ["46", 0], "negative": ["46", 1], "vae": ["3", 0],
               "latent": ["71", 0], "image": ["16", 0], "frame_idx": 0, "strength": 1.0}},
        "78": {"class_type": "LTXVDualCFGGuider", "inputs": {"model": ["1", 0], "positive": ["72", 0], "negative": ["72", 1],
               "video_cfg": 1.0, "audio_cfg": 1.0}},
        "79": {"class_type": "LTXVCropGuides", "inputs": {"positive": ["72", 0], "negative": ["72", 1], "latent": ["77", 0]}},
    })
    g["33"]["inputs"]["video_latent"] = ["31", 2]
    g["41"]["inputs"]["positive"] = ["31", 0]; g["41"]["inputs"]["negative"] = ["31", 1]
    g["71"]["inputs"]["samples"] = ["46", 2]
    g["73"]["inputs"]["video_latent"] = ["72", 2]
    g["76"]["inputs"]["guider"] = ["78", 0]
    g["50"]["inputs"]["samples"] = ["79", 2]
    return g


def draai(g, prefix, fps, audio=True):
    """Workflow naar ComfyUI, wachten, pad van de mp4 teruggeven."""
    extra = g.pop("52", None)
    g["60"] = {"class_type": "VHS_VideoCombine", "inputs": {"images": ["50", 0], "frame_rate": fps, "loop_count": 0,
               "filename_prefix": prefix, "format": "video/h264-mp4", "pix_fmt": "yuv420p", "crf": 15,
               "save_metadata": True, "trim_to_audio": False, "pingpong": False, "save_output": True,
               **(extra if (audio and extra) else {})}}
    try:
        pid = vm.vraag("/prompt", {"prompt": g, "client_id": str(uuid.uuid4())})["prompt_id"]
    except urllib.error.HTTPError as e:
        sys.exit(f"ComfyUI weigert de workflow:\n{e.read().decode()[:3000]}")
    except urllib.error.URLError:
        sys.exit("ComfyUI niet bereikbaar. Eerst: scripts/video-modus.sh hermes")
    while True:
        time.sleep(3)
        h_ = vm.vraag(f"/history/{pid}").get(pid)
        if h_ and (h_.get("outputs") or h_.get("status", {}).get("status_str") == "error" or h_.get("status", {}).get("completed")):
            break
    st = h_.get("status", {})
    if st.get("status_str") != "success":
        for m in st.get("messages", []):
            if m[0] == "execution_error":
                sys.exit(f"FOUT in node {m[1].get('node_type')}: {m[1].get('exception_message')}"[:3000])
        sys.exit(f"mislukt: {st}")
    paden = [os.path.join(OUTPUT, v.get("subfolder", ""), v["filename"])
             for uit in h_["outputs"].values() for v in uit.get("gifs", []) + uit.get("videos", [])]
    if not paden:
        sys.exit("geen uitvoer gevonden")
    for pad in paden:  # VHS schrijft met geluid een extra '-audio.mp4'; die heeft voorrang
        a_ = pad[:-4] + "-audio.mp4"
        if pad.endswith("-audio.mp4") or os.path.exists(a_):
            return pad if pad.endswith("-audio.mp4") else a_
    return paden[0]


def vrijgeven():
    """ComfyUI laat alle modellen los (VRAM). Nodig tussen LTX en SeedVR2: test 20-12 liep anders OOM in scène 2."""
    try:
        urllib.request.urlopen(urllib.request.Request(vm.API + "/free", json.dumps({"unload_models": True, "free_memory": True}).encode(),
                                                      {"Content-Type": "application/json"}), timeout=60).read()
        time.sleep(2)
    except Exception:
        pass


def ff(*args):
    subprocess.run(["taskset", "-c", "0-3", "nice", "-n", "10", "ffmpeg", "-v", "error", "-y", "-threads", "4", "-filter_threads", "2", *args[:-1], "-threads", "4", args[-1]], check=True)  # 4 CPU-kernen (taskset): CPU haalde anders 94–100 °C


def heeft_audio(p):
    return bool(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
                                "-of", "csv=p=0", p], capture_output=True, text=True).stdout.strip())


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("foto"); p.add_argument("scenes", nargs="?", help="scènebestand; of gebruik --idee")
    p.add_argument("--idee", help="idee in het Nederlands; video-regie.py schrijft dan zelf de scènes (lokaal)")
    p.add_argument("--duur", type=float, default=20, help="gewenste lengte in seconden bij --idee (standaard 20)")
    p.add_argument("--max-door", type=int, default=2,
                   help="na zoveel vervolgscènes op rij start de volgende weer vanaf de foto (anker tegen verloop; 0 = nooit)")
    p.add_argument("--geen-uitsnede", action="store_true", help="geen slimme uitsnede rond het onderwerp")
    p.add_argument("--geen-vloeiend", action="store_true", help="geen FILM-tussenbeelden (24 i.p.v. 48 fps)")
    p.add_argument("--max", action="store_true", help="SeedVR2-opschaling per scène naar 720p (veel scherper; ±7 min extra per scène)")
    p.add_argument("--formaat", choices=list(FORMATEN), default="tiktok")
    p.add_argument("--sec", type=float, default=5.0, help="lengte per scène (incl. overlap), standaard 5")
    p.add_argument("--fps", type=int, default=24)
    p.add_argument("--verfijn", action="store_true", help="Refine-Details per scène (±2× zo lang, scherper)")
    p.add_argument("--geen-geluid", action="store_true")
    p.add_argument("--seed", type=int, default=None)
    p.add_argument("--naam", default=None)
    a = p.parse_args()

    bron = os.path.abspath(a.foto)
    w, h, W, H = FORMATEN[a.formaat]
    # slimme uitsnede: past de foto niet bij het formaat (bijv. liggende foto → staande TikTok), dan rond het onderwerp
    w0, h0 = vm.afmeting(bron)
    if abs((w0 / h0) / (w / h) - 1) > 0.25 and not a.geen_uitsnede:
        liggend = w0 / h0 > w / h
        pos = vr.focus(bron, "horizontal" if liggend else "vertical") / 100
        if liggend:
            cw, ch = int(h0 * w / h) // 2 * 2, h0 // 2 * 2
            x, y = int(min(max(pos * w0 - cw / 2, 0), w0 - cw)), 0
        else:
            cw, ch = w0 // 2 * 2, int(w0 * h / w) // 2 * 2
            x, y = 0, int(min(max(pos * h0 - ch / 2, 0), h0 - ch))
        uitsnede = os.path.join(INPUT, f"film-{os.getpid()}-{os.path.splitext(os.path.basename(bron))[0]}.jpg")
        ff("-i", bron, "-vf", f"crop={cw}:{ch}:{x}:{y}", "-q:v", "2", uitsnede)
        print(f"uitsnede rond onderwerp ({pos:.0%}): {w0}x{h0} → {cw}x{ch}", flush=True)
        bron = uitsnede
    if not a.scenes:
        if not a.idee:
            sys.exit("geef een scènebestand of --idee \"...\"")
        a.scenes = f"/tmp/film-scenes-{os.getpid()}.txt"
        stijl = "vertical TikTok" if a.formaat == "tiktok" else "horizontal YouTube"
        subprocess.run([sys.executable, "-I", os.path.join(HIER, "video-regie.py"), bron, a.idee, "--duur", str(a.duur),
                        "--sec", str(a.sec), "--stijl", stijl, "--uit", a.scenes], check=True)
    scenes = [r.strip() for r in open(a.scenes, encoding="utf-8") if r.strip() and not r.lstrip().startswith("#")]
    if not scenes:
        sys.exit("geen scènes in " + a.scenes)
    foto = os.path.basename(bron)
    if os.path.dirname(bron) != INPUT:
        shutil.copy2(bron, os.path.join(INPUT, foto))
    frames = int(round(a.sec * a.fps / 8)) * 8 + 1
    seed = a.seed if a.seed is not None else int.from_bytes(os.urandom(5), "big")
    naam = a.naam or f"film-{os.path.splitext(foto)[0]}-{time.strftime('%m%d-%H%M')}"
    werk = os.path.join(OUTPUT, "film", naam); os.makedirs(werk, exist_ok=True)
    shutil.copy2(a.scenes, os.path.join(werk, "scenes.txt"))
    vloeiend = not a.geen_vloeiend
    uit_fps = a.fps * 2 if vloeiend else a.fps
    print(f"film '{naam}': {len(scenes)} scènes × {frames} beelden, {w}x{h} → {W}x{H}, seed {seed}"
          f"{', verfijnen' if a.verfijn else ''}{', SeedVR2' if a.max else ''}{', 48 fps (FILM)' if vloeiend else ''}", flush=True)

    stukken = []   # (pad_video, pad_audio_bron, begin_beeld)
    t_tot = time.time()
    door = 0   # vervolgscènes op rij
    for i, regel in enumerate(scenes, 1):
        knip = regel.upper().startswith("KNIP:")
        tekst = regel[5:].strip() if knip else regel
        if i > 1 and not knip and a.max_door and door >= a.max_door:
            knip = True   # anker: test 20-12 liet de hond na 3–4 vervolgscènes verlopen (vacht/kop)
        door = 0 if (i == 1 or knip) else door + 1
        t0 = time.time()
        if i == 1 or knip:
            g = vm.ltx25_graaf(foto, tekst, w, h, frames, a.fps, seed + i, "cuda:0")
            begin = 0
        else:
            vorige = stukken[-1][1]
            gids = f"film-{naam}-gids{i}.mp4"
            # laatste 17 beelden van de vorige (ruwe) scène als gids
            n_vorig = vv.probe(vorige)[2]
            ff("-i", vorige, "-vf", f"select=gte(n\\,{n_vorig - OVERLAP})", "-fps_mode", "passthrough", "-an",
               "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", os.path.join(INPUT, gids))
            g = vervolg_graaf(gids, tekst, w, h, frames, a.fps, seed + i)
            begin = OVERLAP
        ruw = draai(g, f"film/{naam}/scene{i:02d}", a.fps)
        print(f"  scène {i}/{len(scenes)} {'(knip) ' if knip else ''}klaar in {time.time() - t0:.0f} s: {os.path.basename(ruw)}", flush=True)
        beeld = ruw
        if a.verfijn:
            t1 = time.time()
            vw, vh, vn, vf = vv.probe(ruw)
            vn = (vn - 1) // 8 * 8 + 1
            VW, VH = vv.doelmaat(vw, vh)
            kopie = f"verfijn-{naam}-scene{i:02d}.mp4"; shutil.copy2(ruw, os.path.join(INPUT, kopie))
            gv = vv.graaf(kopie, VW, VH, vn, vf, 42, "x")
            gv.pop("60")
            beeld = draai(gv, f"film/{naam}/scene{i:02d}-verfijnd", a.fps, audio=False)
            print(f"    verfijnd in {time.time() - t1:.0f} s", flush=True)
        if a.max or vloeiend:
            if a.max:
                vrijgeven()
            t2 = time.time()
            mw, mh = MAXMAAT[a.formaat] if a.max else (w, h)
            beeld = vaf.afwerken(beeld, mw, mh, a.fps, opschalen=a.max, vloeiend=vloeiend,
                                 prefix=f"film/{naam}/scene{i:02d}-af", chunk=25 if a.max else 0)
            print(f"    afgewerkt ({'SeedVR2 ' if a.max else ''}{'FILM' if vloeiend else ''}) in {time.time() - t2:.0f} s", flush=True)
        if a.max:
            vrijgeven()   # SeedVR2 eruit vóór de volgende LTX-scène
        stukken.append((beeld, ruw, begin))

    # plakken: per stuk overlap eraf, schalen naar eindmaat, korte geluidsovergang
    delen = []
    for j, (beeld, ruw, begin) in enumerate(stukken):
        uit = os.path.join(werk, f"deel{j + 1:02d}.mp4")
        b2 = begin * (2 if vloeiend else 1)        # FILM verdubbelt de beelden; overlap dus ook
        vf = (f"select=gte(n\\,{b2}),setpts=N/({uit_fps}*TB),scale={W}:{H}:flags=lanczos,setsar=1,fps={uit_fps}")
        args = ["-i", beeld]
        if not a.geen_geluid and heeft_audio(ruw):
            args += ["-i", ruw, "-filter_complex",
                     f"[0:v]{vf}[v];[1:a]atrim=start={begin / a.fps:.4f},asetpts=PTS-STARTPTS,"
                     f"afade=t=in:d=0.05,areverse,afade=t=in:d=0.08,areverse[a]",
                     "-map", "[v]", "-map", "[a]", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"]
        else:
            args += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-filter_complex", f"[0:v]{vf}[v]",
                     "-map", "[v]", "-map", "1:a", "-shortest", "-c:a", "aac", "-b:a", "192k"]
        ff(*args, "-c:v", "libx264", "-crf", "14", "-preset", "medium", "-pix_fmt", "yuv420p", uit)
        delen.append(uit)
    lijst = os.path.join(werk, "lijst.txt")
    with open(lijst, "w") as f:
        f.writelines(f"file '{d}'\n" for d in delen)
    eind = os.path.join(OUTPUT, "video", f"{naam}-{a.formaat}.mp4")
    ff("-f", "concat", "-safe", "0", "-i", lijst, "-c:v", "libx264", "-crf", "18", "-preset", "slow",
       "-profile:v", "high", "-pix_fmt", "yuv420p", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",  # TikTok/YouTube-norm (test: −48 dB te zacht)
       "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", eind)
    duur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", eind]))
    print(f"KLAAR in {time.time() - t_tot:.0f} s: {eind} ({duur:.1f} s, {W}x{H})", flush=True)


if __name__ == "__main__":
    main()
