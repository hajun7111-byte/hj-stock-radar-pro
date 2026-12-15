import os
from collections import Counter
from datetime import datetime, timezone
from math import isclose, isfinite
from zoneinfo import ZoneInfo

import requests
import yfinance as yf

groups = {"Asia/Seoul": ["005930.KS","000660.KS","035420.KS","035720.KS","005380.KS"], "America/New_York": ["NVDA","TSLA","AAPL","AMD","MSFT","QQQ"]}


def evaluate(df, now, start, end):
    if len(df) < 21:
        return "insufficient_data", None
    stamps = df.index[-2:]
    if stamps.tz is None:
        return "missing_timezone", None
    previous, latest = (stamp.to_pydatetime() for stamp in stamps)
    age = (now.astimezone(timezone.utc) - latest.astimezone(timezone.utc)).total_seconds()
    if not 0 <= age <= 1200:
        return "stale_or_future", None
    bars = (previous.astimezone(now.tzinfo), latest.astimezone(now.tzinfo))
    if any(bar.date() != now.date() or not start <= bar.hour * 60 + bar.minute < end for bar in bars):
        return "outside_current_session", None
    if (latest - previous).total_seconds() != 300:
        return "not_five_minutes_apart", None
    close, prior_close, volume, base = map(float, (
        df.Close.iloc[-1], df.Close.iloc[-2], df.Volume.iloc[-1],
        df.Volume.iloc[-21:-1].mean(),
    ))
    if not all(isfinite(v) for v in (close, prior_close, volume, base)) or min(close, prior_close, base) <= 0 or volume < 0:
        return "invalid_data", None
    change = (close / prior_close - 1) * 100
    ratio = volume / base
    if (change < 5 and not isclose(change, 5, rel_tol=0, abs_tol=1e-9)) or ratio < 2:
        return "below_threshold", None
    return "signal", (change, ratio)


def main():
    test = os.getenv("TEST_MODE") == "true"
    dry_run = os.getenv("DRY_RUN") == "true"
    alerts = []
    for zone, symbols in groups.items():
        now = datetime.now(ZoneInfo(zone))
        minute = now.hour * 60 + now.minute
        start, end = (540, 930) if zone == "Asia/Seoul" else (570, 960)
        if now.weekday() >= 5 or not start <= minute < end:
            print(f"{zone}: outside_session")
            continue
        counts = Counter()
        for symbol in symbols:
            try:
                df = yf.Ticker(symbol).history(period="5d", interval="5m", timeout=10)
                reason, signal = evaluate(df, datetime.now(now.tzinfo), start, end)
            except Exception as exc:
                reason, signal = "data_error", None
                print(f"{zone} {symbol}: {type(exc).__name__}")
            counts[reason] += 1
            print(f"{zone} {symbol}: {reason}")
            if signal:
                change, ratio = signal
                alerts.append(f"{symbol}: 5분 +{change:.2f}%, 거래량 {ratio:.1f}배")
        evaluated = counts["signal"] + counts["below_threshold"]
        print(f"{zone}: evaluated={evaluated}/{len(symbols)}, {dict(counts)}")
    if test:
        alerts.insert(0, "HJ STOCK RADAR 연결 테스트")
    if dry_run:
        print(f"delivery=disabled (dry run), messages={len(alerts)}")
    elif alerts:
        topic = "hj-radar-8c4e71f9b2d643a5a9f037ce612bd804"
        response = requests.post("https://ntfy.sh/"+topic, data="\n".join(alerts).encode("utf-8"), headers={"Title":"HJ Stock Radar"}, timeout=20)
        response.raise_for_status()
        print(f"delivery=accepted, messages={len(alerts)}")
    else:
        print("delivery=not_attempted (no qualifying alert)")


if __name__ == "__main__":
    main()
