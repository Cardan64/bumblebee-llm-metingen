# Zet een bf16-tekstencoder (safetensors) streaming om naar "scaled fp8" (formaat dat ComfyUI's
# convert_old_quants herkent: <laag>.weight fp8_e4m3fn + <laag>.scale_weight fp32 + sleutel scaled_fp8).
# Alleen 2D-gewichten van de transformerlagen; embeddings, norms en LTX-projecties blijven bf16.
# Laag RAM: leest per tensor via mmap, schrijft direct weg. Metadata (o.a. tokenizer) blijft behouden.
import json, struct, sys, torch
from safetensors import safe_open
src, dst = sys.argv[1], sys.argv[2]
DT = {torch.bfloat16: "BF16", torch.float16: "F16", torch.float32: "F32", torch.float8_e4m3fn: "F8_E4M3", torch.uint8: "U8"}
def quant(name, t):
    return (t.ndim == 2 and name.endswith(".weight") and ".layers." in name
            and "embed" not in name and "norm" not in name and t.numel() >= 65536)
with safe_open(src, "pt") as f:
    meta = f.metadata() or {}
    names = list(f.keys())
    plan = []  # (name, dtype, shape, kind)
    for n in names:
        sl = f.get_slice(n); shape = sl.get_shape(); dt = sl.get_dtype()
        is_q = dt in ("BF16", "F16", "F32") and len(shape) == 2 and n.endswith(".weight") and ".layers." in n \
               and "embed" not in n and "norm" not in n and shape[0] * shape[1] >= 65536
        if is_q:
            plan.append((n, "F8_E4M3", shape, "q"))
            plan.append((n[:-len(".weight")] + ".scale_weight", "F32", [], "s"))
        else:
            plan.append((n, dt, shape, "c"))
    plan.append(("scaled_fp8", "F8_E4M3", [0], "m"))
    size = {"F8_E4M3": 1, "U8": 1, "BF16": 2, "F16": 2, "F32": 4, "I64": 8, "F64": 8, "I32": 4}
    hdr, off = {}, 0
    for n, dt, shape, k in plan:
        nb = size[dt]
        for d in shape: nb *= d
        hdr[n] = {"dtype": dt, "shape": shape, "data_offsets": [off, off + nb]}; off += nb
    if meta: hdr["__metadata__"] = meta
    h = json.dumps(hdr, separators=(",", ":")).encode(); h += b" " * (-len(h) % 8)
    nq = 0
    with open(dst, "wb") as o:
        o.write(struct.pack("<Q", len(h))); o.write(h)
        cache = {}
        for n, dt, shape, k in plan:
            if k == "q":
                t = f.get_tensor(n).float()
                s = (t.abs().max() / 448.0).clamp(min=1e-12)
                q = (t / s).clamp(-448, 448).to(torch.float8_e4m3fn)
                o.write(q.contiguous().view(torch.uint8).numpy().tobytes()); cache["s"] = s; nq += 1
                del t, q
            elif k == "s":
                o.write(struct.pack("<f", float(cache.pop("s"))))
            elif k == "m":
                pass
            else:
                t = f.get_tensor(n)
                o.write(t.contiguous().view(torch.uint8).numpy().tobytes() if t.numel() else b"")
                del t
    assert o.closed
print(f"klaar: {nq} lagen naar fp8, {len(names)} tensors, metadata-sleutels: {list(meta)[:8]}")
