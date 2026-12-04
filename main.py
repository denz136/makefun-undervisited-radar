import json, math, os

P = dict(spike=4.0, flat=0.8, growth=2.0, cap=30.0, favw=4.0,
         gate=1.07, viral=1.25, k_norm=3, k_viral=7)


def score_one(g, boost):
    dv = g['daily_visits']
    n = len(dv)
    med = sorted(dv)[n // 2]
    last = dv[-1]
    spike = last > P['spike'] * med and med > 0
    window = dv[n-6:n-2] if spike else dv[n-5:]
    if not window or sum(window) == 0:
        return 0.0
    level = sum(window) / len(window)
    days = [d for d in dv if d > 0] or [0]
    k = max(3, min(len(days), 8))
    r = days[-k:]
    h = k // 2
    a = sum(r[:h]) / h + 1e-9
    b = sum(r[h:]) / (k - h) + 1e-9
    gr = max(P['flat'], min(b / a * boost, P['growth']))
    if spike:
        gr = 0.75
    level = max(level, last if not spike else med)
    lv = level
    p = 0.0
    for _ in range(30):
        p += lv
        lv = min(lv * gr, level * P['cap'])
    margin = p / max(100000 - g['visits'], 1)
    fav = g['favorites'] / max(g['visits'], 1)
    return margin * (1 + fav * P['favw'] + (0.5 if g['days_since_release'] <= 5 else 0))


def platform_drift(games):
    perday = [0] * 14
    for g in games:
        for i, d in enumerate(g['daily_visits']):
            perday[i] += d
    return (sum(perday[7:]) / 7 + 1) / (sum(perday[:7]) / 7 + 1)


def solve(games):
    elig = [g for g in games if g['visits'] < 25000]
    if not elig:
        return []
    if len(elig[0]['daily_visits']) < 14:
        s = sorted(((score_one(g, 1.0), g['id']) for g in elig), reverse=True)
        return [i for _, i in s[:1]]
    drift = platform_drift(games)
    boost = 1.0 if drift >= P['viral'] else 1.0
    s = sorted(((score_one(g, boost), g['id']) for g in elig), reverse=True)
    if drift < P['gate']:
        return []
    t = min(max((drift - P['gate']) / (P['viral'] + 0.4 - P['gate']), 0.0), 1.0)
    k = P['k_norm'] + round((P['k_viral'] - P['k_norm']) * t)
    return [i for _, i in s[:k]]


def main():
    d = '/input'
    path = None
    if os.path.isdir(d):
        fs = [f for f in os.listdir(d) if f.endswith('.in')]
        if fs:
            path = os.path.join(d, sorted(fs)[0])
    data = json.loads(open(path, encoding='utf-8').read().lstrip('\ufeff'))
    ranked = solve(data['games'])
    oid = os.path.basename(path)[:-3]
    os.makedirs('/output', exist_ok=True)
    open(os.path.join('/output', oid + '.out'), 'w').write(json.dumps({'ranked': ranked}))


main()
