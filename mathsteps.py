"""Writes "The math" on the data page: each step is a sentence plus arithmetic with the real numbers.

Every line is worked out again from exactly what's printed, so a reader with a calculator gets the same
answer. If a line doesn't come out right, calc() stops with an error instead of printing something wrong.
"""
import math
import re


def number(v, places):
    if float(v).is_integer() and not isinstance(v, float) or hasattr(v, "dtype") and v.dtype.kind in "iu": return f"{int(v):,}" if v >= 0 else f"(−{-int(v):,})"
    return f"{abs(v) if round(float(v), places) == 0 else v:,.{places}f}" if round(float(v), places) >= 0 else f"(−{-v:,.{places}f})"


def work(line):
    """Do the arithmetic the way it's written. Words are ignored; only numbers and + − × ÷ ( ) ² √ e^ count."""
    t = line.replace("e^", "@").replace("√", "#").replace("²", "**2").replace("×", "*").replace("÷", "/").replace("−", "-").replace(",", "")
    t = re.sub(r"[A-Za-z’%-]+(?<=[A-Za-z’%])", "", t)
    assert re.fullmatch(r"[\d.+\-*/() @#]+", t), line
    return eval(t.replace("@", "E").replace("#", "S"), {"__builtins__": {}}, {"E": math.exp, "S": math.sqrt})


def calc(form, *values, d=1, unit="", to=None, plus=False, label="", places=1):
    """One line, like calc("{} points ÷ {} games", 250, 12). `to` is the number the page claims, so the two have to agree."""
    want = work(form.format(*[number(v, 12) for v in values])) if to is None else to; want = round(float(want), d) + 0.0
    for places in range(places, 7):  # as few decimals as it takes for the printed numbers to give the right answer
        left = form.format(*[number(v, places) for v in values])
        if abs(work(left) - want) <= .5 * 10 ** -d + 1e-9: return [label, left, f"{want:{'+' if plus else ''},.{d}f}{unit}".replace("-", "−")]
    raise ValueError(f"The math doesn't match: {left} should be {want}")


def step(say, *lines, end=False): return dict(say=say, eq=list(lines), end=end)
def many(n, word, plural=None): return "{} " + (word if n == 1 else plural or word + "s")
