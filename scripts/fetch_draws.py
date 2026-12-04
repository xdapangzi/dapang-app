import re, json, subprocess, sys

BASE = "https://2026kj.zkclhb.com:2025/"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
REF = BASE

def fetch(page):
    out = "/tmp/pg_%s" % page.replace(".", "_")
    r = subprocess.run([
        "curl", "-s", "-k", "--max-time", "40",
        "-H", "Referer: " + REF,
        "-H", "Accept: text/html,application/xhtml+xml",
        "-H", "Accept-Language: zh-CN,zh;q=0.9",
        "-A", UA, "-o", out + ".html",
        "-w", "%{http_code}", BASE + page
    ], capture_output=True, text=True)
    code = r.stdout.strip()
    try:
        html = open(out + ".html", encoding="utf-8", errors="ignore").read()
    except Exception:
        html = ""
    return code, html

# 解析：<dt><b>335</b>期(开奖时间:2026-12-01)</dt> ... 7个ball
dt_re = re.compile(r"<dt>\s*<b>(\d+)</b>\s*期\s*\(开奖时间:\s*(\d{4}-\d{2}-\d{2})\s*\)\s*</dt>(.*?)</dl>", re.S)
ball_re = re.compile(r'<div class="ball"[^>]*data-name="([鼠牛虎兔龙蛇马羊猴鸡狗猪])"[^>]*>.*?<span class="[^"]*">(\d{1,2})</span>', re.S)

def parse(html):
    rows = []
    for m in dt_re.finditer(html):
        issue, date, block = m.group(1), m.group(2), m.group(3)
        balls = ball_re.findall(block)
        if len(balls) < 7:
            continue
        zs = [b[0] for b in balls[:7]]
        ns = [int(b[1]) for b in balls[:7]]
        rows.append({"i": int(issue), "d": date, "n": ns, "z": zs, "s": zs[6], "sn": ns[6]})
    return rows

pages = ["am.html", "2025.html", "2024.html", "2023.html", "2022.html", "2021.html", "2020.html"]
allrows = {}
import time
for pg in pages:
    code, html = fetch(pg)
    if code != "200":
        time.sleep(3); code, html = fetch(pg)
    rows = parse(html)
    print(pg, "HTTP", code, "期数", len(rows), rows[0]["d"] if rows else "-", "~", rows[-1]["d"] if rows else "-")
    for r in rows:
        allrows[r["d"]] = r

data = sorted(allrows.values(), key=lambda r: r["d"], reverse=True)
print("总期数", len(data))
print("最新", data[0] if data else None)
json.dump(data, open("/workspace/dapang/draws.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
import os
print("JSON大小 KB:", round(os.path.getsize("/workspace/dapang/draws.json")/1024, 1))
