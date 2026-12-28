"""temporary: ask Buffer what it knows about a post"""
import importlib, json
tweet = importlib.import_module("08_tweet")
kind = "{ name kind ofType { name kind ofType { name kind ofType { name } } } }"
for name in ("Post", "PostsInput", "PostsFiltersInput", "PostStatus"):
    t = tweet.buffer("query($n: String!) { __type(name: $n) { name fields { name type " + kind + " } inputFields { name type " + kind + " } enumValues { name } } }", n=name)["__type"]
    flat = lambda x: x["name"] or f"{x['kind']}({flat(x['ofType'])})"
    print("BUF", name, t and [f"{f['name']}: {flat(f['type'])}" for f in (t["fields"] or t["inputFields"] or [])] or [e["name"] for e in (t or {}).get("enumValues") or []])
