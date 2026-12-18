#!/usr/bin/env bash
# modellen-vergelijken-v30.sh — 17-12 (akkoord eigenaar 17-12: "draai de testen opnieuw met de fouten en corrigeer").
# Hertest van eerdere metingen die met fouten zijn gedaan:
#  - llama.cpp twee kaarten: build 17-12 (7b6f97fc, + lokale include-fix) heeft de MoE-kernelfix (#32159, 1 token schreef
#    in de volgende expert) en per-kaart moe-cache (#34911); v29 (15-12) draaide twee kaarten met n-max 2 + q8-KV i.p.v. beste n1/f16.
#  - Strata 0.2.32: v29 mat twee keer q4-lite (profiel noemt die engine); hier de echte hoofd-route (engine 0.1.81, control 0.1.82).
#  - hulp P100: QUASAR Q2_K_XL (K-quants, MTP van 07-12) tegen Ora (oude MTP-kop, acceptatie 0,51–0,61).
# Gebruik: scripts/modellen-vergelijken-v30.sh <config> [voor|zwaar]   (voor = 21 taken, zwaar = 63)
# Noodstop: 3060 > 88 °C, P100 > 86 °C, CPU > 98 °C of RAM vrij < 2 GiB → testserver stoppen.
# llama-swap ligt eruit en start aan het eind weer (trap), tenzij HOUD_UIT=1. Alleen verzonnen testdata.
set -uo pipefail
HIER=$(cd "$(dirname "$0")" && pwd)
C=${1:?config}; MODUS=${2:-}; P=8092; SPID=""; MPID=""; GPID=""; S82=""
UIT=/var/tmp/v30/$C-$(date +%H%M); mkdir -p "$UIT"
S=$HOME/.local/opt/strata/control/bin/strata
S82=$HOME/.local/share/strata/components/control/0.1.82/bin/strata
LS=$HOME/llama-mtp-test/src-2026-12-17/build/bin/llama-server
M=/mnt/nvme/models
SWIFT=$M/swift-heretic/Swift-Qwen4-35B-A3B-Uncensored-Heretic-UD-Q4_K_XL-00001-of-00002.gguf
PLE=$M/qwen4-unsloth-xl/Qwen4-35B-A3B-UD-Q4_K_XL-00002-of-00002.gguf
ORA=$M/qwen4-ora/Qwen4-35B-A3B-Ora-3.5bpw-00001-of-00002.gguf
QUA=$M/qwen4-quasar/Qwen4-35B-A3B-QUASAR-Q2_K_XL-00001-of-00002.gguf
MMP=$M/qwen4/mmproj-Qwen4-35B-A3B-Q8_0.gguf
# hoofd-kandidaten op llama.cpp: 64k, 1 slot (eerlijk naast Strata solo), beste uit v6/v7: f16-KV, MTP
L="--host 127.0.0.1 --port $P --no-slots -fa on -b 2048 -ub 1024 --jinja --reasoning-effort xhigh -c 65536 -ngl 99 --spec-type draft-mtp"
# hulp op P100: exact zoals live (32k, 1 slot, cache-ram 0, vision, MemoryMax 2G)
H="--host 127.0.0.1 --port $P --no-slots -fa on -ctk q8_0 -ctv q8_0 -b 2048 -ub 512 --jinja --parallel 1 --cache-ram 0 -lm mmap -lzm on -c 32768 -ngl 99 --mmproj $MMP --reasoning-effort xhigh"
SCOPE="systemd-run --user --scope -q -p MemoryMax=2G -p MemorySwapMax=0"

temp() { nvidia-smi --query-gpu=temperature.gpu,power.draw,memory.used --format=csv,noheader,nounits |
  awk -F', ' '{printf "%s %d°C %dW %.1fGB  ", (NR==1?"3060":"P100"), $1, $2, $3/1024}'
  echo "| CPU $(sensors 2>/dev/null | awk '/Package/{print $4; exit}') | RAM vrij $(free -m | awk '/Mem:/{printf "%.1f", $7/1024}') GiB"; }
wacht() { # noodstop-bewaking elke 10 s
  while sleep 10; do
    read -r t0 t1 < <(nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader,nounits | tr '\n' ' ')
    cpu=$(sensors 2>/dev/null | awk '/Package/{gsub(/[+°C]/,"",$4); print int($4); exit}'); ram=$(free -m | awk '/Mem:/{print $7}')
    if (( t0 > 88 || t1 > 86 || ${cpu:-0} > 98 || ram < 2048 )); then
      echo "!! $(date +%H:%M:%S) NOODSTOP: 3060 ${t0}°C P100 ${t1}°C CPU ${cpu}°C RAM ${ram} MiB" | tee -a "$UIT/noodstop.log"
      [[ -n "$SPID" ]] && kill "$SPID" 2>/dev/null; pkill -f "llama-server.*--port $P" 2>/dev/null; [[ -n "$S82" ]] && "$S82" launch --stop >/dev/null 2>&1
      pkill -f 'strata --serve' 2>/dev/null; exit 0; fi
  done; }
opruimen() { [[ -n "$GPID" ]] && kill "$GPID" 2>/dev/null; [[ -n "$SPID" ]] && kill "$SPID" 2>/dev/null; sleep 3
  pkill -f "llama-server.*--port $P" 2>/dev/null; pkill -f 'strata --serve' 2>/dev/null
  [[ $C == strata-main* ]] && STRATA_UPDATE_CHECK=0 "$S82" launch --stop >/dev/null 2>&1
  [[ -n "$MPID" ]] && kill "$MPID" 2>/dev/null
  if [[ "${HOUD_UIT:-}" != 1 ]]; then echo ">> $(date +%H:%M) llama-swap weer starten"; systemctl --user start llama-swap.service; fi; }
trap opruimen EXIT

echo ">> $(date +%H:%M) $C: llama-swap stoppen"; systemctl --user stop llama-swap.service; sleep 5
echo "   na stoppen: $(temp)"
( while sleep 60; do echo "   $(date +%H:%M) $(temp)"; done ) > "$UIT/temp.log" & MPID=$!
wacht & GPID=$!

case $C in
  strata-live)   # live hoofd (Swift-Heretic, q4-lite), exact het live profiel
    ( cd /tmp && STRATA_UPDATE_CHECK=0 STRATA_BATCH_MTP=1 exec "$S" serve --profile "$HIER/../llama-swap/strata-swift-heretic-3060-mmap.json" \
        --host 127.0.0.1 --port $P --parallel 2 ) > "$UIT/serve.log" 2>&1 & SPID=$! ;;
  strata-dflash2|strata-dflash2-082)   # live profiel (incl. every4k, 3 workers) met DFlash2-drafter i.p.v. MTP; -082 = control 0.1.82 + engine 0.1.83 (0.2.33: "DFlash2 start nu echt")
    jq --arg l "$UIT/engine.log" --argjson p $P '.drafting="dflash2" | .dflash2={"pack":"/mnt/nvme/dflash2/qwen4-35b-a3b-dflash2.q4_0-selq4.pack","family":"qwen4"} | .log=$l | .port=$p' \
      "$HIER/../llama-swap/strata-swift-heretic-3060-mmap.json" > "$UIT/profiel.json"
    SX=$S; [[ $C == strata-dflash2-082 ]] && SX=$S82
    ( cd /tmp && STRATA_POOL_CORES=1,2,3 STRATA_POOL_SPIN_US=0 STRATA_UPDATE_CHECK=0 STRATA_BATCH_MTP=1 exec "$SX" serve --profile "$UIT/profiel.json" \
        --host 127.0.0.1 --port $P --parallel 2 ) > "$UIT/serve.log" 2>&1 & SPID=$! ;;
  strata-nu)   # live hoofd zoals sinds 18-12: profiel incl. every4k + 3 workers zonder spin (basis voor DFlash2-A/B)
    ( cd /tmp && STRATA_POOL_CORES=1,2,3 STRATA_POOL_SPIN_US=0 STRATA_UPDATE_CHECK=0 STRATA_BATCH_MTP=1 exec "$S" serve --profile "$HIER/../llama-swap/strata-swift-heretic-3060-mmap.json" \
        --host 127.0.0.1 --port $P --parallel 2 ) > "$UIT/serve.log" 2>&1 & SPID=$! ;;
  strata-ram-c3)   # live profiel ZONDER --mmap-experts (experts in RAM, 10-12-stand) + 3 workers zonder spin + every4k (18-12, akkoord eigenaar)
    jq --arg l "$UIT/engine.log" --argjson p $P '(.args,.args_written,.args_derived) |= map(select(. != "--mmap-experts")) | .log=$l | .port=$p' \
      "$HIER/../llama-swap/strata-swift-heretic-3060-mmap.json" > "$UIT/profiel.json"
    ( cd /tmp && STRATA_POOL_CORES=1,2,3 STRATA_POOL_SPIN_US=0 STRATA_UPDATE_CHECK=0 STRATA_BATCH_MTP=1 exec "$S" serve --profile "$UIT/profiel.json" \
        --host 127.0.0.1 --port $P --parallel 2 ) > "$UIT/serve.log" 2>&1 & SPID=$! ;;
  strata-ram-c5|strata-q4o-ram-c3|strata-q4o-ram-c5|strata-swiftg-ram-c3|strata-q4o-mmap-c3|strata-swiftg-mmap-c3|strata-heretic-mmap-c3)   # 18-12 (akkoord eigenaar): RAM-profiel, 5 workers (standaard) vs 3; Qwen4-origineel en gewone Swift in exact hetzelfde profiel
    case $C in
      *q4o*)    PK=/mnt/nvme/packs/qwen4-35b-a3b-ud-q4_k_xl; NT=/mnt/nvme/models/qwen4-35b-a3b/prepared/UD-Q4_K_XL/trunk40.gguf; MN=qwen4-35b-a3b-ud-q4_k_xl ;;
      *swiftg*) PK=/mnt/nvme/packs/swift-gewoon-q4_k_xl; NT=/mnt/nvme/models/swift-gewoon/trunk40.gguf; MN=swift-gewoon-q4_k_xl ;;
      *)        PK=/mnt/nvme/packs/swift-heretic-ud-q4_k_xl; NT=/mnt/nvme/models/swift-heretic/trunk40.gguf; MN=swift-heretic-ud-q4_k_xl ;;
    esac
    jq --arg l "$UIT/engine.log" --argjson p $P --arg pk "$PK" --arg nt "$NT" --arg mn "$MN" --arg ram "$([[ $C == *ram* ]] && echo 1)" '(.args,.args_written,.args_derived) |= (map(select($ram == "" or . != "--mmap-experts"))
        | (index("--pack")) as $a | (index("--native")) as $b | (index("--native-dense-gguf")) as $c
        | (if $a then .[$a+1]=$pk else . end) | (if $b then .[$b+1]=$nt else . end) | (if $c then .[$c+1]=$nt else . end))
        | .tokenizer=($pk+"/tokenizer") | .model_name=$mn | .log=$l | .port=$p' "$HIER/../llama-swap/strata-swift-heretic-3060-mmap.json" > "$UIT/profiel.json"
    if [[ $C == *c3 ]]; then PE="STRATA_POOL_CORES=1,2,3 STRATA_POOL_SPIN_US=0"; else PE=""; fi
    ( cd /tmp && exec env $PE STRATA_UPDATE_CHECK=0 STRATA_BATCH_MTP=1 "$S" serve --profile "$UIT/profiel.json" \
        --host 127.0.0.1 --port $P --parallel 2 ) > "$UIT/serve.log" 2>&1 & SPID=$! ;;
  strata-budget-*)   # 18-12 (akkoord eigenaar "RAM vastpinnen"): live mmap-profiel + --resident-budget-gib N (N GiB hete experts vast in RAM, rest via file-cache) + 3 workers
    N=${C#strata-budget-}
    jq --arg l "$UIT/engine.log" --argjson p $P --arg n "$N" '.args += ["--resident-budget-gib",$n] | .log=$l | .port=$p' \
      "$HIER/../llama-swap/strata-swift-heretic-3060-mmap.json" > "$UIT/profiel.json"
    ( cd /tmp && STRATA_POOL_CORES=1,2,3 STRATA_POOL_SPIN_US=0 STRATA_UPDATE_CHECK=0 STRATA_BATCH_MTP=1 exec "$S" serve --profile "$UIT/profiel.json" \
        --host 127.0.0.1 --port $P --parallel 2 ) > "$UIT/serve.log" 2>&1 & SPID=$! ;;
  strata-spin0)   # live profiel + STRATA_POOL_SPIN_US=0 (Strata #7698: pool-workers spinnen 20 ms, zelfde tok/s met minder CPU)
    ( cd /tmp && STRATA_POOL_SPIN_US=0 STRATA_UPDATE_CHECK=0 STRATA_BATCH_MTP=1 exec "$S" serve --profile "$HIER/../llama-swap/strata-swift-heretic-3060-mmap.json" \
        --host 127.0.0.1 --port $P --parallel 2 ) > "$UIT/serve.log" 2>&1 & SPID=$! ;;
  strata-spin0-c3)   # spin0 + maar 3 CPU-workers (STRATA_POOL_CORES=1,2,3; standaard 5): minder kernen heet, trager?
    ( cd /tmp && STRATA_POOL_CORES=1,2,3 STRATA_POOL_SPIN_US=0 STRATA_UPDATE_CHECK=0 STRATA_BATCH_MTP=1 exec "$S" serve --profile "$HIER/../llama-swap/strata-swift-heretic-3060-mmap.json" \
        --host 127.0.0.1 --port $P --parallel 2 ) > "$UIT/serve.log" 2>&1 & SPID=$! ;;
  strata-nopool)   # live profiel + --no-pool: gemiste experts op de GPU via PCIe i.p.v. CPU-pool (minder CPU-warmte?)
    jq '.args += ["--no-pool"]' "$HIER/../llama-swap/strata-swift-heretic-3060-mmap.json" > "$UIT/profiel.json"
    ( cd /tmp && STRATA_UPDATE_CHECK=0 STRATA_BATCH_MTP=1 exec "$S" serve --profile "$UIT/profiel.json" \
        --host 127.0.0.1 --port $P --parallel 2 ) > "$UIT/serve.log" 2>&1 & SPID=$! ;;
  strata-live-082)   # live profiel (Swift, mmap, batch 2), maar control 0.1.82 → q4-lite-engine 0.1.83
    ( cd /tmp && STRATA_UPDATE_CHECK=0 STRATA_BATCH_MTP=1 exec "$S82" serve --profile "$HIER/../llama-swap/strata-swift-heretic-3060-mmap.json" \
        --host 127.0.0.1 --port $P --parallel 2 ) > "$UIT/serve.log" 2>&1 & SPID=$! ;;
  strata-swift-gewoon)   # gewone Swift-Qwen4 (ukisai Q4_K_XL, niet uncensored) in exact het live profiel
    jq '(.args|index("--pack")) as $a | (.args|index("--native")) as $b | (.args|index("--native-dense-gguf")) as $c
        | .args[$a+1]="/mnt/nvme/packs/swift-gewoon-q4_k_xl" | .args[$b+1]="/mnt/nvme/models/swift-gewoon/trunk40.gguf"
        | .args[$c+1]="/mnt/nvme/models/swift-gewoon/trunk40.gguf" | .tokenizer="/mnt/nvme/packs/swift-gewoon-q4_k_xl/tokenizer"
        | .model_name="swift-gewoon-q4_k_xl"' "$HIER/../llama-swap/strata-swift-heretic-3060-mmap.json" > "$UIT/profiel.json"
    ( cd /tmp && STRATA_UPDATE_CHECK=0 STRATA_BATCH_MTP=1 exec "$S" serve --profile "$UIT/profiel.json" \
        --host 127.0.0.1 --port $P --parallel 2 ) > "$UIT/serve.log" 2>&1 & SPID=$! ;;
  strata-heretic-lora)   # live Swift-Heretic met meertalige-fix-LoRA in output.weight verwerkt, exact het live profiel
    jq '(.args|index("--pack")) as $a | (.args|index("--native")) as $b | (.args|index("--native-dense-gguf")) as $c
        | .args[$a+1]="/mnt/nvme/packs/swift-heretic-lora" | .args[$b+1]="/mnt/nvme/models/swift-heretic-lora/trunk40.gguf"
        | .args[$c+1]="/mnt/nvme/models/swift-heretic-lora/trunk40.gguf" | .tokenizer="/mnt/nvme/packs/swift-heretic-lora/tokenizer"
        | .model_name="swift-heretic-lora"' "$HIER/../llama-swap/strata-swift-heretic-3060-mmap.json" > "$UIT/profiel.json"
    ( cd /tmp && STRATA_UPDATE_CHECK=0 STRATA_BATCH_MTP=1 exec "$S" serve --profile "$UIT/profiel.json" \
        --host 127.0.0.1 --port $P --parallel 2 ) > "$UIT/serve.log" 2>&1 & SPID=$! ;;
  strata-main)   # Strata 0.2.32 hoofd-route (engine 0.1.81), officiële unsloth UD-Q4_K_XL, 64k, MTP-sidecar (1 verzoek tegelijk)
    ( cd /tmp && STRATA_UPDATE_CHECK=0 exec "$S82" launch --family qwen4-35b-a3b --model ud-q4_k_xl --context 64k --vision off \
        --parallel 1 --tune skip --access local --port $P --no-tui --yes ) > "$UIT/serve.log" 2>&1 ;;
  lcpp-beide-n1|lcpp-beide-n2|lcpp-beide-n1-q8)   # laagsplitsing 45/55 (v18c oude build 54,7/51,2/67; v29 15-12: 50,5/45,2/81,1 met n2+q8)
    N=1; [[ $C == *n2* ]] && N=2; KV="-ctk f16 -ctv f16"; [[ $C == *q8 ]] && KV="-ctk q8_0 -ctv q8_0"
    $LS -m $SWIFT --ple $PLE $L $KV --parallel 1 --spec-draft-n-max $N -ts 0.45,0.55 > "$UIT/serve.log" 2>&1 & SPID=$! ;;
  lcpp-exps27)   # attention/KV/MTP op 3060, experts laag 0–26 op P100 (v18c oude build 63,5/59,3/76,4 = beste duo)
    $LS -m $SWIFT --ple $PLE $L -ctk q8_0 -ctv q8_0 -c 32768 --parallel 1 --spec-draft-n-max 1 -ts 1,0 \
      -ot 'blk\.([0-9]|1[0-9]|2[0-6])\.ffn_.*_exps=CUDA1' > "$UIT/serve.log" 2>&1 & SPID=$! ;;
  lcpp-tensor)   # -sm tensor (07-12 oude build 50,9); regressie #34943 omzeild met LLAMA_SHARE_COMPUTE_BUFFERS=0
    LLAMA_SHARE_COMPUTE_BUFFERS=0 $LS -m $SWIFT --ple $PLE $L -ctk q8_0 -ctv q8_0 --parallel 1 --spec-draft-n-max 1 -sm tensor -ts 0.42,0.58 \
      > "$UIT/serve.log" 2>&1 & SPID=$! ;;
  lcpp-q4km)     # ggml-org Q4_K_M (3 delen, ±36 GB incl. n-gram-tabel) + losse MTP-kop Q8, 45/55 (04-12 oude build 65,8 kort)
    $LS -m $M/qwen4/Qwen4-35B-A3B-Q4_K_M-00001-of-00003.gguf -md $M/qwen4/mtp-Qwen4-35B-A3B-Q8_0.gguf $L -ctk f16 -ctv f16 --parallel 1 --spec-draft-n-max 1 -ts 0.45,0.55 \
      > "$UIT/serve.log" 2>&1 & SPID=$! ;;
  lcpp-q4km-oud)   # A/B build-regressie: exact lcpp-q4km maar build 07-12
    $HOME/llama-mtp-test/src-2026-12-07/build/bin/llama-server -m $M/qwen4/Qwen4-35B-A3B-Q4_K_M-00001-of-00003.gguf -md $M/qwen4/mtp-Qwen4-35B-A3B-Q8_0.gguf $L -ctk f16 -ctv f16 --parallel 1 --spec-draft-n-max 1 -ts 0.45,0.55 \
      > "$UIT/serve.log" 2>&1 & SPID=$! ;;
  lcpp-moecache)   # hoofd-alternatief: llama.cpp op alleen de 3060, experts in RAM + MoE-expertcache in VRAM (--moe-cache-fit, missers naar GPU: cpu-share 0)
    CUDA_VISIBLE_DEVICES=0 $LS -m $SWIFT --ple $PLE $L -ctk q8_0 -ctv q8_0 --parallel 2 --kv-unified --spec-draft-n-max 1 --moe-cache-fit \
      > "$UIT/serve.log" 2>&1 & SPID=$! ;;
  lcpp-heretic3)   # Heretic v3 UD-IQ4_XS over beide kaarten, v25-beste (layer 50/50, 2 slots kv-unified, f16-KV, MTP n1), nieuwe build
    $LS -m $M/qwen4-heretic-v3/Qwen4-35B-A3B-Uncensored-Heretic-v3-UD-IQ4_XS-00001-of-00002.gguf $L -ctk f16 -ctv f16 --parallel 2 --kv-unified --spec-draft-n-max 1 -ts 0.5,0.5 \
      > "$UIT/serve.log" 2>&1 & SPID=$! ;;
  ora-lora)      # live hulp + meertalige-fix-LoRA (alleen output-laag, minder Engels/Chinees in NL)
    CUDA_VISIBLE_DEVICES=1 $SCOPE $LS -m $ORA $H --spec-type draft-mtp --spec-draft-n-max 1 --lora /mnt/nvme/models/lora/qwen4-35b-a3b-multilingual-fix.gguf > "$UIT/serve.log" 2>&1 & SPID=$! ;;
  ora-sm60|ora-sm60-18|ora-v110)   # live hulp (+LoRA) op P100-builds: SM_60-FP32-fix (llama.cpp #25593), +18 passende P100-patches, of v1.1.0 + alle 53 (shinbunbun)
    case $C in ora-sm60) B=$HOME/llama-mtp-test/src-2026-12-17-sm60;; ora-sm60-18) B=/mnt/nvme/scratch/p100-check/sm60-18;; *) B=/mnt/nvme/scratch/p100-check/llama-v110;; esac
    CUDA_VISIBLE_DEVICES=1 $SCOPE $B/build/bin/llama-server -m $ORA $H --spec-type draft-mtp --spec-draft-n-max 1 --lora /mnt/nvme/models/lora/qwen4-35b-a3b-multilingual-fix.gguf > "$UIT/serve.log" 2>&1 & SPID=$! ;;
  ora-v110-nomm)   # v1.1.0 + 53 patches zonder mmproj (met mmproj OOM bij 10k-prefill op 16 GB, 17-12)
    B=/mnt/nvme/scratch/p100-check/llama-v110
    CUDA_VISIBLE_DEVICES=1 $SCOPE $B/build/bin/llama-server -m $ORA ${H/--mmproj $MMP/} --spec-type draft-mtp --spec-draft-n-max 1 --lora /mnt/nvme/models/lora/qwen4-35b-a3b-multilingual-fix.gguf > "$UIT/serve.log" 2>&1 & SPID=$! ;;
  lcpp-q4km-v110)  # duo Q4_K_M 45/55 op v1.1.0 + 53 P100-patches (P100 = rem in de pijplijn)
    /mnt/nvme/scratch/p100-check/llama-v110/build/bin/llama-server -m $M/qwen4/Qwen4-35B-A3B-Q4_K_M-00001-of-00003.gguf -md $M/qwen4/mtp-Qwen4-35B-A3B-Q8_0.gguf $L -ctk f16 -ctv f16 --parallel 1 --spec-draft-n-max 1 -ts 0.45,0.55 \
      > "$UIT/serve.log" 2>&1 & SPID=$! ;;
  gsq-k)   # kandidaat-hulp: ISTA GSQ-RCO Q3_K_XXS op live hulp-build (SM_60) + LoRA + mmproj, zelfde instellingen als hulp
    CUDA_VISIBLE_DEVICES=1 $SCOPE $HOME/llama-mtp-test/src-2026-12-17-sm60/build/bin/llama-server -m $M/qwen4-gsq-k/Qwen4-35B-A3B-GSQ-RCO-Q3_K_XXS-00001-of-00002.gguf $H --spec-type draft-mtp --spec-draft-n-max 1 --lora /mnt/nvme/models/lora/qwen4-35b-a3b-multilingual-fix.gguf > "$UIT/serve.log" 2>&1 & SPID=$! ;;
  ora-n1)        # live hulp, nieuwe build
    CUDA_VISIBLE_DEVICES=1 $SCOPE $LS -m $ORA $H --spec-type draft-mtp --spec-draft-n-max 1 > "$UIT/serve.log" 2>&1 & SPID=$! ;;
  quasar-n1|quasar-n2|quasar-n3)   # QUASAR Q2_K_XL, MTP 07-12 ingebouwd
    N=${C#quasar-n}
    CUDA_VISIBLE_DEVICES=1 $SCOPE $LS -m $QUA $H --spec-type draft-mtp --spec-draft-n-max $N > "$UIT/serve.log" 2>&1 & SPID=$! ;;
  *) echo "onbekende config $C"; exit 2 ;;
esac

for _ in $(seq 1 900); do curl -sf 127.0.0.1:$P/v1/models >/dev/null 2>&1 && break
  [[ -n "$SPID" ]] && { kill -0 $SPID 2>/dev/null || break; }; sleep 1; done
if ! curl -sf 127.0.0.1:$P/v1/models >/dev/null 2>&1; then
  echo "   START MISLUKT"; tail -n 20 "$UIT/serve.log" | cut -c1-220 | sed 's/^/   | /'; exit 1; fi
for _ in $(seq 1 600); do curl -sf 127.0.0.1:$P/health 2>/dev/null | grep -q ok && break; sleep 1; done
echo "   geladen: $(temp)"
rg -i "offload|model buffer|CUDA0|CUDA1|error|engine|route" "$UIT/serve.log" 2>/dev/null | tail -6 | cut -c1-200 | sed 's/^/   | /'

echo ">> $(date +%H:%M) snelheid koud (opwarmen)"
mkdir -p "$UIT/koud"; timeout 1500 python3 -u -I "$HIER/strata-snelheid-v16.py" $P $C-koud "$UIT/koud" 2>&1 | tail -n 1 | sed 's/^/   /'
echo ">> $(date +%H:%M) snelheid warm"
timeout 1500 python3 -u -I "$HIER/strata-snelheid-v16.py" $P $C "$UIT" 2>&1 | tail -n 6
echo "   na snelheid: $(temp)"
MODEL=$C timeout 900 python3 -u -I "$HIER/prefill-meten.py" $P $C 2>&1 | tail -n 1 | sed 's/^/   /'
[[ $MODUS == zwaar && -z ${GEEN_NLLEK:-} ]] && { echo ">> $(date +%H:%M) NL-lektest"; timeout 1800 python3 -u -I "$HIER/nl-lek-testen.py" $P $C "$UIT" 2>&1 | tail -n 1 | sed "s/^/   /"; }
rg -o "draft acceptance rate = [0-9.]+|drafts accepted [0-9]+ of [0-9]+" "$UIT/serve.log" ~/.local/state/strata/*.log 2>/dev/null | tail -3 | sed 's/^/   | /'
if [[ -n "$MODUS" ]]; then
  R=1; [[ $MODUS == zwaar ]] && R=3
  echo ">> $(date +%H:%M) zware test (xhigh, $R run)"
  HOST=127.0.0.1 MODEL=$C EFFORT=xhigh timeout 6000 python3 -u -I "$HIER/zwaar-testen.py" $P $C "$UIT" $R > "$UIT/zwaar.txt" 2>&1
  rg "ZWAAR|per taak" "$UIT/zwaar.txt"
  awk -F'[(s,]' '/GOED|FOUT/{n++; t+=$2} END{if(n) printf "   gem. %.1f s per taak (%d taken)\n", t/n, n}' "$UIT/zwaar.txt"
fi
echo "   max temp: $(sort -t' ' -k3 "$UIT/temp.log" | tail -1)"
[[ -s "$UIT/noodstop.log" ]] && cat "$UIT/noodstop.log"
dmesg 2>/dev/null | rg -i "xid|oom" | tail -3
echo ">> uitvoer: $UIT"
