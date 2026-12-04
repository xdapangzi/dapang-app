import re, json, os, sys, subprocess, datetime, time

BASE = "https://2026kj.zkclhb.com:2025/"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
HDR = [
    "-H", "Referer: " + BASE,
    "-H", "Accept: text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "-H", "Accept-Language: zh-CN,zh;q=0.9,en;q=0.8",
]

DT = re.compile(r"<dt>\s*<b>(\d+)</b>\s*期\s*\(开奖时间:\s*(\d{4}-\d{2}-\d{2})\s*\)\s*</dt>(.*?)</dl>", re.S)
BALL = re.compile(r'<div class="ball"[^>]*data-name="([鼠牛虎兔龙蛇马羊猴鸡狗猪])"[^>]*>.*?<span[^>]*>(\d{1,2})</span>', re.S)

# 日常只抓首页；am1/am2、hk1/hk2 是只含最近 5 期的备用页，主页面抓空时兜底
MO_PAGES = ["am.html", "am2.html", "am1.html"]
HK_PAGES = ["hk.html", "hk2.html", "hk1.html"]
MO_FULL = ["am.html", "2025.html", "2024.html", "2023.html", "2022.html", "2021.html", "2020.html"]
HK_FULL = ["hk.html", "hk1.html", "hk2.html", "20251.html", "20241.html", "20231.html", "20221.html", "20211.html", "20201.html"]

LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "grab.log")


def log(msg):
    """每次运行都落盘，方便查自动任务到底跑没跑、抓到没（关键盲区）"""
    line = datetime.datetime.now().strftime("%m-%d %H:%M:%S") + " " + str(msg)
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass
    print(line)


def fetch(page, tries=4):
    """抓单页：超时 25s（原 45s 太长，慢站点会拖垮一次触发）、失败快速重试"""
    for i in range(tries):
        out = "/tmp/dl_%s" % page.replace(".", "_")
        r = subprocess.run(
            ["curl", "-s", "-k", "--max-time", "25", "-o", out] + HDR +
            ["-A", UA, "-w", "%{http_code}", BASE + page],
            capture_output=True, text=True)
        code = r.stdout.strip()[-3:]
        if code == "200":
            try:
                html = open(out, encoding="utf-8", errors="ignore").read()
                if len(html) > 2000:      # 正常开奖页都很大，短页面视为失败
                    return html
            except Exception:
                pass
        time.sleep(2)
    return ""


def parse(html):
    out = {}
    for m in DT.finditer(html):
        issue, date, block = m.group(1), m.group(2), m.group(3)
        balls = BALL.findall(block)
        if len(balls) < 7:
            continue
        zs = [b[0] for b in balls[:7]]
        ns = [int(b[1]) for b in balls[:7]]
        out[date] = {"i": int(issue), "d": date, "n": ns, "z": zs, "s": zs[6], "sn": ns[6]}
    return out


def grab(pages, today):
    """依次抓多个页面，任一页拿到数据就合并；全部抓空才算网络故障"""
    allrows = {}
    got_any = False
    for pg in pages:
        html = fetch(pg)
        rows = parse(html)
        if rows:
            got_any = True
        log("  抓取 %-10s 期数=%d 最新=%s" % (pg, len(rows), max(rows) if rows else "-"))
        # 先到先得：备用页是“最近几期”的另一种排版，号码可能重排，不能覆盖主页面
        for k, v in rows.items():
            allrows.setdefault(k, v)
        if today in allrows:
            break   # 已含今天，不必再抓备用页，省一次触发的时间
    return allrows, got_any


def merge(old, new):
    """已存在的日期一律保留旧记录，只补新期，历史数据永不被覆盖"""
    out = {r["d"]: r for r in old}
    added, clash = 0, 0
    for d, r in new.items():
        if d in out:
            o = out[d]
            if o.get("z") != r.get("z") or sorted(o.get("n") or []) != sorted(r.get("n") or []):
                clash += 1
                log("  ! 冲突保留旧数据 " + d)
            continue
        out[d] = r
        added += 1
    return sorted(out.values(), key=lambda r: r["d"], reverse=True), added, clash


def main():
    today = sys.argv[1] if len(sys.argv) > 1 else datetime.date.today().isoformat()
    force = "--force" in sys.argv
    deep = "--full" in sys.argv
    mo_pages = MO_FULL if deep else MO_PAGES
    hk_pages = HK_FULL if deep else HK_PAGES
    log("=== 开始 target=%s 模式=%s ===" % (today, "全量" if deep else "日常"))

    mo, mo_ok = grab(mo_pages, today)
    log("澳门最近=%s 含今日=%s" % (max(mo) if mo else "-", today in mo))

    if not mo_ok:
        # 所有页面都抓空 = 网络/源站故障，绝不能当成“没开奖”直接结束 —— 让下次触发继续重试
        log("RESULT=FETCH_FAIL 澳门所有页面抓空（网络故障），等下次触发重试")
        return 2
    if today not in mo and not force:
        log("RESULT=NOT_READY 源站还没有今天的期，等下次触发")
        return 1

    old_mo = json.load(open("/workspace/dapang/draws.json", encoding="utf-8"))
    new_mo, a1, c1 = merge(old_mo, mo)
    json.dump(new_mo, open("/workspace/dapang/draws.json", "w", encoding="utf-8"),
              ensure_ascii=False, separators=(",", ":"))
    log("澳门 %d -> %d 期（新增 %d 冲突 %d）" % (len(old_mo), len(new_mo), a1, c1))

    hk, hk_ok = grab(hk_pages, today)
    old_hk = json.load(open("/workspace/dapang/draws_hk.json", encoding="utf-8"))
    new_hk, a2, c2 = merge(old_hk, hk)
    json.dump(new_hk, open("/workspace/dapang/draws_hk.json", "w", encoding="utf-8"),
              ensure_ascii=False, separators=(",", ":"))
    log("香港 %d -> %d 期（新增 %d 冲突 %d）含今日=%s" %
        (len(old_hk), len(new_hk), a2, c2, today in hk))

    if a1 == 0 and a2 == 0:
        log("RESULT=NODATA 没有新期，无需上传")
        return 0

    log("RESULT=OK 抓到新期，请上传")
    return 0


if __name__ == "__main__":
    sys.exit(main())
