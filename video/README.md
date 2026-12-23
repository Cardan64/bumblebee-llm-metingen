# Local video on an RTX 3060 12 GB: setup and scripts

Image-to-video, text-to-video and multi-scene films with LTX-2.5 in ComfyUI, while a language model keeps running on
the second card. Results: [`rapporten/rapport-video-ltx-2026-12-23.md`](../rapporten/rapport-video-ltx-2026-12-23.md) (Dutch).
Comments and messages in the code are Dutch. Shared as reference, not as a turnkey tool.

| File | What it does |
|---|---|
| `docker/Dockerfile` | ComfyUI v0.47.1, torch 2.14.1+cu126, custom nodes pinned to commits |
| `docker/Dockerfile.ltx25`, `patch_gguf_loader.py` | adds the LTX-2.5 / Gemma 4 patch (by elix3r) to ComfyUI-GGUF |
| `docker/bumblebee_patches/` | turns off torch's Triton overrides, which fail on Pascal (sm_60) |
| `docker/naar_fp8_scaled.py` | converts a bf16 text encoder to scaled fp8 with little RAM |
| `docker/compose.yaml` | runs on one GPU, 22 GB memory limit, port on localhost only |
| `video-maak.py` | one clip from a photo or text (`--versie 25` for LTX-2.5), end frame, effect LoRAs |
| `video-film.py` | chains scenes: the last 17 frames guide the next scene |
| `video-regie.py` | a local vision model describes the photo, a local LLM writes the scenes |
| `video-afwerken.py` | SeedVR2 upscaling and FILM interpolation |
| `video-verfijn.py` | Refine-Details LoRA |

Before use: put your GPU UUID in `compose.yaml` (`nvidia-smi -L`) and change the `/mnt/nvme/comfyui` paths. In
`video-regie.py`, set your own OpenAI-compatible endpoint; it expects models named `hulp` and `hulp-vision`.
`video-modus.sh`, mentioned in some messages, is our own switch script and is not included: it stops the main language
model to free the RTX 3060, then starts this container.

Model weights are not included. Each has its own licence, and some Lightricks LoRAs require accepting terms on Hugging Face.
