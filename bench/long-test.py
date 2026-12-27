#!/usr/bin/env python3
# Long-prompt test against the running llama-server: reading speed, answer correctness at depth, writing speed.
#   long-test.py TARGET_TOKENS [PORT]
import glob, json, os, sys, time, urllib.request
target = int(sys.argv[1]); port = int(sys.argv[2]) if len(sys.argv) > 2 else 8080
base = f'http://127.0.0.1:{port}'
def post(path, body, timeout=3600):
    req = urllib.request.Request(base + path, json.dumps(body).encode(), {'Content-Type': 'application/json'})
    return json.load(urllib.request.urlopen(req, timeout=timeout))
def ntok(text): return len(post('/tokenize', {'content': text}, 120)['tokens'])
files = sorted(f for f in glob.glob('/usr/lib64/python3*/[a-z]*.py') if 4000 < os.path.getsize(f) < 60000)
needle = ('\n\n# ===== FILE: tools/site_calibration.py =====\n'
          '"""Calibration constants for the Kestrel field station (internal)."""\n\n'
          'def station_offset_millis():\n'
          '    """Clock offset of the field station, in milliseconds."""\n'
          '    return 48151\n\n'
          'def station_callsign():\n'
          '    return "HERON-7"\n')
parts, total, placed = [], 0, False
for f in files:
    text = f'\n\n# ===== FILE: {os.path.basename(f)} =====\n' + open(f, errors='replace').read()
    t = ntok(text)
    if total + t > target: continue
    parts.append(text); total += t
    if not placed and total > target * 0.45:
        parts.append(needle); total += ntok(needle); placed = True
    if total > target * 0.97: break
question = ('\n\nQuestion about the files above. Answer in three short lines:\n'
            '1. What number does station_offset_millis() return, and in which file is it defined?\n'
            '2. What string does station_callsign() return?\n'
            '3. Name the file that comes directly after that file in the listing above.')
after = None
for i, p in enumerate(parts):
    if p is needle and i + 1 < len(parts): after = parts[i + 1].split('FILE: ')[1].split(' =')[0]
prompt = 'Here is a collection of source files.' + ''.join(parts) + question
print(f'prompt built: {len(parts)} files, about {total} tokens, {len(prompt)//1024} KiB; expected answers: 48151 in tools/site_calibration.py, HERON-7, next file {after}', flush=True)
t0 = time.time()
r = post('/v1/chat/completions', {'messages': [{'role': 'user', 'content': prompt}], 'max_tokens': 300, 'temperature': 0,
                                  'cache_prompt': True, 'chat_template_kwargs': {'enable_thinking': False}})
dt = time.time() - t0
m = r['choices'][0]['message']; t = r.get('timings', {}); u = r.get('usage', {})
print('--- answer:'); print((m.get('content') or '').strip()[:900])
if m.get('reasoning_content'): print('--- (reasoning text, first 300 chars):', m['reasoning_content'][:300].replace('\n', ' '))
print('--- numbers: prompt tokens %s | reading %.1f tokens/s (%.0f s) | writing %.2f tokens/s over %s tokens | wall time %.0f s' % (
    u.get('prompt_tokens'), t.get('prompt_per_second', 0), t.get('prompt_ms', 0) / 1000, t.get('predicted_per_second', 0), t.get('predicted_n'), dt))
ans = (m.get('content') or '')
print('--- checks: 48151 %s | site_calibration.py %s | HERON-7 %s | next file (%s) %s' % (
    'ok' if '48151' in ans else 'MISSING', 'ok' if 'site_calibration' in ans else 'MISSING', 'ok' if 'HERON-7' in ans else 'MISSING', after, 'ok' if after and after in ans else 'MISSING'))
