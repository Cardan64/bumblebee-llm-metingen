# Bumblebee-aanpassing (03-12): PyTorch 2.14 vervangt sommige CUDA-bewerkingen door Triton-kernels.
# Triton draait niet op de P100 (sm_60) en wil een C-compiler in de container → zet die vervangingen uit.
# Terug naar gewone PyTorch-kernels; geen merkbaar snelheidsverschil (het gaat om kleine bewerkingen).
try:
    import torch._native.registry as _r
    from torch._native import triton_utils as _tu
    _r.deregister_op_overrides(disable_dsl_names=_tu._TRITON_DSL_NAME)
    print("[bumblebee_patches] Triton-vervangingen in torch._native uitgezet")
except Exception as e:  # oudere/nieuwere torch zonder deze module
    print(f"[bumblebee_patches] niet toegepast: {e}")
NODE_CLASS_MAPPINGS = {}
