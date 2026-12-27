#!/usr/bin/env python3
# Near-full-window test: ~94k tokens of source files with five hidden facts and one planted bug,
# then three questions in one conversation (lookup, multi-step, bug hunt).   xctx.py [TARGET_TOKENS] [PORT]
import glob, json, os, re, sys, time, urllib.request
target = int(sys.argv[1]) if len(sys.argv) > 1 else 94000; port = int(sys.argv[2]) if len(sys.argv) > 2 else 8080
def post(path, body, timeout=5400):
    req = urllib.request.Request(f'http://127.0.0.1:{port}{path}', json.dumps(body).encode(), {'Content-Type': 'application/json'})
    return json.load(urllib.request.urlopen(req, timeout=timeout))
def ntok(text): return len(post('/tokenize', {'content': text}, 120)['tokens'])
NEEDLES = [(0.03, 'tools/alpha_gate.py', 'gate_threshold', 3187, 'ORCHID'), (0.25, 'tools/beta_relay.py', 'relay_delay_ms', 742, 'BASALT'),
           (0.50, 'tools/gamma_cache.py', 'cache_shards', 59, 'QUARTZ'), (0.75, 'tools/delta_queue.py', 'queue_depth_limit', 12040, 'JUNIPER'),
           (0.97, 'tools/epsilon_log.py', 'log_rotation_days', 28, 'COBALT')]
def needle(path, fn, num, code):
    return (f'\n\n# ===== FILE: {path} =====\n"""Settings for one part of the Kestrel field station."""\n\nCODE_NAME = "{code}"\n\n'
            f'def {fn}():\n    """Configured value for this station."""\n    return {num}\n')
BUG = ('\n\n# ===== FILE: tools/stats_util.py =====\n"""Small statistics helpers used by the station reports."""\n\n'
       'def mean(values):\n    """Arithmetic mean of a non-empty list."""\n    return sum(values) / len(values)\n\n'
       'def median_of_sorted(a):\n    """Median of a non-empty list that is already sorted ascending."""\n    n = len(a)\n'
       '    if n % 2 == 1:\n        return a[n // 2]\n    return (a[n // 2] + a[n // 2 + 1]) / 2\n\n'
       'def spread(values):\n    """Difference between the largest and the smallest value."""\n    return max(values) - min(values)\n')
files = sorted(f for f in glob.glob('/usr/lib64/python3*/[a-z]*.py') if 4000 < os.path.getsize(f) < 70000)
parts, total, todo, bug_done = [], 0, list(NEEDLES), False
for f in files:
    while todo and total >= target * todo[0][0] and todo[0][0] < 0.9:
        n = needle(*todo.pop(0)[1:]); parts.append(n); total += ntok(n)
    if not bug_done and total >= target * 0.62:
        parts.append(BUG); total += ntok(BUG); bug_done = True
    text = f'\n\n# ===== FILE: {os.path.basename(f)} =====\n' + open(f, errors='replace').read()
    t = ntok(text)
    if total + t > target * 0.965: continue
    parts.append(text); total += t
    if total > target * 0.955: break
for nd in todo: n = needle(*nd[1:]); parts.append(n); total += ntok(n)
context = 'Here is a collection of source files.' + ''.join(parts)
print(f'context: {len(parts)} files, about {total} tokens, {len(context)//1024} KiB', flush=True)
msgs = []; log = []
def ask(label, q, max_tokens, think):
    msgs.append({'role': 'user', 'content': q}); t0 = time.time()
    r = post('/v1/chat/completions', {'messages': msgs, 'max_tokens': max_tokens, 'temperature': 0.6, 'top_p': 0.95, 'top_k': 20, 'seed': 7,
                                      'cache_prompt': True, 'chat_template_kwargs': {'enable_thinking': think}})
    m = r['choices'][0]['message']; t = r.get('timings', {}); u = r.get('usage', {}); a = (m.get('content') or '').strip()
    msgs.append({'role': 'assistant', 'content': a})
    print(f'--- {label}\n{a[:900]}\n    [whole prompt {u.get("prompt_tokens")} tokens; newly read {t.get("prompt_n")} at {t.get("prompt_per_second", 0):.1f} tokens/s; wrote {t.get("predicted_n")} tokens at {t.get("predicted_per_second", 0):.2f} tokens/s; {time.time() - t0:.0f} s; finish {r["choices"][0].get("finish_reason")}]', flush=True)
    log.append({'label': label, 'answer': a, 'prompt_tokens': u.get('prompt_tokens'), 'read_n': t.get('prompt_n'), 'read_tps': t.get('prompt_per_second'),
                'write_n': t.get('predicted_n'), 'write_tps': t.get('predicted_per_second'), 'seconds': time.time() - t0})
    return a
a1 = ask('Q1 lookup at five depths', context + '\n\nQuestion about the files above. For each of these five functions give the number it returns and the CODE_NAME constant defined in the same file: gate_threshold, relay_delay_ms, cache_shards, queue_depth_limit, log_rotation_days. One line per function in the form `name = number, CODE_NAME`.', 400, True)
hits = sum(1 for _, _, fn, num, code in NEEDLES if re.search(rf'{fn}\W+{num}\b', a1.replace(',', '').replace('`', ''))) 
codes = sum(1 for _, _, fn, num, code in NEEDLES if code in a1)
a1c = a1.replace('`', '')
hits = sum(1 for _, _, fn, num, code in NEEDLES if re.search(rf'{fn}\s*(=|:|returns)\s*{num:,}\b'.replace(',', ',?'), a1c) or re.search(rf'{fn}\s*(=|:|returns)\s*{num}\b', a1c))
print(f'    CHECK Q1: numbers right {hits}/5, code names present {codes}/5', flush=True)
a2 = ask('Q2 multi-step over the five facts', 'Add the five numbers together, then multiply the sum by the number of letters in the CODE_NAME of the file that defines cache_shards. Show the steps briefly and end with a line `ANSWER: <number>`.', 1200, True)
want2 = sum(n[3] for n in NEEDLES) * len('QUARTZ'); m2 = re.findall(r'ANSWER:\s*([\d,]+)', a2)
print(f'    CHECK Q2: gave {m2[-1] if m2 else None}, right answer {want2}: {"ok" if m2 and int(m2[-1].replace(",", "")) == want2 else "WRONG"}', flush=True)
a3 = ask('Q3 find the planted bug', 'One function in tools/stats_util.py returns a wrong result for some inputs. Name the function, say in one sentence what is wrong, and give the corrected line of code.', 1200, True)
ok3 = 'median_of_sorted' in a3 and bool(re.search(r'n\s*//\s*2\s*-\s*1', a3))
print(f'    CHECK Q3: names median_of_sorted {"median_of_sorted" in a3}, fix uses n // 2 - 1 {bool(re.search(r"n\s*//\s*2\s*-\s*1", a3))}: {"ok" if ok3 else "WRONG"}', flush=True)
json.dump(log, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'xctx-result.json'), 'w'), indent=1)
