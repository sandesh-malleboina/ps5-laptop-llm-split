#!/bin/bash
# Start llama-server on the PS5 with the laptop's graphics chip as RPC worker, test it, report facts.
#   split-test.sh CTX [KEEP=0|1] [extra llama-server flags...]
# Environment: GUARD_MIB = stop if the PS5's graphics memory in use goes above this (default 6600)
#              PORT (default 8080), LOG (default ~/local-ai/bench/server-<ctx>.log)
# KEEP=1 leaves the server running when the test is done (its pid is written to ~/local-ai/bench/server.pid).
CTX=${1:?context size}; KEEP=${2:-0}; shift 2 2>/dev/null
B=/var/home/ps5/local-ai; PORT=${PORT:-8080}; GUARD_MIB=${GUARD_MIB:-6600}
L=${LOG:-$B/bench/server-$CTX.log}; RPC=169.254.1.2:50052
gtt() { echo $(( $(cat /sys/class/drm/card*/device/mem_info_gtt_used | head -n1) / 1048576 )); }
lap() { timeout 8 ssh -o BatchMode=yes laptoplinux 'for c in /sys/class/drm/card*/device; do grep -q 0x731f $c/device 2>/dev/null && echo $(( $(cat $c/mem_info_vram_used) / 1048576 )); done' 2>/dev/null | head -n1; }
cd $B/tools/llama-vulkan || exit 1
echo "PS5 graphics memory before: $(gtt) MiB; laptop RX 5600M before: $(lap) MiB; $(date '+%H:%M:%S')"
LD_LIBRARY_PATH=. setsid ./llama-server -m ../../models/Qwen3.8-27B-UD-IQ3_XXS.gguf --rpc $RPC -c $CTX -np 1 \
  -fa on -ctk q8_0 -ctv q8_0 --no-host --cache-ram 0 --ctx-checkpoints 4 -lv 4 --host 127.0.0.1 --port $PORT "$@" > "$L" 2>&1 &
PID=$!; echo $PID > $B/bench/server.pid
[ "$KEEP" = 1 ] || trap 'kill $PID 2>/dev/null; wait $PID 2>/dev/null; rm -f $B/bench/server.pid' EXIT
ok=0; peak=0; t0=$(date +%s)
for i in $(seq 1 2400); do
  g=$(gtt); [ $g -gt $peak ] && peak=$g
  if [ $g -gt $GUARD_MIB ]; then echo "GUARD: PS5 graphics memory at $g MiB (limit $GUARD_MIB), stopping the server"; kill $PID; KEEP=0; break; fi
  kill -0 $PID 2>/dev/null || { echo "SERVER EXITED during load"; KEEP=0; break; }
  if [ $((i % 4)) = 0 ] && curl -s -m 2 http://127.0.0.1:$PORT/health 2>/dev/null | grep -q '"ok"'; then echo "ready after $(( $(date +%s) - t0 )) s"; ok=1; break; fi
  sleep 0.5
done
echo "PS5 graphics memory: peak during load $peak MiB, now $(gtt) MiB; laptop RX 5600M now: $(lap) MiB"; free -m | sed -n 2p
ask() { # $1 = label, $2 = json body
  curl -s -m 900 http://127.0.0.1:$PORT/completion -H 'Content-Type: application/json' -d "$2" | python3 -I -c '
import sys, json
d = json.load(sys.stdin); t = d.get("timings", {})
print("--- '"$1"'"); print(d.get("content", d) if not isinstance(d.get("content"), str) else d["content"][:1500])
print("    [reading %.1f tokens/s over %s tokens | writing %.2f tokens/s over %s tokens]" % (t.get("prompt_per_second", 0), t.get("prompt_n"), t.get("predicted_per_second", 0), t.get("predicted_n")))'
}
if [ $ok = 1 ]; then
  ask "code completion (correctness)" '{"prompt":"# Python\ndef is_prime(n):\n    \"\"\"Return True if n is a prime number.\"\"\"\n","n_predict":64,"temperature":0,"cache_prompt":false}'
  ask "longer writing (speed)" '{"prompt":"Write a Python function merge_intervals(intervals) that merges overlapping intervals, with a short docstring and three assert-based tests.\n\n```python\n","n_predict":220,"temperature":0,"cache_prompt":false}'
  echo "PS5 graphics memory after generation: $(gtt) MiB; laptop: $(lap) MiB"
fi
echo "=== log facts ($L)"
grep -v 'unused tensor' "$L" | grep -E 'common_params_fit_impl:   - |successfully fit|failed to fit|offloaded|memory breakdown|common_memory_breakdown_print: \|   - |n_ctx  |device lost|Not enough|ErrorOutOf|error:|failed' | sed -E 's/^[0-9.]+ [A-Z] //' | cut -c1-190 | tail -n 22
[ "$KEEP" = 1 ] && echo "server left running, pid $PID, port $PORT"
