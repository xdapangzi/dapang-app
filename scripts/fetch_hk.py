import re, json, subprocess, time, os
BASE = "https://2026kj.zkclhb.com:2025/"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"

def fetch(page):
    out = "/tmp/hk_%s" % page.replace(".", "_")
    r = subprocess.run([
        "curl","-s","-k","--max-time","40",
        "-H","Referer: "+BASE,
        "-H","Accept: text/html,application/xhtml+xml",
        "-H","Accept-Language: zh-CN,zh;q=0.9",
        "-A",UA,"-o",out+".html","-w","%{http_code}",BASE+page
    ], capture_output=True, text=True)
    code = r.stdout.strip()
    try:
        html = open(out+".html",encoding="utf-8",errors="ignore").read()
    except Exception:
        html = ""
    return code, html

dt_re = re.compile(r"<dt>\s*<b>(\d+)</b>\s*期\s*\(开奖时间:\s*(\d{4}-\d{2}-\d{2})\s*\)\s*</dt>(.*?)</dl>", re.S)
ball_re = re.compile(r'<div class="ball"[^>]*data-name="([鼠牛虎兔龙蛇马羊猴鸡狗猪])"[^>]*>.*?<span[^>]*>(\d{1,2})</span>', re.S)

def parse(html):
    rows=[]
    for m in dt_re.finditer(html):
        issue, date, block = m.group(1), m.group(2), m.group(3)
        balls = ball_re.findall(block)
        if len(balls) < 7: continue
        zs=[b[0] for b in balls[:7]]; ns=[int(b[1]) for b in balls[:7]]
        rows.append({"i":int(issue),"d":date,"n":ns,"z":zs,"s":zs[6],"sn":ns[6]})
    return rows

pages=["hk.html","hk1.html","hk2.html","20251.html","20241.html","20231.html","20221.html","20211.html","20201.html"]
allrows={}
for pg in pages:
    code,html=fetch(pg)
    if code!="200":
        time.sleep(3); code,html=fetch(pg)
    rows=parse(html)
    print(pg,"HTTP",code,"期数",len(rows), (rows[0]["d"]+"~"+rows[-1]["d"]) if rows else "-")
    for r in rows: allrows[r["d"]]=r

data=sorted(allrows.values(), key=lambda r:r["d"], reverse=True)
print("总期数",len(data))
print("最新",data[0] if data else None)
print("最早",data[-1] if data else None)
json.dump(data, open("/tmp/draws_hk.json","w",encoding="utf-8"), ensure_ascii=False, separators=(",",":"))
print("KB", round(os.path.getsize("/tmp/draws_hk.json")/1024,1))
