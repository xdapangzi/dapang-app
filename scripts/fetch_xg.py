import re, json, subprocess, time, datetime, sys

BASE = "https://xgc163.com"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"
HDR = ["-H", "Referer: https://xgc163.com/shell/", "-H", "Accept: application/json", "-H", "X-Site-Host: xgc163.com"]

def api(path, params=""):
    url = BASE + path + (("?" + params) if params else "")
    for i in range(4):
        r = subprocess.run(["curl", "-s", "-k", "--max-time", "30", "-A", UA] + HDR +
                           ["-w", "\n%{http_code}", url], capture_output=True, text=True)
        body, _, code = r.stdout.rpartition("\n")
        if code.strip() == "200":
            try:
                o = json.loads(body)
                if o.get("code") == 0:
                    return o["data"]
            except Exception:
                pass
        time.sleep(2)
    return None

allrows = {}
years_done = []
# 先拿 years
first = api("/api/site/draw-history", "lottery_type=crown&year=2026&page=1&limit=5")
years = first.get("years", [2026, 2025, 2024]) if first else [2026, 2025, 2024]
print("years:", years)

for y in years:
    page = 1
    got = 0
    while True:
        data = api("/api/site/draw-history", "lottery_type=crown&year=%s&page=%d&limit=400" % (y, page))
        if not data:
            print(y, "page", page, "FAIL"); break
        rows = data.get("list", [])
        total = data.get("total", 0)
        for r in rows:
            balls = r.get("balls", [])
            if len(balls) < 7:
                continue
            zs = [b["zodiac"] for b in balls[:7]]
            ns = [int(b["number"]) for b in balls[:7]]
            d = r.get("draw_date", "")[:10]
            if not d:
                continue
            issue = re.sub(r"\D", "", r.get("issue_no", ""))
            seq = issue[-3:] if len(issue) >= 3 else issue  # 当年期号序号，跟澳门口径一致
            allrows[d] = {"i": int(seq), "d": d, "n": ns, "z": zs, "s": zs[6], "sn": ns[6]}
            got += 1
        if page * 400 >= total or not rows:
            break
        page += 1
    print(y, "抓到", got, "期")
    years_done.append(y)

data = sorted(allrows.values(), key=lambda r: r["d"], reverse=True)
out = "/workspace/dapang/draws_xg.json"
json.dump(data, open(out, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
import os
print("总期数", len(data), "| KB", round(os.path.getsize(out)/1024, 1))
print("最新", data[0] if data else None)
print("最早", data[-1] if data else None)
