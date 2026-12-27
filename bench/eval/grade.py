#!/usr/bin/env python3
# grade.py LABEL ANSWERS.json  -> per-item pass/fail for the logic and coding items
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import items
label, path = sys.argv[1], sys.argv[2]
ans = json.load(open(path))
def text(v): return v.get('answer', '') if isinstance(v, dict) else (v or '')
lp = cp = 0; rows = []
for it in items.LOGIC:
    ok = items.check_logic(it, text(ans.get(it['id']))); lp += ok
    rows.append((it['id'], 'ok' if ok else 'WRONG', 'gave: %s | right: %s' % (items.final_answer(text(ans.get(it['id'])))[:50] or '(no ANSWER line)', it['a'])))
for it in items.CODE:
    ok, msg = items.run_code(items.extract_code(text(ans.get(it['id']))), it['test']) if text(ans.get(it['id'])) else (False, 'no answer'); cp += ok
    rows.append((it['id'], 'ok' if ok else 'FAIL', msg))
print(f'{label}: logic {lp}/{len(items.LOGIC)}, coding {cp}/{len(items.CODE)}')
for r in rows:
    if r[1] != 'ok' or '-v' in sys.argv: print('   ', *r)
json.dump({'label': label, 'logic': lp, 'coding': cp, 'rows': rows}, open(path.replace('.json', '-graded.json'), 'w'), indent=1)
