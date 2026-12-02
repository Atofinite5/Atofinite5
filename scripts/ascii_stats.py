"""Render assets/ascii-stats.svg: contribution heatmap, streaks and top languages as ASCII.

In GitHub Actions it reads live data with GITHUB_TOKEN; locally it can read
--cal cal.json --langs langs.json.
"""
import argparse, datetime, html, json, os, urllib.request

USER = os.environ.get("GH_USER", "Atofinite5")
BG = "#0a0118"; V = "#7c4dff"; L = "#a68aff"; P = "#d4c5ff"; PK = "#ec4899"; MID = "#4c2d8c"; DIM = "#2d1b5e"
MONO = "Menlo, Consolas, 'DejaVu Sans Mono', 'Courier New', monospace"
CW = 0.602


def gh(url, data=None):
    req = urllib.request.Request(url, data=json.dumps(data).encode() if data else None,
                                 headers={"Authorization": f"bearer {os.environ['GITHUB_TOKEN']}",
                                          "User-Agent": "ascii-stats"})
    return json.load(urllib.request.urlopen(req))


def live():
    q = """query($u:String!){user(login:$u){contributionsCollection{contributionCalendar{weeks{contributionDays{date contributionCount}}}}
      repositories(first:100,ownerAffiliations:OWNER,isFork:false){nodes{languages(first:10,orderBy:{field:SIZE,direction:DESC}){edges{size node{name}}}}}}}"""
    d = gh("https://api.github.com/graphql", {"query": q, "variables": {"u": USER}})["data"]["user"]
    cal = [[x["date"], x["contributionCount"]] for w in d["contributionsCollection"]["contributionCalendar"]["weeks"] for x in w["contributionDays"]]
    langs = {}
    for r in d["repositories"]["nodes"]:
        for e in r["languages"]["edges"]:
            langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"]
    return cal, langs


def esc(s):
    return html.escape(s, quote=False).replace(" ", " ")


def T(x, y, s, fill=P, size=11, extra=""):
    return f'<text x="{x}" y="{y}" fill="{fill}" font-size="{size}" {extra}>{esc(s)}</text>'


def streaks(cal):
    cur = best = run = 0
    for _, n in cal:
        run = run + 1 if n else 0
        best = max(best, run)
    days = cal[:]
    if days and days[-1][1] == 0:  # today not counted yet
        days = days[:-1]
    for _, n in reversed(days):
        if not n:
            break
        cur += 1
    return cur, best


def render(cal, langs):
    W, H = 900, 330; s = 11; cw = s * CW
    total = sum(n for _, n in cal)
    cur, best = streaks(cal)
    top_day = max(cal, key=lambda c: c[1])
    active = sum(1 for _, n in cal if n)
    # weeks grid (Sunday-first like GitHub)
    first = datetime.date.fromisoformat(cal[0][0])
    pad = (first.weekday() + 1) % 7
    vals = [None] * pad + [n for _, n in cal]
    weeks = [vals[i:i+7] for i in range(0, len(vals), 7)][-53:]
    mx = max(n for _, n in cal) or 1
    shades = " ·░▒▓█"
    def ch(n):
        if n is None: return " "
        if n == 0: return "·"
        q = n / mx
        return "░" if q < .08 else "▒" if q < .2 else "▓" if q < .45 else "█"
    cols_px = 13
    gx, gy = 70, 92
    b = [T(24, 30, f"$ gh stats --user {USER.lower()} --ascii", PK, 12),
         T(W-24, 30, datetime.date.fromisoformat(cal[-1][0]).strftime("updated %d %b %Y"), MID, 10, 'text-anchor="end"')]
    # month labels
    last = None
    for wi, w in enumerate(weeks):
        idx = wi * 7 - pad
        d = first + datetime.timedelta(days=max(idx, 0) + (wi*0 ))
        dd = first + datetime.timedelta(days=wi*7 - pad)
        if dd.month != last and dd.day <= 7:
            b.append(T(gx + wi*cols_px, gy - 14, dd.strftime("%b").lower(), MID, 9))
            last = dd.month
    for r, lab in enumerate(["", "mon", "", "wed", "", "fri", ""]):
        if lab: b.append(T(28, gy + r*13, lab, MID, 9))
    css = []
    for wi, w in enumerate(weeks):
        g = []
        for r, n in enumerate(w):
            c = ch(n)
            col = DIM if c == "·" else (MID if c == "░" else V if c == "▒" else L if c == "▓" else "#ffffff")
            g.append(T(gx + wi*cols_px, gy + r*13, c, col, 13))
        b.append(f'<g class="w" style="animation-delay:{wi*0.03:.2f}s">{"".join(g)}</g>')
    css.append(".w{opacity:0;animation:wi .4s ease-out forwards}@keyframes wi{to{opacity:1}}")
    # summary line
    y0 = gy + 7*13 + 16
    b.append(T(gx, y0, "less " , MID, 9) + T(gx + 5*9*CW, y0, " ·░▒▓█", L, 11) + T(gx + 12*11*CW, y0, " more", MID, 9))
    stats = [("contributions", f"{total:,}"), ("current streak", f"{cur} days"), ("longest streak", f"{best} days"),
             ("active days", f"{active}"), ("best day", f"{top_day[1]} · {datetime.date.fromisoformat(top_day[0]).strftime('%d %b')}")]
    sy = y0 + 30
    b.append(T(24, sy - 2, "┌─ telemetry " + "─" * 22, MID, s))
    for i, (k, v) in enumerate(stats):
        b.append(T(24, sy + 18 + i*17, f"│ {k:<15}", L, s) + T(24 + 17*cw, sy + 18 + i*17, v, "#ffffff", s, 'font-weight="700"'))
    # languages
    tot = sum(langs.values()) or 1
    top = sorted(langs.items(), key=lambda kv: -kv[1])[:6]
    lx = 400
    b.append(T(lx, sy - 2, "┌─ languages " + "─" * 46, MID, s))
    barw = 26
    for i, (k, v) in enumerate(top):
        pct = v * 100 / tot; fill = max(1, round(pct / 100 * barw))
        y = sy + 18 + i*17
        b.append(T(lx, y, f"│ {k[:12]:<12}", L, s))
        bar = "█" * fill + "░" * (barw - fill)
        b.append(f'<clipPath id="lb{i}"><rect x="{lx + 15*cw}" y="{y-12}" height="16" width="0"><animate attributeName="width" from="0" to="{barw*cw:.1f}" dur="1.4s" begin="{0.6+i*0.15:.2f}s" fill="freeze"/></rect></clipPath>')
        b.append(f'<g clip-path="url(#lb{i})">{T(lx + 15*cw, y, bar, V if i else PK, s)}</g>')
        b.append(T(lx + (16+barw)*cw, y, f"{pct:5.1f}%", "#ffffff", s))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">'
            f'<style>text{{font-family:{MONO};white-space:pre}}{"".join(css)}</style>'
            f'<rect width="{W}" height="{H}" fill="{BG}"/>{"".join(b)}</svg>\n')


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--cal"); ap.add_argument("--langs"); ap.add_argument("--out", default="assets/ascii-stats.svg")
    a = ap.parse_args()
    if a.cal:
        cal, langs = json.load(open(a.cal)), json.load(open(a.langs))
    else:
        cal, langs = live()
    open(a.out, "w").write(render(cal, langs))
    print("wrote", a.out)
