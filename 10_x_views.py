"""Add up the views on every post on X. For now: check Buffer's limits."""
import json, os, urllib.request
r = urllib.request.Request("https://api.buffer.com", json.dumps({"query": "{ account { organizations { id } } }"}).encode(), {"Authorization": "Bearer " + os.environ["BUFFER_KEY"], "Content-Type": "application/json", "User-Agent": "daily-post/1.0"})
with urllib.request.urlopen(r, timeout=30) as a:
    for k, v in a.headers.items():
        if "limit" in k.lower() or "retry" in k.lower() or "quota" in k.lower(): print("LIM", k, v)
    print("LIM done")
