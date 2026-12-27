#!/usr/bin/env python3
# Ask the local llama-server every item on the question sheet (reasoning mode on), save answers and timings.
import json, os, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import items
port = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
out_path = sys.argv[2] if len(sys.argv) > 2 else 'answers-local.json'
def post(path, body, timeout=3600):
    req = urllib.request.Request(f'http://127.0.0.1:{port}{path}', json.dumps(body).encode(), {'Content-Type': 'application/json'})
    return json.load(urllib.request.urlopen(req, timeout=timeout))
res = json.load(open(out_path)) if os.path.exists(out_path) else {}
for iid, q in items.question_sheet():
    if iid in res: continue
    t0 = time.time()
    try:
        r = post('/v1/chat/completions', {'messages': [{'role': 'user', 'content': q}], 'max_tokens': 3500,
                                          'temperature': 0.6, 'top_p': 0.95, 'top_k': 20, 'seed': 42, 'cache_prompt': False})
        m = r['choices'][0]['message']; t = r.get('timings', {})
        res[iid] = {'answer': m.get('content') or '', 'reasoning_chars': len(m.get('reasoning_content') or ''),
                    'finish': r['choices'][0].get('finish_reason'), 'tokens_out': t.get('predicted_n'),
                    'write_tps': round(t.get('predicted_per_second', 0), 2), 'seconds': round(time.time() - t0, 1)}
    except Exception as e:
        res[iid] = {'answer': '', 'error': str(e)[:200], 'seconds': round(time.time() - t0, 1)}
    json.dump(res, open(out_path, 'w'), indent=1)
    print(iid, res[iid].get('finish'), res[iid].get('tokens_out'), 'tokens', res[iid].get('seconds'), 's', flush=True)
# tool calling (what coding agents rely on)
tools = [{'type': 'function', 'function': {'name': 'get_weather', 'description': 'Current weather for a city', 'parameters': {'type': 'object', 'properties': {'city': {'type': 'string'}, 'unit': {'type': 'string', 'enum': ['c', 'f']}}, 'required': ['city']}}},
         {'type': 'function', 'function': {'name': 'read_file', 'description': 'Read a text file and return its contents', 'parameters': {'type': 'object', 'properties': {'path': {'type': 'string'}}, 'required': ['path']}}},
         {'type': 'function', 'function': {'name': 'run_tests', 'description': 'Run the test suite of the project in a directory', 'parameters': {'type': 'object', 'properties': {'directory': {'type': 'string'}, 'pattern': {'type': 'string'}}, 'required': ['directory']}}}]
tt = {}
for name, msgs in [('T1 two weather calls', [{'role': 'user', 'content': 'What is the weather right now in Paris and in Tokyo, in Celsius?'}]),
                   ('T2 pick the right tool', [{'role': 'user', 'content': 'The tests in /srv/app are failing. Start by running only the tests whose name matches "auth".'}]),
                   ('T3 no tool needed', [{'role': 'user', 'content': 'What is 17 times 3? Just answer.'}]),
                   ('T4 use a tool result', [{'role': 'user', 'content': 'Read /etc/app/port.txt and tell me which port the app uses.'},
                                             {'role': 'assistant', 'content': None, 'tool_calls': [{'id': 'call_1', 'type': 'function', 'function': {'name': 'read_file', 'arguments': '{"path": "/etc/app/port.txt"}'}}]},
                                             {'role': 'tool', 'tool_call_id': 'call_1', 'content': 'PORT=8443\n'}])]:
    try:
        r = post('/v1/chat/completions', {'messages': msgs, 'tools': tools, 'max_tokens': 1500, 'temperature': 0.6, 'top_p': 0.95, 'top_k': 20, 'seed': 42, 'cache_prompt': False}, 900)
        m = r['choices'][0]['message']
        tt[name] = {'tool_calls': [(c['function']['name'], c['function']['arguments']) for c in (m.get('tool_calls') or [])], 'content': (m.get('content') or '')[:300]}
    except Exception as e:
        tt[name] = {'error': str(e)[:300]}
    print(name, json.dumps(tt[name])[:400], flush=True)
json.dump(tt, open(out_path.replace('.json', '-tools.json'), 'w'), indent=1)
