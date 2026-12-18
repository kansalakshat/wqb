"""WorldQuant BRAIN CLI: fields / sim / check / submit. Stdlib only.

Auth: env vars WQ_EMAIL, WQ_PASSWORD. Results append to brain_results.tsv in the cwd.
  python brain.py fields analyst4 [MIN MAX]      -> id  alphaCount  coverage   (MATRIX only)
  python brain.py sim ideas.txt                  -> one line per alpha; ideas: `expr` or `expr || {"decay":5}`
  python brain.py check ID | submit ID
"""
import base64, json, os, sys, time, threading, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.cookiejar import CookieJar

API = "https://api.worldquantbrain.com"
SETTINGS = dict(instrumentType="EQUITY", region="USA", universe="TOP3000", delay=1, decay=0,
                neutralization="SUBINDUSTRY", truncation=0.08, pasteurization="ON", unitHandling="VERIFY",
                nanHandling="OFF", language="FASTEXPR", visualization=False)
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))
lock = threading.Lock()


def req(method, path, body=None, headers=None):
    """Returns (status, headers, parsed-json-or-text). Retries 429 using Retry-After."""
    url = path if path.startswith("http") else API + path
    data = json.dumps(body).encode() if body is not None else None
    h = {"Content-Type": "application/json", **(headers or {})}
    while True:
        try:
            with opener.open(urllib.request.Request(url, data, h, method=method), timeout=60) as r:
                status, hdrs, raw = r.status, r.headers, r.read().decode()
        except urllib.error.HTTPError as e:
            status, hdrs, raw = e.code, e.headers, e.read().decode()
        if status == 429:
            time.sleep(float(hdrs.get("Retry-After") or 10))
            continue
        try:
            return status, hdrs, json.loads(raw) if raw else None
        except ValueError:
            return status, hdrs, raw


def login():
    email, pw = os.environ.get("WQ_EMAIL"), os.environ.get("WQ_PASSWORD")
    if (not email or not pw) and os.name == "nt":  # setx values reach only new processes; read them from the registry
        import winreg
        def get(name):
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
                    return winreg.QueryValueEx(k, name)[0]
            except FileNotFoundError:
                return None
        email, pw = email or get("WQ_EMAIL"), pw or get("WQ_PASSWORD")
    if not email or not pw:
        sys.exit("Set WQ_EMAIL and WQ_PASSWORD env vars.")
    auth = "Basic " + base64.b64encode(f"{email}:{pw}".encode()).decode()
    s, h, b = req("POST", "/authentication", headers={"Authorization": auth})
    if s == 401 and h.get("WWW-Authenticate") == "persona":  # biometric check
        url = API + h["Location"]
        print("BIOMETRIC: open and complete, waiting 5 min:", url, flush=True)
        for _ in range(30):
            time.sleep(10)
            if req("POST", url)[0] == 201:
                return
        sys.exit("Biometric check not completed.")
    if s != 201:
        sys.exit(f"Login failed: {s} {b}")


def fields(dataset, lo=450, hi=650):
    out, off, total = [], 0, 1
    while off < total:
        s, _, b = req("GET", f"/data-fields?instrumentType=EQUITY&region=USA&delay=1&universe=TOP3000"
                             f"&dataset.id={dataset}&limit=50&offset={off}")
        if s != 200:
            time.sleep(3)
            continue
        total, off = b["count"], off + 50
        out += b["results"]
    for f in sorted(out, key=lambda f: -f["coverage"]):
        if f["type"] == "MATRIX" and lo <= f["alphaCount"] <= hi:
            print(f["id"], f["alphaCount"], f["coverage"], sep="\t")


def summary(alpha_id):
    is_ = req("GET", f"/alphas/{alpha_id}")[2]["is"]
    fails = [f"{c['name']}:{c.get('value')}/{c.get('limit')}" for c in is_["checks"] if c["result"] == "FAIL"]
    pend = [c["name"] for c in is_["checks"] if c["result"] == "PENDING"]
    return is_, fails, pend


def sim_one(line):
    expr, _, extra = line.partition("||")
    expr = expr.strip()
    settings = {**SETTINGS, **(json.loads(extra) if extra.strip() else {})}
    s, h, b = req("POST", "/simulations", {"type": "REGULAR", "settings": settings, "regular": expr})  # req waits out 429 slot-busy
    if s != 201:
        row = ["POST_ERR", str(s), str(b)[:150], "", "", expr]
    else:
        loc = h["Location"]
        while True:
            _, ph, p = req("GET", loc)
            if isinstance(p, dict) and p.get("alpha"):
                is_, fails, _ = summary(p["alpha"])
                ok = "PASS" if not fails else "fail"
                row = [ok, is_["sharpe"], is_["fitness"], is_["turnover"], p["alpha"], expr,
                       json.dumps({k: v for k, v in settings.items() if SETTINGS.get(k) != v}), ";".join(fails)]
                break
            if isinstance(p, dict) and p.get("status") in ("ERROR", "FAIL"):
                row = ["SIM_ERR", "", "", "", "", expr, "", str(p.get("message"))[:150]]
                break
            time.sleep(float(ph.get("Retry-After") or 5))
    line_out = "\t".join(map(str, row))
    with lock:
        print(line_out, flush=True)
        with open("brain_results.tsv", "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d\t") + line_out + "\n")


def submit(alpha_id):
    req("POST", f"/alphas/{alpha_id}/submit")
    for _ in range(60):
        s, h, b = req("GET", f"/alphas/{alpha_id}/submit")
        if s == 200 and b:
            break
        time.sleep(float(h.get("Retry-After") or 5))
    a = req("GET", f"/alphas/{alpha_id}")[2]
    print(alpha_id, a["status"], a.get("dateSubmitted"))


if __name__ == "__main__":
    cmd, args = sys.argv[1], sys.argv[2:]
    login()
    if cmd == "fields":
        fields(args[0], *map(int, args[1:3]))
    elif cmd == "sim":
        ideas = [l for l in open(args[0], encoding="utf-8").read().splitlines() if l.strip() and not l.startswith("#")]
        with ThreadPoolExecutor(3) as pool:  # ponytail: 3 = new-account slot limit; raise if the account gets more
            list(pool.map(sim_one, ideas))
    elif cmd == "check":
        is_, fails, pend = summary(args[0])
        print(is_["sharpe"], is_["fitness"], is_["turnover"], "FAIL:" + ";".join(fails), "PENDING:" + ";".join(pend))
    elif cmd == "submit":
        submit(args[0])
    elif cmd == "score":
        c = next(c for c in req("GET", "/competitions?limit=50")[2]["results"] if c["id"] == "challenge")
        lb = c["leaderboard"]
        print("score", lb["score"], "rank", lb["rank"], "level", lb["level"], "alphas", lb["alphas"])
