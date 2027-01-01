"""Small programs the journey uploads into the sandbox, as an agent would."""

GUEST_SCRIPT = '''\
import hashlib, json, sys
data = "".join(str(i) for i in range(1000)).encode()
result = {"sha256": hashlib.sha256(data).hexdigest(), "python": sys.version_info[:2]}
print(json.dumps(result))
with open("result.json", "w") as handle:
    json.dump(result, handle)
'''

STREAM_SCRIPT = '''\
import sys, time
for i in range(3):
    print(f"line {i}", flush=True)
    time.sleep(0.2)
print("done", file=sys.stderr)
'''

EXPECTED_SHA = None  # computed locally in the journey so the oracle never trusts the sandbox
