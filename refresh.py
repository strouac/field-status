#!/usr/bin/env python3
"""Refresh the DFW field-status data.

Reads the league and city rainout feeds plus NWS weather, updates venues.json,
and writes data.json (the file the page loads). Prints one summary line.
Usage: python3 refresh.py [--gssa gssa.json]
  gssa.json (optional): {"oak-grove": {"status": "Open", "updated": "2026-10-31T06:07:00-05:00"}, "meadowmere": {...}}
"""
import html, json, re, subprocess, sys, time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
UA_WEB = "Mozilla/5.0"
UA_NWS = "field-status-board (personal)"
FEEDS = {"tcsl": "9723888556", "dallas": "2146146711", "lewisville": "9723300066",
         "plano": "9722102936", "mckinney": "4692536897", "carrollton": "9726952355",
         "fortworth": "8176726714", "cedarhill": "9722139229",
         "grandprairie": "4694055505", "farmersbranch": "2542772006",
         "thecolony": "4692174064", "euless": "8175005156", "greenhill": "2149351230",
         "duncanville": "2148941510", "trophyclub": "6822146024", "garland": "4692403881",
         "u90c": "2143801028", "frisco": "9727341411", "littleelm": "9727840999",
         "allen": "4692144255", "whitesettlement": "8178807868"}
# City complexes with one feed line per field: venue -> (feed, [(field label, ext)], label)
COMPLEXES = {"oran-good": ("farmersbranch", [("1", 1), ("2", 2), ("3", 3), ("4", 4), ("5", 5), ("6", 6), ("turf", 22)],
                           "City of Farmers Branch"),
             "montgomery-park": ("farmersbranch", [("soccer", 20)], "City of Farmers Branch"),
             "turner": ("thecolony", [("1", 7), ("2", 8), ("3", 9), ("4", 10)], "City of The Colony"),
             "camey": ("thecolony", [("North", 11), ("South", 12)], "City of The Colony"),
             "arlington-park-dallas": ("dallas", [('city', 1)], "City of Dallas"),
             "grauwyler-park-dallas": ("dallas", [('city', 1)], "City of Dallas"),
             "crown-park-dallas": ("dallas", [('city', 1)], "City of Dallas"),
             "benito-juarez-park-dallas": ("dallas", [('city', 1)], "City of Dallas"),
             "webb-chapel-park-dallas": ("dallas", [('city', 1)], "City of Dallas"),
             "midway-park-euless": ("euless", [('practices', 12)], "City of Euless"),
             "randall-park-dallas": ("dallas", [('city', 1)], "City of Dallas"),
             "bob-eden-park": ("euless", [('practices', 14)], "City of Euless"),
             "kiest-park-dallas": ("dallas", [('city', 1)], "City of Dallas"),
             "harry-s-moss-park-dallas": ("dallas", [('city', 1)], "City of Dallas"),
             "samuell-garland-park-dallas": ("dallas", [('city', 1)], "City of Dallas"),
             "bluff-view-park-dallas": ("dallas", [('city', 1)], "City of Dallas"),
             "sorcey-park-dallas": ("dallas", [('city', 1)], "City of Dallas"),
             "jaycee-zaragoza-park-dallas": ("dallas", [('city', 1)], "City of Dallas"),
             "k-b-polk-park-dallas": ("dallas", [('city', 1)], "City of Dallas"),
             "audelia-park-dallas": ("dallas", [('city', 1)], "City of Dallas"),
             "john-c-phelps-park-dallas": ("dallas", [('city', 1)], "City of Dallas"),
             "willie-mae-butler-park-dallas": ("dallas", [('city', 1)], "City of Dallas"),
             "beckley-saner-park-dallas": ("dallas", [('city', 1)], "City of Dallas"),
             "west-park-euless": ("euless", [('practices', 13)], "City of Euless"),
             "buckner-park-dallas": ("dallas", [('city', 1)], "City of Dallas"),
             "greenhill": ("greenhill", [('Field 1', 1), ('Field 2', 2), ('Field 5', 3), ('Field 6', 4)], "Greenhill School"),
             "josey-ranch": ("carrollton", [('Josey Ranch #7', 6)], "City of Carrollton"),
             "sargent-park-dallas": ("dallas", [('city', 1)], "City of Dallas"),
             "samuell-grand-park-dallas": ("dallas", [('city', 1)], "City of Dallas"),
             "valley-view-park-dallas": ("dallas", [('city', 1)], "City of Dallas"),
             "anderson-bonner-park-dallas": ("dallas", [('city', 1)], "City of Dallas"),
             "northwood-park-dallas": ("dallas", [('city', 1)], "City of Dallas"),
             "fair-oaks-park-dallas": ("dallas", [('city', 1)], "City of Dallas"),
             "william-blair-park-dallas": ("dallas", [('city', 1)], "City of Dallas"),
             "lawnview-park-dallas": ("dallas", [('city', 1)], "City of Dallas"),
             "singing-hills-park-dallas": ("dallas", [('city', 1)], "City of Dallas"),
             "fretz-park-dallas": ("dallas", [('city', 1)], "City of Dallas"),
             "danieldale-park-dallas": ("dallas", [('city', 1)], "City of Dallas"),
             "rosemeade": ("carrollton", [('practice', 12)], "City of Carrollton"),
             "hulcy-park-dallas": ("dallas", [('city', 1)], "City of Dallas"),
             "harrington-park": ("duncanville", [('soccer', 7)], "City of Duncanville"),
             "lake-highlands-park-dallas": ("dallas", [('city', 1)], "City of Dallas"),
             "timberglen-park-dallas": ("dallas", [('city', 1)], "City of Dallas"),
             "campbell-green-park-dallas": ("dallas", [('city', 1)], "City of Dallas"),
             "lakeland-hills-park-dallas": ("dallas", [('city', 1)], "City of Dallas"),
             "gateway-park-dallas": ("dallas", [('city', 1)], "City of Dallas"),
             "ferguson-park-dallas": ("dallas", [('city', 1)], "City of Dallas"),
             "umphress-park-dallas": ("dallas", [('city', 1)], "City of Dallas"),
             "holcomb-park-dallas": ("dallas", [('city', 1)], "City of Dallas"),
             "crawford-memorial-park-dallas": ("dallas", [('city', 1)], "City of Dallas"),
             "j-p-hawn-park-dallas": ("dallas", [('city', 1)], "City of Dallas"),
             "trophy-club-park": ("trophyclub", [('park', 1)], "Trophy Club Parks"),
             "gateway-fw": ("fortworth", [('grass 1', 12), ('grass 2', 13), ('synthetic 3', 14), ('synthetic 4', 15), ('synthetic 5', 16)], "City of Fort Worth"),
             "bill-cody": ("garland", [('rental', 7)], "City of Garland"),
             "cullom": ("garland", [('rental', 10)], "City of Garland"),
             "toca-the-colony": ("u90c", [('TOCA', 1)], "U90C Sports"),
             "lou-huff": ("garland", [('rental', 11)], "City of Garland"),
             "carpenter-park": ("plano", [('free play', 14)], "City of Plano"),
             "independence-park-tc": ("trophyclub", [('park', 2)], "Trophy Club Parks"),
             "z-plex": ("u90c", [('Z-Plex', 9)], "U90C Sports"),
             "north-park-fw": ("fortworth", [('1', 23), ('2', 24), ('3', 25), ('4', 26), ('5', 27), ('6', 28), ('7', 29), ('8', 30), ('9', 31)], "City of Fort Worth"),
             "sycamore-fw": ("fortworth", [('1', 72), ('2', 73), ('3', 74), ('4', 75), ('5', 76)], "City of Fort Worth"),
             "jack-carter": ("plano", [('reservations', 8)], "City of Plano"),
             "bb-owen": ("thecolony", [('Blue', 13), ('Red', 14)], "City of The Colony"),
             "high-point": ("plano", [('reservations', 8)], "City of Plano"),
             "harmon-fw": ("fortworth", [('1', 17), ('2', 18), ('3', 19), ('4', 20), ('5', 21), ('6', 22)], "City of Fort Worth"),
             "alliance-fw": ("fortworth", [('1', 1), ('2', 2), ('3', 3)], "City of Fort Worth"),
             "shawnee-trail": ("frisco", [('rectangle', 22)], "Frisco Parks"),
             "little-elm-park": ("littleelm", [('soccer', 3)], "Little Elm Parks"),
             "northwest-fw": ("fortworth", [('1', 32), ('2', 33), ('3', 34), ('4', 35), ('5', 36), ('6', 37)], "City of Fort Worth"),
             "rockwood-fw": ("fortworth", [('1', 38), ('2', 39), ('3', 40), ('4', 41)], "City of Fort Worth"),
             "bf-phillips": ("frisco", [('rectangle', 4)], "Frisco Parks"),
             "warren": ("frisco", [('rectangle', 6)], "Frisco Parks"),
             "northeast-cp-frisco": ("frisco", [('rectangle', 7)], "Frisco Parks"),
             "celebration-park": ("allen", [('youth soccer', 7)], "City of Allen"),
             "z-boaz-fw": ("fortworth", [('1', 81), ('2', 82)], "City of Fort Worth"),
             "chisholm-trail-fw": ("fortworth", [('1', 4), ('2', 5)], "City of Fort Worth"),
             "central-park-ws": ("whitesettlement", [('complex', 4)], "City of White Settlement")}
# City lines shown under a league field: venue -> (feed, ext, label)
CITY_LINES = {"re-good": ("carrollton", 5, "City of Carrollton"),
              "veterans": ("carrollton", 4, "City of Carrollton")}
TCSL_IDS = {1: "athlete-factory", 2: "victory-fields", 3: "dallas-soccer-park", 4: "railroad-park",
            5: "southwood", 6: "fairview", 7: "winters-park", 8: "re-good", 9: "veterans",
            10: "lake-park", 11: "toyota-18", 14: "soccer-spectrum",
            15: "field-house", 16: "toyota-turf", 17: "rolling-hills"}
STATIC_NOTES = {"dallas-soccer-park", "russell-creek", "craig-ranch"}


def fetch(url, ua=UA_WEB):
    r = subprocess.run(["curl", "-sfL", "-m", "30", "-A", ua, url], capture_output=True)
    if r.returncode != 0 or not r.stdout:
        raise RuntimeError(f"fetch failed: {url}")
    return r.stdout.decode("utf-8", "replace")


def statusfy(dnis):
    """Return {ext: {name, status, comment, updated, cls}} for a Statusfy page."""
    s = fetch(f"https://statusfy.com/{dnis}")
    rows = {}
    for blk in s.split('class="extension-item"')[1:]:
        m = re.search(r'href="/\d+/(\d+)">([^<]+)</a>', blk)
        if not m:
            continue
        st = re.search(r'<strong class="status-(\d+)">\s*(.*?)\s*</strong>', blk, re.S)
        ep = re.search(r'extension-time[^>]*>\s*(\d{9,11})', blk) or re.search(r'\b(1[78]\d{8})\b', blk)
        cm = re.search(r'extension-detail[^>]*>(.*?)</div>', blk, re.S)
        comment = html.unescape(re.sub(r"<[^>]+>|\s+", " ", cm.group(1))).strip() if cm else ""
        status = html.unescape(st.group(2)).strip() if st else ""
        rows[int(m.group(1))] = {"name": html.unescape(m.group(2)).strip(), "status": status or comment,
                                 "comment": comment if comment != status else "",
                                 "updated": int(ep.group(1)) if ep else 0, "cls": st.group(1) if st else ""}
    if not rows:
        raise RuntimeError(f"no rows parsed: {dnis}")
    return rows


def classify(text, cls=""):
    t = (text or "").lower()
    if re.search(r"partial|some fields|delay|lightning|limited|questionable|game.time", t):
        return "partial"
    if re.search(r"closed|cancel|paused|rainout|rained out|no play|not available", t):
        return "closed"
    if re.search(r"open|it's a go|let's play|play on", t):
        return "open"
    # Statusfy colors: 1 green, 2 yellow, 3 red, 4 blue (custom/informational,
    # so send parents to the message rather than call it open).
    return {"1": "open", "2": "partial", "3": "closed", "4": "partial"}.get(cls, "unknown")


def summarize(rows, exts, label_n):
    """Sum up several field rows into one status line."""
    sts = [rows[e]["status"] for e in exts if e in rows]
    newest = max((rows[e]["updated"] for e in exts if e in rows), default=0)
    if len(set(sts)) == 1:
        return sts[0], newest
    groups = {}
    for i, e in enumerate(exts, 1):
        if e in rows:
            groups.setdefault(rows[e]["status"], []).append(str(i))
    common = max(groups, key=lambda k: len(groups[k]))
    parts = [f"Fields {', '.join(v)} {k}" for k, v in groups.items() if k != common]
    return "; ".join(parts) + f"; others {common}", newest


def complex_status(rows, fields):
    """Return (state, status, updated, note) for a complex reported one field per line."""
    got = [(n, rows[e]) for n, e in fields if e in rows]
    if not got:
        return None
    up = max(r["updated"] for _, r in got)
    if len(got) == 1:
        r = got[0][1]
        if r["status"].lower() in ("info", "notice") and r["comment"]:
            return classify(r["comment"], r["cls"]), r["comment"], up, ""
        return classify(r["status"], r["cls"]), r["status"], up, r["comment"]
    states = [(n, classify(r["status"], r["cls"])) for n, r in got]
    open_n = [n for n, st in states if st == "open"]
    if len(open_n) == len(got):
        return "open", "All fields open", up, ""
    if not open_n:
        closed = all(st == "closed" for _, st in states)
        return ("closed" if closed else "partial"), ("All fields closed" if closed else got[0][1]["status"]), up, ""
    names = ", ".join(f"field {n}" if n.isdigit() else n for n in open_n)
    return "partial", f"{len(open_n)} of {len(got)} fields open", up, f"Open: {names}."


def set_note(v, note):
    """Live note plus the venue's fixed "baseNote", if any."""
    text = " ".join(x for x in (v.get("baseNote"), note) if x)
    if text:
        v["note"] = text
    else:
        v.pop("note", None)


def ct_epoch(text, fmt):
    from zoneinfo import ZoneInfo
    try:
        return int(datetime.strptime(text.strip(), fmt).replace(tzinfo=ZoneInfo("America/Chicago")).timestamp())
    except ValueError:
        return 0


def hurst():
    """Hurst United posts one image named status_<athletic complex><community park>.png (o=open, c=closed)."""
    s = fetch("https://hurstunited.com/")
    m = re.search(r"status_([oc])([oc])\.png", s)
    if not m:
        raise RuntimeError("no status image: hurst")
    up = re.search(r"Last updated:\s*([\d-]+ [\d:]+ [AP]M)", s)
    up = ct_epoch(up.group(1), "%m-%d-%y %I:%M %p") if up else 0
    word = {"o": "Open", "c": "Closed"}
    return {"hurst-athletic": (word[m.group(1)], up), "hurst-community-park": (word[m.group(2)], up)}


def irving_isa():
    """Irving Soccer Association page: {field name: 'Available'/'Not Available'}."""
    s = fetch("https://irvingsoccer.org/field-status/")
    rows = {}
    for blk in s.split('class="row fields"')[1:]:
        n = re.search(r"<h4>\s*(.*?)\s*</h4>", blk, re.S)
        st = re.search(r'class="(yes|no)">\s*(.*?)\s*</div>', blk, re.S)
        if n and st:
            rows[html.unescape(n.group(1)).strip()] = (st.group(1), html.unescape(st.group(2)).strip())
    if not rows:
        raise RuntimeError("no rows parsed: irving")
    return rows


def mesquite():
    """City of Mesquite field page: {field name: (color, epoch)} for soccer fields."""
    from zoneinfo import ZoneInfo
    s = fetch("https://apps.cityofmesquite.com/pard/fields-app.php")
    s = s[s.find("Soccer Fields"):]
    s = s[:s.find("Softball Fields")] if "Softball Fields" in s else s
    rows = {}
    for color, name, ts in re.findall(r'alt="(\w+)".*?<td class="topborder">\s*(.*?)\s*(?:&nbsp;)?</td>\s*'
                                      r'<td class="topborder"><span class="style1">\s*([\d-]+ [\d:]+)', s, re.S):
        up = datetime.strptime(ts, "%Y-%m-%d %H:%M:%S").replace(tzinfo=ZoneInfo("America/Chicago"))
        rows[html.unescape(name).strip()] = (color.lower(), int(up.timestamp()))
    if not rows:
        raise RuntimeError("no rows parsed: mesquite")
    return rows


MESQUITE = {"eastfield": [str(i) for i in range(1, 25)], "bruton": ["1", "2", "3", "4"], "eastglen": [""]}
MESQ_NAME = {"eastfield": "Eastfield ({})", "bruton": "Bruton {}", "eastglen": "Eastglen"}
MESQ_TEXT = {"green": "Open", "yellow": "Game-time decision", "red": "Closed"}


def ranges(nums):
    out, start, prev = [], None, None
    for n in nums:
        if start is None:
            start = prev = n
        elif n == prev + 1:
            prev = n
        else:
            out.append(f"{start}–{prev}" if prev > start else str(start)); start = prev = n
    if start is not None:
        out.append(f"{start}–{prev}" if prev > start else str(start))
    return ", ".join(out[:-1]) + (" and " if len(out) > 1 else "") + out[-1] if out else ""


def main():
    gssa_file = sys.argv[sys.argv.index("--gssa") + 1] if "--gssa" in sys.argv else None
    vpath, dpath = HERE / "venues.json", HERE / "data.json"
    venues = json.loads(vpath.read_text())
    before = json.dumps(venues, sort_keys=True)
    old = json.loads(dpath.read_text()) if dpath.exists() else {}
    failed, now = [], datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    feeds = {}
    for k, d in FEEDS.items():
        try:
            feeds[k] = statusfy(d)
        except Exception:
            failed.append(k)

    if "tcsl" in feeds:
        for ext, vid in TCSL_IDS.items():
            r = feeds["tcsl"].get(ext)
            if not r or vid not in venues:
                continue
            v = venues[vid]
            v["primary"].update(status=r["status"], updated=r["updated"])
            v["state"] = classify(r["status"], r["cls"])
            if vid not in STATIC_NOTES:
                if r["comment"]:
                    v["note"] = r["comment"]
                else:
                    v.pop("note", None)

    if "dallas" in feeds and 1 in feeds["dallas"]:
        r = feeds["dallas"][1]
        v = venues["dallas-soccer-park"]
        v["also"] = [{"label": "City of Dallas", "status": r["status"], "updated": r["updated"],
                      "url": "https://statusfy.com/2146146711/1"}]
        city_closed = classify(r["status"], r["cls"]) == "closed"
        if v["state"] == "open" and city_closed:
            v["note"] = "The league lists it open. The City of Dallas line says city-reserved soccer fields are closed, but league games follow the league line."
        else:
            v.pop("note", None)

    if "lewisville" in feeds:
        for vid, exts, label in (("railroad-park", range(25, 35), "Lewisville Parks, fields 1–10"),
                                 ("lake-park", range(11, 19), "Lewisville Parks, fields 1–8")):
            st, up = summarize(feeds["lewisville"], list(exts), label)
            venues[vid]["also"] = [{"label": label, "status": st, "updated": up, "url": "https://statusfy.com/9723300066"}]

    if "plano" in feeds:
        p = feeds["plano"]
        v = venues["russell-creek"]
        if 8 in p:
            v["primary"].update(status=p[8]["status"], updated=p[8]["updated"])
            v["state"] = classify(p[8]["status"], p[8]["cls"])
        if 13 in p:
            v["also"] = [{"label": "Plano free play (synthetic A & B)", "status": p[13]["status"],
                          "updated": p[13]["updated"], "url": "https://statusfy.com/9722102936/13"}]
        if v["state"] == "closed":
            v["note"] = "The City of Plano says fields reserved through its citizen reservation program are closed. League or club games booked another way may still be on, so check your team app."
        else:
            v.pop("note", None)

    if "mckinney" in feeds:
        m = feeds["mckinney"]
        fields = [(e - 27, m[e]) for e in range(28, 41) if e in m]
        open_n = [n for n, r in fields if classify(r["status"], r["cls"]) == "open"]
        v = venues["craig-ranch"]
        total = len(fields)
        v["state"] = "open" if len(open_n) == total else "closed" if not open_n else "partial"
        v["primary"].update(status=f"{len(open_n)} of {total} fields open",
                            updated=max((r["updated"] for _, r in fields), default=0))
        v["note"] = (f"Field{'s' if len(open_n) > 1 else ''} {ranges(open_n)} {'are' if len(open_n) > 1 else 'is'} open." if open_n and len(open_n) < total
                     else "All fields are open." if open_n else "All fields are closed.") + " The city has a lightning predictor here."

    def line_text(r):
        # "Info"/"Notice" carry their meaning in the message.
        return r["comment"] if r["status"].lower() in ("info", "notice") and r["comment"] else r["status"]

    for vid, (feed, ext, label) in CITY_LINES.items():
        r = feeds.get(feed, {}).get(ext)
        if r and vid in venues:
            venues[vid]["also"] = [{"label": label, "status": line_text(r), "updated": r["updated"],
                                    "url": f"https://statusfy.com/{FEEDS[feed]}/{ext}"}]

    if "fortworth" in feeds:
        fw = feeds["fortworth"]
        fields = [fw[e] for e in range(52, 72) if e in fw]
        if fields:
            n_open = sum(classify(r["status"], r["cls"]) == "open" for r in fields)
            venues["rolling-hills"]["also"] = [{"label": "City of Fort Worth", "status": f"{n_open} of {len(fields)} fields open",
                                                "updated": max(r["updated"] for r in fields),
                                                "url": f"https://statusfy.com/{FEEDS['fortworth']}"}]

    # Fields whose main status is a city line: venue -> (feed, ext, label)
    for vid, (feed, ext, label) in {"valley-ridge": ("cedarhill", 3, "City of Cedar Hill"),
                                    "mountain-creek": ("grandprairie", 1, "City of Grand Prairie")}.items():
        r = feeds.get(feed, {}).get(ext)
        if not r or vid not in venues:
            continue
        v = venues[vid]
        v.update(headline=label, state=classify(r["status"], r["cls"]))
        v["primary"] = {"label": label, "status": line_text(r), "updated": r["updated"],
                        "url": f"https://statusfy.com/{FEEDS[feed]}/{ext}"}
        v.pop("note", None)

    for vid, (feed, fields, label) in COMPLEXES.items():
        res = complex_status(feeds.get(feed, {}), fields)
        if not res or vid not in venues:
            continue
        state, status, up, note = res
        v = venues[vid]
        v.update(headline=label, state=state)
        v["primary"] = {"label": label, "status": status, "updated": up,
                        "url": f"https://statusfy.com/{FEEDS[feed]}" + (f"/{fields[0][1]}" if len(fields) == 1 else "")}
        set_note(v, note)

    try:
        isa = irving_isa()
        for vid, key in (("irving-soccer-complex", "Irving Soccer Fields"), ("trinity-view", "Trinity View")):
            if key in isa and vid in venues:
                cls, txt = isa[key]
                venues[vid]["state"] = "open" if cls == "yes" else "closed"
                venues[vid]["primary"].update(status=txt)
    except Exception:
        failed.append("irving")

    try:
        mq = mesquite()
        for vid, nums in MESQUITE.items():
            rows = {n: {"status": MESQ_TEXT.get(mq[MESQ_NAME[vid].format(n)][0], "Unknown"), "comment": "",
                        "updated": mq[MESQ_NAME[vid].format(n)][1],
                        "cls": {"green": "1", "yellow": "2", "red": "3"}.get(mq[MESQ_NAME[vid].format(n)][0], "")}
                    for n in nums if MESQ_NAME[vid].format(n) in mq}
            res = complex_status(rows, [(n or "1", n) for n in nums])
            if res and vid in venues:
                state, status, up, note = res
                v = venues[vid]
                v["state"] = state
                v["primary"].update(status=status, updated=up)
                if note:
                    v["note"] = note
                else:
                    v.pop("note", None)
    except Exception:
        failed.append("mesquite")

    try:
        for vid, (txt, up) in hurst().items():
            if vid in venues:
                venues[vid]["state"] = classify(txt)
                venues[vid]["primary"].update(status=txt, updated=up)
    except Exception:
        failed.append("hurst")

    # GSSA blocks scripts; values come from an optional file written after a WebFetch.
    if gssa_file and Path(gssa_file).exists():
        g = json.loads(Path(gssa_file).read_text())
        for vid in ("oak-grove", "meadowmere", "bob-jones-park"):
            if vid in g:
                venues[vid]["primary"].update(status=g[vid]["status"], updated=g[vid]["updated"])
                venues[vid]["state"] = classify(g[vid]["status"])

    weather = old.get("weather")
    try:
        o = json.loads(fetch("https://api.weather.gov/stations/KDFW/observations/latest", UA_NWS))["properties"]
        fc = json.loads(fetch("https://api.weather.gov/gridpoints/FWD/87,107/forecast", UA_NWS))["properties"]["periods"][:3]
        al = json.loads(fetch("https://api.weather.gov/alerts/active?point=32.85,-96.85", UA_NWS))["features"]
        c, w = o["temperature"]["value"], o["windSpeed"]["value"]
        periods = [{"name": p["name"], "tempF": p["temperature"], "short": p["shortForecast"],
                    "pop": (p.get("probabilityOfPrecipitation") or {}).get("value"), "wind": p["windSpeed"]} for p in fc]
        first2 = fc[:2]
        thunder = [p for p in first2 if "thunder" in (p["shortForecast"] + p["detailedForecast"]).lower()]
        level = "none"
        if thunder:
            level = "high" if max(((p.get("probabilityOfPrecipitation") or {}).get("value") or 0) for p in thunder) >= 50 else "moderate"
        severe = any("severe" in p["detailedForecast"].lower() for p in thunder)
        when = " and ".join(p["name"].lower() for p in thunder)
        text = (f"Thunderstorms {'likely' if level == 'high' else 'possible'} {when}." + (" Some could be severe." if severe else "")) if thunder else ""
        weather = {"area": "Dallas–Fort Worth", "asOf": now,
                   "now": {"text": o.get("textDescription") or "", "tempF": round(c * 9 / 5 + 32) if c is not None else None,
                           "windMph": round(w / 1.609) if w is not None else None, "at": o.get("timestamp"), "station": "DFW Airport"},
                   "periods": periods, "thunder": {"level": level, "text": text},
                   "alerts": [{"event": f["properties"]["event"], "headline": f["properties"].get("headline") or "",
                               "ends": f["properties"].get("ends")} for f in al]}
    except Exception:
        failed.append("weather")

    changed = json.dumps(venues, sort_keys=True) != before
    vpath.write_text(json.dumps(venues, ensure_ascii=False, indent=1) + "\n")
    data = {"run": {"at": now, "ok": not failed, "note": ("Couldn't read: " + ", ".join(failed)) if failed else ""},
            "weather": weather, "venues": [{"id": k, **v} for k, v in sorted(venues.items())]}
    dpath.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n")
    states = {}
    for v in venues.values():
        states[v["state"]] = states.get(v["state"], 0) + 1
    th = (weather or {}).get("thunder", {}).get("level", "?")
    print(f"{now} venues {'CHANGED' if changed else 'unchanged'} {states} thunder={th} failed={failed or 'none'}")


if __name__ == "__main__":
    main()
