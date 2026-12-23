# ComfyUI voor foto→video op Bumblebee (03-12). Vaste versies; geen ComfyUI-Manager.
# PyTorch cu126: bevat nog sm_60 (P100) naast sm_86 (3060); nieuwere CUDA-builds laten Pascal vallen.
FROM python:3.12-slim-bookworm

ARG COMFY_TAG=v0.47.1
ARG TORCH=2.14.1
ARG GGUF_COMMIT=6ea2651e7df66d7585f6ffee804b20e92fb38b8a
ARG MULTIGPU_COMMIT=37a73feda5804045e4f39d8c640905d62a2169d1
ARG VHS_COMMIT=775ae691ecbab6a6d09a2c186f95d130cf8a10d3
ARG KJ_COMMIT=a3e7a0ed74d89feaad635d11701a1901b74a0654

RUN apt-get update && apt-get install -y --no-install-recommends git ffmpeg libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PYTHONUNBUFFERED=1
RUN pip install torch==${TORCH} torchvision torchaudio --index-url https://download.pytorch.org/whl/cu126

WORKDIR /opt
RUN git clone --depth 1 --branch ${COMFY_TAG} https://github.com/comfyanonymous/ComfyUI.git \
    && pip install -r ComfyUI/requirements.txt

WORKDIR /opt/ComfyUI/custom_nodes
RUN set -e; haal() { git init -q "$1" && git -C "$1" remote add origin "$2" && git -C "$1" fetch -q --depth 1 origin "$3" && git -C "$1" checkout -q FETCH_HEAD; }; \
    haal ComfyUI-GGUF https://github.com/city96/ComfyUI-GGUF.git ${GGUF_COMMIT}; \
    haal ComfyUI-MultiGPU https://github.com/pollockjj/ComfyUI-MultiGPU.git ${MULTIGPU_COMMIT}; \
    haal ComfyUI-VideoHelperSuite https://github.com/Kosinkadink/ComfyUI-VideoHelperSuite.git ${VHS_COMMIT}; \
    haal ComfyUI-KJNodes https://github.com/kijai/ComfyUI-KJNodes.git ${KJ_COMMIT}; \
    for d in */; do [ -f "$d/requirements.txt" ] && pip install -r "$d/requirements.txt"; done; \
    pip uninstall -y opencv-python 2>/dev/null || true; pip install --force-reinstall --no-deps opencv-python-headless

COPY bumblebee_patches /opt/ComfyUI/custom_nodes/bumblebee_patches

# Draait als gebruiker 1000; pas aan als jouw modelmap van een andere gebruiker is.
RUN useradd -u 1000 -m comfy && chown -R comfy /opt/ComfyUI
USER comfy
WORKDIR /opt/ComfyUI
EXPOSE 8188
CMD ["python", "main.py", "--listen", "0.0.0.0", "--port", "8188", "--disable-auto-launch", "--reserve-vram", "1.2"]
