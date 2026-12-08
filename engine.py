import json, ssl, urllib.request
try:
    import certifi
    CTX = ssl.create_default_context(cafile=certifi.where())
except Exception:
    CTX = ssl.create_default_context()

def fetch(symbol="BTCUSDT", interval="1h", limit=300):
    url = f"https://api.binance.com/api/v3/klines?symbol={symbol}&interval={interval}&limit={limit}"
    with urllib.request.urlopen(url, timeout=10, context=CTX) as r:
        raw = json.loads(r.read())
    return [dict(t=k[0], o=float(k[1]), h=float(k[2]), l=float(k[3]), c=float(k[4]), v=float(k[5])) for k in raw]

def ema(x, n):
    out, k, e = [None] * len(x), 2 / (n + 1), None
    for i, v in enumerate(x):
        e = v if e is None else v * k + e * (1 - k)
        if i >= n - 1:
            out[i] = e
    return out

def rsi(x, n=14):
    out = [None] * len(x)
    if len(x) <= n:
        return out
    g = l = 0.0
    for i in range(1, n + 1):
        d = x[i] - x[i - 1]; g += max(d, 0); l += max(-d, 0)
    g /= n; l /= n
    out[n] = 100 if l == 0 else 100 - 100 / (1 + g / l)
    for i in range(n + 1, len(x)):
        d = x[i] - x[i - 1]
        g = (g * (n - 1) + max(d, 0)) / n; l = (l * (n - 1) + max(-d, 0)) / n
        out[i] = 100 if l == 0 else 100 - 100 / (1 + g / l)
    return out

def pivots(c, k=3):
    hi, lo = [], []
    for i in range(k, len(c) - k):
        w = c[i - k:i + k + 1]
        if c[i]["h"] == max(x["h"] for x in w): hi.append((i, c[i]["h"]))
        if c[i]["l"] == min(x["l"] for x in w): lo.append((i, c[i]["l"]))
    return hi, lo

def liquidity(c, tol=0.002):
    def cluster(pts):
        zs = []
        for _, p in pts:
            for z in zs:
                if abs(z["p"] - p) / p <= tol:
                    z["n"] += 1; z["p"] = (z["p"] * (z["n"] - 1) + p) / z["n"]; break
            else:
                zs.append({"p": p, "n": 1})
        return [z["p"] for z in zs if z["n"] >= 2]
    hi, lo = pivots(c)
    return cluster(hi), cluster(lo)

def patterns(c):
    out, (hi, lo) = [], pivots(c)
    if len(hi) >= 2 and hi[-1][0] - hi[-2][0] >= 5 and abs(hi[-1][1] - hi[-2][1]) / hi[-1][1] < 0.003: out.append("doble techo")
    if len(lo) >= 2 and lo[-1][0] - lo[-2][0] >= 5 and abs(lo[-1][1] - lo[-2][1]) / lo[-1][1] < 0.003: out.append("doble piso")
    a, b = c[-2], c[-1]
    if a["c"] < a["o"] and b["c"] > b["o"] and b["c"] >= a["o"] and b["o"] <= a["c"]: out.append("envolvente alcista")
    if a["c"] > a["o"] and b["c"] < b["o"] and b["c"] <= a["o"] and b["o"] >= a["c"]: out.append("envolvente bajista")
    rng = b["h"] - b["l"]
    if rng > 0 and abs(b["c"] - b["o"]) / rng < 0.1: out.append("doji")
    return out or ["sin patron claro"]

def analyze(c):
    cl = [x["c"] for x in c]
    e20, e50, r = ema(cl, 20)[-1], ema(cl, 50)[-1], rsi(cl)[-1]
    last = cl[-1]
    trend = "lateral"
    if e20 and e50:
        if e20 > e50 and last > e50: trend = "alcista"
        elif e20 < e50 and last < e50: trend = "bajista"
    prev = c[-21:-1]
    brk = "sin ruptura"
    if last > max(x["h"] for x in prev): brk = "RUPTURA ALCISTA"
    elif last < min(x["l"] for x in prev): brk = "RUPTURA BAJISTA"
    buy, sell = liquidity(c)
    up = min([p for p in buy if p > last], default=None)
    dn = max([p for p in sell if p < last], default=None)
    goal = {"alcista": up, "bajista": dn}.get(trend)
    return dict(last=last, trend=trend, brk=brk, rsi=r, up=up, dn=dn, goal=goal,
                pats=patterns(c), e20=e20, e50=e50)
