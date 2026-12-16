"""公開されている基準価額・VIX・BTC・円相場を取ってきて prices.json に書き出す。
個人の金額は一切扱わない（銘柄の一覧は funds.json）。"""
import csv, io, json, re, sys, time, urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UA = {"User-Agent": "Mozilla/5.0 (price-fetcher)"}
KEEP = 300  # 200日線とRSIに足りる日数

def get(url, timeout=30):
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                return r.read()
        except Exception as e:
            err = e
            time.sleep(3)
    raise err

def fund(f):
    url = ("https://toushin-lib.fwg.ne.jp/FdsWeb/FDST030000/csv-file-download"
           f"?isinCd={f['isin']}&associFundCd={f['code']}")
    text = get(url).decode("cp932")
    rows = []
    for r in list(csv.reader(io.StringIO(text)))[1:]:
        m = re.match(r"(\d+)年(\d+)月(\d+)日", r[0] if r else "")
        if m and r[1].strip():
            rows.append([f"{int(m[1]):04d}-{int(m[2]):02d}-{int(m[3]):02d}", float(r[1])])
    if not rows:
        raise ValueError("no rows")
    ath = max(rows, key=lambda x: x[1])
    return {"name": f["name"], "official": f.get("official", ""), "date": rows[-1][0],
            "nav": rows[-1][1], "ath": ath[1], "athDate": ath[0], "hist": rows[-KEEP:]}

def main():
    out_path = ROOT / "prices.json"
    old = json.loads(out_path.read_text("utf-8")) if out_path.exists() else {}
    out = {"updated": datetime.now(timezone(timedelta(hours=9))).strftime("%Y-%m-%d %H:%M"),
           "funds": {}, "vix": old.get("vix", []), "btc": old.get("btc"), "usdjpy": old.get("usdjpy")}
    for f in json.loads((ROOT / "funds.json").read_text("utf-8")):
        try:
            out["funds"][f["code"]] = fund(f)
        except Exception as e:
            print("fund failed", f["name"], e, file=sys.stderr)
            if f["code"] in old.get("funds", {}):
                out["funds"][f["code"]] = old["funds"][f["code"]]
    try:
        lines = get("https://fred.stlouisfed.org/graph/fredgraph.csv?id=VIXCLS").decode().splitlines()[1:]
        out["vix"] = [[d, float(v)] for d, v in (l.split(",") for l in lines) if v not in (".", "")][-60:]
    except Exception as e:
        print("vix failed", e, file=sys.stderr)
    try:
        j = json.loads(get("https://api.coingecko.com/api/v3/simple/price?ids=bitcoin&vs_currencies=jpy"))
        out["btc"] = {"jpy": j["bitcoin"]["jpy"], "at": out["updated"]}
    except Exception as e:
        print("btc failed", e, file=sys.stderr)
    try:
        j = json.loads(get("https://api.frankfurter.dev/v1/latest?base=USD&symbols=JPY"))
        out["usdjpy"] = {"rate": j["rates"]["JPY"], "date": j["date"]}
    except Exception as e:
        print("usdjpy failed", e, file=sys.stderr)
    out_path.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), "utf-8")
    print("ok", len(out["funds"]), "funds")

if __name__ == "__main__":
    main()
