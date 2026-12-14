import os, json, requests
import yfinance as yf
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

groups = {"Asia/Seoul": ["005930.KS","000660.KS","035420.KS","035720.KS","005380.KS"], "America/New_York": ["NVDA","TSLA","AAPL","AMD","MSFT","QQQ"]}
test = os.getenv("TEST_MODE") == "true"
alerts = []
for zone, symbols in groups.items():
    now = datetime.now(ZoneInfo(zone))
    minute = now.hour*60+now.minute
    start,end = (540,930) if zone=="Asia/Seoul" else (570,960)
    if not test and (now.weekday()>=5 or not start<=minute<end):
        continue
    for symbol in symbols:
        try:
            df = yf.Ticker(symbol).history(period="5d", interval="5m")
            if len(df)<21: continue
            last = df.iloc[-1]
            age = (datetime.now(timezone.utc)-df.index[-1].to_pydatetime()).total_seconds()/60
            if age>20 or age<0: continue
            base = df.Volume.iloc[-21:-1].mean()
            ratio = last.Volume/base if base>0 else 0
            change = (last.Close/df.Close.iloc[-2]-1)*100
            if change>=1 and ratio>=2:
                alerts.append(f"{symbol}: 5분 +{change:.2f}%, 거래량 {ratio:.1f}배")
        except Exception as exc:
            print(symbol, type(exc).__name__)
if test: alerts.insert(0,"HJ STOCK RADAR 연결 테스트")
if alerts:
    topic = "hj-radar-8c4e71f9b2d643a5a9f037ce612bd804"
    response = requests.post("https://ntfy.sh/"+topic, data="\n".join(alerts).encode("utf-8"), headers={"Title":"HJ Stock Radar"}, timeout=20)
    response.raise_for_status()
else:
    print("No signals")
