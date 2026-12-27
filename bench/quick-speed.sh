#!/usr/bin/env bash
# quick-speed.sh LABEL - the same four measurements every time, against the server on 127.0.0.1:8080
#  1+2  free writing (220 tokens)      3  re-typing existing code with one change (where look-ahead tricks help)
#  4    reading a 3,000-token prompt
cd /var/home/ps5/local-ai/bench
L=${1:-run}
ask() { curl -s -m 900 http://127.0.0.1:8080/completion -H 'Content-Type: application/json' -d "$1" | python3 -I -c '
import json,sys
t=json.load(sys.stdin).get("timings",{}); print("%.2f tokens/s over %s tokens (draft accepted %s of %s)" % (t.get("predicted_per_second",0), t.get("predicted_n"), t.get("draft_n_accepted","-"), t.get("draft_n","-")))'; }
W='{"prompt":"Write a Python function merge_intervals(intervals) that merges overlapping intervals, with a short docstring and three assert-based tests.\n\n```python\n","n_predict":220,"temperature":0,"cache_prompt":false}'
echo "[$L] writing 1: $(ask "$W")"; echo "[$L] writing 2: $(ask "$W")"
python3 -I - > /tmp/claude-1000/s/825023993484/scratchpad/retype.json <<'PY'
import json
src=open('/usr/lib64/python3.15/textwrap.py').read().split('\n')
code='\n'.join(src[60:180])
p="Here is a Python file.\n\n```python\n"+code+"\n```\n\nRewrite the whole file exactly as it is, changing only the word 'whitespace' to 'blank space' in comments and docstrings. Output only the code.\n\n```python\n"
print(json.dumps({"prompt":p,"n_predict":600,"temperature":0,"cache_prompt":False}))
PY
echo "[$L] re-typing: $(ask "$(cat /tmp/claude-1000/s/825023993484/scratchpad/retype.json)")"
echo "[$L] reading:   $(python3 -I long-test.py 3000 2>&1 | grep -a 'numbers:' | sed -E 's/.*reading ([0-9.]+ tokens\/s).*writing ([0-9.]+).*/\1 for a 3k prompt/')"
echo "[$L] memory:    PS5 graphics $(( $(cat /sys/class/drm/card0/device/mem_info_gtt_used)/1048576 )) MiB, PS5 available $(free -m | awk 'NR==2{print $7}') MiB, laptop chip $(ssh -o BatchMode=yes -o ConnectTimeout=5 laptoplinux 'for c in /sys/class/drm/card[0-9]; do [ "$(cat $c/device/device)" = 0x731f ] && echo $(( $(cat $c/device/mem_info_vram_used)/1048576 )); done') MiB"
