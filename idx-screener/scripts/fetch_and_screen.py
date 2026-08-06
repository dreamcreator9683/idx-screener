import json
import datetime as dt
from pathlib import Path

import pandas as pd
import yfinance as yf

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
TICKERS_FILE = DATA_DIR / "tickers.csv"
OUTPUT_FILE = DATA_DIR / "screened.json"

LOOKBACK_DAYS = 90
VOL_AVG_WINDOW = 15      # rata-rata volume 15 hari
VOL_SPIKE_MULT = 2.0     # ambang volume spike (2x)
ATR_WINDOW = 14
DROP_THRESHOLD = -0.07   # candle "panic drop" minimal -7% dalam sehari
REBOUND_LOOKBACK = 5     # cari drop dalam 5 hari terakhir
RR_RATIO = 2.0           # rasio risk:reward untuk take profit


def load_tickers() -> list[str]:
    df = pd.read_csv(TICKERS_FILE)
    return [f"{str(t).strip().upper()}.JK" for t in df["symbol"]]


def true_range(df: pd.DataFrame) -> pd.Series:
    prev_close = df["Close"].shift(1)
    return pd.concat([
        df["High"] - df["Low"],
        (df["High"] - prev_close).abs(),
        (df["Low"] - prev_close).abs(),
    ], axis=1).max(axis=1)


def analyze_dataframe(symbol: str, df: pd.DataFrame) -> dict | None:
    df = df.dropna(how="all")
    if len(df) < ATR_WINDOW + REBOUND_LOOKBACK + 2:
        return None

    df = df.copy()
    df["ret"] = df["Close"].pct_change()
    df["vol_avg15"] = df["Volume"].shift(1).rolling(VOL_AVG_WINDOW).mean()
    df["tr"] = true_range(df)
    df["atr14"] = df["tr"].rolling(ATR_WINDOW).mean()

    last, prev = df.iloc[-1], df.iloc[-2]
    price = float(last["Close"])
    volume = float(last["Volume"])
    vol_avg15 = float(last["vol_avg15"]) if pd.notna(last["vol_avg15"]) else None
    atr14 = float(last["atr14"]) if pd.notna(last["atr14"]) else None

    # --- Daftar 2: volume spike ---
    is_volume_spike = bool(vol_avg15 and volume >= VOL_SPIKE_MULT * vol_avg15)

    # --- Daftar 1: gaya Kotegawa (panic drop -> reversal candle -> volume naik) ---
    recent = df.iloc[-(REBOUND_LOOKBACK + 1):-1]
    had_panic_drop = bool((recent["ret"] <= DROP_THRESHOLD).any())
    is_reversal_candle = bool(last["Close"] > prev["Close"] and last["Close"] > prev["High"])
    volume_confirms = bool(vol_avg15 and volume > vol_avg15)
    is_kotegawa = had_panic_drop and is_reversal_candle and volume_confirms

    result = {
        "symbol": symbol.replace(".JK", ""),
        "price": round(price, 2),
        "volume": int(volume),
        "vol_avg15": round(vol_avg15, 0) if vol_avg15 else None,
        "vol_ratio": round(volume / vol_avg15, 2) if vol_avg15 else None,
        "atr14": round(atr14, 2) if atr14 else None,
        "in_kotegawa_list": is_kotegawa,
        "in_volume_spike_list": is_volume_spike,
    }

    if (is_kotegawa or is_volume_spike) and atr14:
        entry = price
        stop_loss = round(entry - 1.5 * atr14, 2)
        risk = entry - stop_loss
        take_profit = round(entry + RR_RATIO * risk, 2)
        result.update({
            "entry": entry,
            "stop_loss": stop_loss,
            "take_profit": take_profit,
            "risk_reward": RR_RATIO,
        })

    return result


def main():
    tickers = load_tickers()
    print(f"Downloading data for {len(tickers)} tickers...")

    raw = yf.download(
        tickers=tickers,
        period=f"{LOOKBACK_DAYS}d",
        interval="1d",
        group_by="ticker",
        threads=True,
        progress=False,
        auto_adjust=False,
    )

    results = []
    for symbol in tickers:
        try:
            df = raw[symbol] if len(tickers) > 1 else raw
        except (KeyError, TypeError):
            continue
        r = analyze_dataframe(symbol, df)
        if r:
            results.append(r)

    kotegawa_list = [r for r in results if r["in_kotegawa_list"]]
    volume_list = [r for r in results if r["in_volume_spike_list"]]

    def score(r):
        both = r["in_kotegawa_list"] and r["in_volume_spike_list"]
        return (0 if both else 1, -(r["vol_ratio"] or 0))

    recommended = sorted(
        [r for r in results if r["in_kotegawa_list"] or r["in_volume_spike_list"]],
        key=score,
    )[:10]

    output = {
        "updated_at": dt.datetime.utcnow().isoformat() + "Z",
        "total_screened": len(results),
        "kotegawa_list": kotegawa_list,
        "volume_spike_list": volume_list,
        "recommended": recommended,
    }

    DATA_DIR.mkdir(exist_ok=True)
    OUTPUT_FILE.write_text(json.dumps(output, indent=2))
    print(f"Done. {len(recommended)} stocks recommended.")


if __name__ == "__main__":
    main()
