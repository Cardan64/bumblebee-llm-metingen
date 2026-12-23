#!/usr/bin/env python3
"""video-regie.py — schrijft van één idee (Nederlands) en een foto een scènelijst voor video-film.py — 20-12-2026.
Alles lokaal: hulp-vision (P100) beschrijft de foto één keer; hulp schrijft daarna de scènes in het Engels.
Elke scène krijgt dezelfde onderwerpbeschrijving, zodat LTX het onderwerp in elke scène hetzelfde houdt
(advies LTX: onderwerp per scène gelijk beschrijven, niet telkens anders).
  video-regie.py foto.jpg "idee in het Nederlands" [--duur 20] [--sec 5] [--uit scenes.txt]
"""
import argparse, base64, json, math, os, re, sys, urllib.request

LLM = "http://172.19.0.1:8080/v1/chat/completions"


def vraag(model, berichten, max_tokens=900, temp=0.3):
    body = {"model": model, "temperature": temp, "max_tokens": max_tokens,
            "chat_template_kwargs": {"enable_thinking": False}, "messages": berichten}
    req = urllib.request.Request(LLM, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        uit = json.load(r)["choices"][0]["message"]["content"]
    return re.sub(r"(?s)<think>.*?</think>", "", uit).strip()


def beschrijf(foto):
    mime = "image/png" if foto.lower().endswith(".png") else "image/jpeg"
    b64 = base64.b64encode(open(foto, "rb").read()).decode()
    return vraag("hulp-vision", [{"role": "user", "content": [
        {"type": "text", "text": "Describe the main subject of this photo for a video model, in ONE English sentence of "
         "max 35 words: species/person type, colours, distinctive features (collar, clothes, hair), and the setting and light. "
         "No opinions, no names."},
        {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}]}], max_tokens=120, temp=0.1)


def focus(foto, richting="horizontal"):
    """Waar staat het onderwerp? 0-100 (% van links of van boven); 50 bij twijfel. Voor een slimme uitsnede."""
    mime = "image/png" if foto.lower().endswith(".png") else "image/jpeg"
    b64 = base64.b64encode(open(foto, "rb").read()).decode()
    as_ = "from the LEFT edge" if richting == "horizontal" else "from the TOP edge"
    try:
        uit = vraag("hulp-vision", [{"role": "user", "content": [
            {"type": "text", "text": f"Where is the centre of the main subject's head or face in this photo, as a {richting} "
             f"position in percent {as_} (0-100)? Answer with only the number."},
            {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}]}], max_tokens=8, temp=0.0)
        return max(0, min(100, float(re.findall(r"\d+(?:\.\d+)?", uit)[0])))
    except Exception:
        return 50.0


SYSTEEM = """You are a video director writing shot prompts for the LTX-2.5 image-to-video model.
Write exactly {n} shots for a {stijl} video of about {duur} seconds total, each shot about {sec} seconds.
Rules:
- Shot 1 starts from the given photo. Each next shot CONTINUES from the end of the previous one, unless it starts with
  "KNIP:" which means a hard cut to a new camera angle of the same subject. Use KNIP for shot 4, 7, 10, ... (every
  third shot after the first two), never for shot 1; a KNIP shot restarts from the original photo pose.
- Every shot repeats this exact subject description: "{onderwerp}"
- Per shot, one flowing paragraph of 40-70 words, present tense: the action (one clear movement), camera movement,
  lighting, and what is heard (natural sounds, no music, no speech unless asked).
- Realistic, physically plausible motion; no text, logos or subtitles on screen.
- Output ONLY the shots, one per line, no numbering, no quotes, no blank lines."""


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("foto"); p.add_argument("idee")
    p.add_argument("--duur", type=float, default=20); p.add_argument("--sec", type=float, default=5)
    p.add_argument("--stijl", default="vertical TikTok")
    p.add_argument("--uit", default=None)
    a = p.parse_args()
    netto = a.sec - 17 / 24                      # vervolgscènes leveren ±4,3 s nieuw beeld
    n = max(1, 1 + math.ceil(max(0, a.duur - a.sec) / netto))
    onderwerp = beschrijf(a.foto).strip().strip('"')
    print(f"# onderwerp: {onderwerp}", file=sys.stderr)
    tekst = vraag("hoofd", [
        {"role": "system", "content": SYSTEEM.format(n=n, stijl=a.stijl, duur=int(a.duur), sec=a.sec, onderwerp=onderwerp)},
        {"role": "user", "content": f"Idea (Dutch): {a.idee}"}])
    regels = [r.strip().lstrip("-•0123456789. )").strip() for r in tekst.splitlines() if r.strip()]
    regels = [r for r in regels if len(r) > 20][:n]
    if regels and regels[0].upper().startswith("KNIP:"):
        regels[0] = regels[0][5:].strip()
    uit = "\n".join([f"# idee: {a.idee}", f"# onderwerp: {onderwerp}"] + regels) + "\n"
    if a.uit:
        open(a.uit, "w", encoding="utf-8").write(uit)
        print(f"{len(regels)} scènes → {a.uit}", file=sys.stderr)
    else:
        print(uit)


if __name__ == "__main__":
    main()
