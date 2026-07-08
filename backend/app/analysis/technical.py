"""차트 분석 — 기술적 지표 + 매수/매도/관망 시그널 (룰 기반).

지표 계산은 ``ta`` 라이브러리(pandas 기반)로 한다. 시그널은 MA 배열·종가 위치·
MACD·RSI·볼린저 위치를 점수화해 합산하는 룰로 산출한다(ML 아님).
"""
from __future__ import annotations

import math

import pandas as pd
from ta.momentum import RSIIndicator
from ta.trend import MACD
from ta.volatility import BollingerBands

from app.models import (
    ChartPoint,
    OHLCVSeries,
    Technical,
    TechnicalIndicators,
    TechnicalSignal,
)

# 시그널 임계값
_RSI_OVERSOLD = 30
_RSI_OVERBOUGHT = 70
_BB_LOW = 20
_BB_HIGH = 80
_BUY_SCORE = 2
_SELL_SCORE = -2
# 차트 시리즈는 최근 N개로 제한
_SERIES_LIMIT = 120


def _last(series: pd.Series) -> float | None:
    """시리즈의 마지막 유효값을 float 또는 None으로 반환한다."""
    if series is None or len(series) == 0:
        return None
    val = series.iloc[-1]
    if val is None or (isinstance(val, float) and math.isnan(val)):
        return None
    return round(float(val), 4)


def analyze_technical(series: OHLCVSeries) -> Technical:
    """OHLCV 시계열 → 기술적 지표 + 매수/매도/관망 시그널."""
    if not series.bars:
        raise LookupError(f"{series.ticker} OHLCV 데이터가 비어 있습니다")

    df = pd.DataFrame(
        {
            "date": [b.date for b in series.bars],
            "open": [float(b.open) for b in series.bars],
            "high": [float(b.high) for b in series.bars],
            "low": [float(b.low) for b in series.bars],
            "close": [float(b.close) for b in series.bars],
            "volume": [float(b.volume) for b in series.bars],
        }
    )
    close = df["close"]

    ma5 = close.rolling(5).mean()
    ma20 = close.rolling(20).mean()
    ma60 = close.rolling(60).mean()
    rsi = RSIIndicator(close, window=14).rsi()
    macd = MACD(close)
    macd_line, macd_sig = macd.macd(), macd.macd_signal()
    bb = BollingerBands(close, window=20, window_dev=2)
    bb_h, bb_m, bb_l = bb.bollinger_hband(), bb.bollinger_mavg(), bb.bollinger_lband()
    vol_avg20 = df["volume"].rolling(20).mean()

    ind = TechnicalIndicators(
        ma5=_last(ma5),
        ma20=_last(ma20),
        ma60=_last(ma60),
        rsi=_last(rsi),
        macd=_last(macd_line),
        macd_signal=_last(macd_sig),
        bb_upper=_last(bb_h),
        bb_middle=_last(bb_m),
        bb_lower=_last(bb_l),
        bb_position=_bb_position(_last(close), _last(bb_l), _last(bb_h)),
        volume=_last(df["volume"]),
        volume_avg20=_last(vol_avg20),
    )
    signal, reasons = decide_signal(ind, last_close=_last(close))

    points = _chart_series(df, ma20, ma60)
    return Technical(indicators=ind, signal=signal, reasons=reasons, series=points)


def _bb_position(close: float | None, lo: float | None, hi: float | None) -> float | None:
    if close is None or lo is None or hi is None or hi == lo:
        return None
    pos = (close - lo) / (hi - lo) * 100
    return round(min(100.0, max(0.0, pos)), 1)  # 밴드 밖이면 0~100으로 클램프


def decide_signal(
    ind: TechnicalIndicators, last_close: float | None
) -> tuple[TechnicalSignal, list[str]]:
    """지표 조합을 점수화해 시그널을 산출한다(가중치 동일)."""
    score = 0
    reasons: list[str] = []

    # MA 배열 (정배열/역배열)
    if ind.ma5 is not None and ind.ma20 is not None and ind.ma60 is not None:
        if ind.ma5 > ind.ma20 > ind.ma60:
            score += 1
            reasons.append("이동평균 정배열 (MA5>MA20>MA60) → 강세")
        elif ind.ma5 < ind.ma20 < ind.ma60:
            score -= 1
            reasons.append("이동평균 역배열 (MA5<MA20<MA60) → 약세")

    # 종가 vs MA20
    if last_close is not None and ind.ma20 is not None:
        if last_close > ind.ma20:
            score += 1
            reasons.append("종가가 MA20 위 (지지)")
        else:
            score -= 1
            reasons.append("종가가 MA20 아래 (저항)")

    # MACD
    if ind.macd is not None and ind.macd_signal is not None:
        if ind.macd > ind.macd_signal:
            score += 1
            reasons.append("MACD가 시그널선 위 (매수 우위)")
        else:
            score -= 1
            reasons.append("MACD가 시그널선 아래 (매도 우위)")

    # RSI
    if ind.rsi is not None:
        if ind.rsi < _RSI_OVERSOLD:
            score += 1
            reasons.append(f"RSI {ind.rsi} 과매도 → 반등 기대")
        elif ind.rsi > _RSI_OVERBOUGHT:
            score -= 1
            reasons.append(f"RSI {ind.rsi} 과매수 → 조정 경계")

    # 볼린저 위치
    if ind.bb_position is not None:
        if ind.bb_position < _BB_LOW:
            score += 1
            reasons.append(f"볼린저 하단권 ({ind.bb_position}%)")
        elif ind.bb_position > _BB_HIGH:
            score -= 1
            reasons.append(f"볼린저 상단권 ({ind.bb_position}%)")

    if not reasons:
        reasons.append("지표를 계산할 데이터가 부족합니다")
        return TechnicalSignal.HOLD, reasons
    if score >= _BUY_SCORE:
        return TechnicalSignal.BUY, reasons
    if score <= _SELL_SCORE:
        return TechnicalSignal.SELL, reasons
    return TechnicalSignal.HOLD, reasons


def _chart_series(df: pd.DataFrame, ma20: pd.Series, ma60: pd.Series) -> list[ChartPoint]:
    chart_df = df.assign(ma20=ma20, ma60=ma60).tail(_SERIES_LIMIT)
    points: list[ChartPoint] = []
    for _, row in chart_df.iterrows():
        points.append(
            ChartPoint(
                date=row["date"],
                open=round(float(row["open"]), 4),
                high=round(float(row["high"]), 4),
                low=round(float(row["low"]), 4),
                close=round(float(row["close"]), 4),
                volume=float(row["volume"]),
                ma20=None if math.isnan(row["ma20"]) else round(float(row["ma20"]), 4),
                ma60=None if math.isnan(row["ma60"]) else round(float(row["ma60"]), 4),
            )
        )
    return points
