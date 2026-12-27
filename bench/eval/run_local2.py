#!/usr/bin/env python3
# run_local2.py OUT.json think=on|off MAX_TOKENS [id,id,...]   ask the local server the listed items (default: all)
import json, os, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import items
out_path, think, max_tokens = sys.argv[1], sys.argv[2].split('=')[1] == 'on', int(sys.argv[3])
only = set(sys.argv[4].split(',')) if len(sys.argv) > 4 else None
def post(path, body, timeout=3600):
    req = urllib.request.Request(f'http://127.0.0.1:8080{path}', json.dumps(body).encode(), {'Content-Type': 'application/json'})
    return json.load(urllib.request.urlopen(req, timeout=timeout))
res = json.load(open(out_path)) if os.path.exists(out_path) else {}
for iid, q in items.question_sheet():
    if (only and iid not in only) or iid in res: continue
    t0 = time.time()
    try:
        r = post('/v1/chat/completions', {'messages': [{'role': 'user', 'content': q}], 'max_tokens': max_tokens, 'temperature': 0.6, 'top_p': 0.95,
                                          'top_k': 20, 'seed': 42, 'cache_prompt': False, 'chat_template_kwargs': {'enable_thinking': think}})
        m = r['choices'][0]['message']; t = r.get('timings', {}); rc = m.get('reasoning_content') or ''
        res[iid] = {'answer': m.get('content') or '', 'reasoning_chars': len(rc), 'reasoning_tail': rc[-400:], 'finish': r['choices'][0].get('finish_reason'),
                    'tokens_out': t.get('predicted_n'), 'write_tps': round(t.get('predicted_per_second', 0), 2), 'seconds': round(time.time() - t0, 1)}
    except Exception as e:
        res[iid] = {'answer': '', 'error': str(e)[:200], 'seconds': round(time.time() - t0, 1)}
    json.dump(res, open(out_path, 'w'), indent=1)
    print(iid, res[iid].get('finish'), res[iid].get('tokens_out'), 'tokens', res[iid].get('seconds'), 's', flush=True)
