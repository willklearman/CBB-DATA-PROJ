"""Shared helpers for the analysis scripts."""
import json, sys
from pathlib import Path
import duckdb

ROOT = Path(__file__).parent.parent
OUT = ROOT / "results"
OUT.mkdir(exist_ok=True)


def ask(sql):
    """Run a SQL query and get back a pandas DataFrame."""
    with duckdb.connect(str(ROOT / "cbb.duckdb"), read_only=True) as con:
        con.execute("SET threads = 2")
        return con.execute(sql).df()


def save(name, df, **extra):
    """Save results plus the code that made them, so any number can be traced back."""
    code = Path(sys.argv[0]).read_text()
    meta = [{"label": Path(sys.argv[0]).name, "value": code, "type": "code", "lang": "python"}]
    meta += [{"label": k, "value": v} for k, v in extra.items()]
    rows = json.loads(df.to_json(orient="records", double_precision=4))
    (OUT / f"{name}.json").write_text(json.dumps({"rows": rows, "meta": meta}))
    df.to_csv(OUT / f"{name}.csv", index=False)
    print(f"\n== {name}: {len(df)} rows\n", df.head(12).to_string())
