"""Add up the views on every post on X. For now: see which numbers Buffer has."""
import importlib
tweet = importlib.import_module("08_tweet")
kind = "kind name ofType { kind name ofType { kind name ofType { name } } }"
types = tweet.buffer("{ __schema { queryType { fields { name args { name } } } types { name fields { name type { %s } } inputFields { name type { %s } } enumValues { name } } } }" % (kind, kind))["__schema"]
def name(t):
    while t and not t.get("name"): t = t.get("ofType")
    return (t or {}).get("name")
print("Q", [(f["name"], [a["name"] for a in f["args"]]) for f in types["queryType"]["fields"]])
for t in types["types"]:
    if t["name"] in ("Post", "Channel") or any(w in t["name"].lower() for w in ("metric", "statistic", "analytic", "insight", "impression")):
        print("T", t["name"], [(f["name"], name(f["type"])) for f in (t["fields"] or t["inputFields"] or [])], [e["name"] for e in t["enumValues"] or []])
