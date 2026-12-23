# elix3r-patch (sha256 1c36aa38…958e) op ComfyUI-GGUF 6ea2651 loader.py; behoudt CRLF; faalt hard als iets niet past.
import sys
p = sys.argv[1]
s = open(p, newline="").read()
a = '"qwen3vl", "gemma3"}'
b = ('"qwen3vl", "gemma3", "gemma4"}\r\nLTXV_BF16_PARAMETERS = {"audio_embeddings_connector.learnable_registers", '
     '"keyframes_abs_pos_embedding", "video_embeddings_connector.learnable_registers"}')
c = "if len(shape) <= 1 and tensor.tensor_type == gguf.GGMLQuantizationType.BF16:"
d = ('if tensor.tensor_type == gguf.GGMLQuantizationType.BF16 and (len(shape) <= 1 or '
     '(arch_str == "ltxv" and tensor_name in LTXV_BF16_PARAMETERS)):')
assert s.count("TXT_ARCH_LIST = {") == 1, "TXT_ARCH_LIST past niet"
assert s.count(c) == 1, "BF16-regel past niet"
i = s.index("TXT_ARCH_LIST = {"); j = s.index(a, i); assert s.index("\n", i) > j, "TXT_ARCH_LIST-regel anders"
s = s[:j] + b + s[j + len(a):]
s = s.replace(c, d)
compile(s, p, "exec")
open(p, "w", newline="").write(s)
print("patch toegepast")
