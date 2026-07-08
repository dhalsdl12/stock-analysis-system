"""목표가 / 손절 라인 자동 제안 (#6).

차트 데이터가 있으면 **기술적 지지·저항선** 기반으로 종목별 목표가·손절가를
산출한다(룰 기반, ML 가격예측 아님):

- 목표가 = 현재가 위 가장 가까운 **저항선** (최근 고점 / 볼린저 상단).
- 손절가 = 현재가 아래 가장 가까운 **지지선** (MA20·MA60 / 볼린저 하단 / 최근 저점).
- 마땅한 레벨이 없으면(신고가 등) **변동성(ATR)** 기반으로 대체.

차트 데이터가 없으면 설정값(기대수익률·허용손실률) 기반 룰로 폴백한다.
"""
from __future__ import annotations

from app.models import Targets

# 폴백(차트 데이터 없음)용 설정값.
DEFAULT_EXPECTED_RETURN = 15.0  # %
DEFAULT_MAX_LOSS = 8.0          # %

_LOOKBACK = 60      # 지지·저항 탐색 구간(거래일)
_ATR_WINDOW = 14
_MIN_GAP = 0.02     # 현재가 대비 최소 ±2% 는 벌어져야 유효 레벨로 본다


def _atr(series) -> float:
    """True Range 평균(변동성). series 는 open/high/low/close 를 가진 봉 목록."""
    trs = []
    for i in range(1, len(series)):
        h, low, prev_close = series[i].high, series[i].low, series[i - 1].close
        trs.append(max(h - low, abs(h - prev_close), abs(low - prev_close)))
    tail = trs[-_ATR_WINDOW:]
    return sum(tail) / len(tail) if tail else 0.0


def suggest_targets(
    current_price: float,
    technical=None,
    expected_return: float = DEFAULT_EXPECTED_RETURN,
    max_loss: float = DEFAULT_MAX_LOSS,
) -> Targets:
    """목표가·손절가를 산출한다. 차트가 있으면 지지·저항 기반, 없으면 설정값 룰."""
    if current_price is None or current_price <= 0:
        raise LookupError("목표가 산출에 유효한 현재가가 필요합니다")

    series = technical.series if (technical and technical.series) else []
    if len(series) >= 20:
        return _from_levels(current_price, series, technical.indicators)
    return _from_config(current_price, expected_return, max_loss)


def _pack(current_price, target, stop, method, target_basis, stop_basis, reasons) -> Targets:
    target, stop = round(target, 2), round(stop, 2)
    upside = round((target / current_price - 1) * 100, 2)
    downside = round((stop / current_price - 1) * 100, 2)
    rr = round(upside / abs(downside), 2) if downside else 0.0
    return Targets(
        target_price=target,
        stop_loss=stop,
        expected_return=upside,
        max_loss=abs(downside),
        upside_pct=upside,
        downside_pct=downside,
        risk_reward=rr,
        method=method,
        target_basis=target_basis,
        stop_basis=stop_basis,
        reasons=reasons + [f"기대 손익비 {rr} : 1 (상승 {upside:g}% / 하락 {abs(downside):g}%)"],
    )


def _from_levels(current_price, series, ind) -> Targets:
    """기술적 지지·저항선 기반 목표가/손절가."""
    window = series[-_LOOKBACK:]
    recent_high = max(b.high for b in window)
    recent_low = min(b.low for b in window)
    atr = _atr(series)

    # 목표가 = 현재가 위 가장 가까운 저항선. 변동성(ATR) 레벨도 후보에 넣어,
    # 차트 저항이 너무 멀면(신고가 등) 현실적인 변동성 기반 목표로 수렴시킨다.
    resistances = [("최근 고점", recent_high)]
    if ind and ind.bb_upper:
        resistances.append(("볼린저 상단", ind.bb_upper))
    if atr > 0:
        resistances.append(("변동성(ATR)", current_price + 3 * atr))
    above = [(lbl, v) for lbl, v in resistances if v and v > current_price * (1 + _MIN_GAP)]
    target_basis, target = (
        min(above, key=lambda x: x[1]) if above else ("기본치", current_price * 1.10)
    )

    # 손절가 = 현재가 아래 가장 가까운 지지선(+ 변동성 레벨). 가까운 레벨을 택해
    # 60일 저점처럼 너무 먼 손절이 잡히지 않게 한다.
    supports = []
    if ind and ind.ma20:
        supports.append(("MA20", ind.ma20))
    if ind and ind.ma60:
        supports.append(("MA60", ind.ma60))
    if ind and ind.bb_lower:
        supports.append(("볼린저 하단", ind.bb_lower))
    supports.append(("최근 저점", recent_low))
    if atr > 0:
        supports.append(("변동성(ATR)", current_price - 2 * atr))
    below = [(lbl, v) for lbl, v in supports if v and v < current_price * (1 - _MIN_GAP)]
    stop_basis, stop = (
        max(below, key=lambda x: x[1]) if below else ("기본치", current_price * 0.92)
    )

    reasons = [
        f"목표가 = {target_basis} 저항선 {round(target):,}원",
        f"손절가 = {stop_basis} 지지선 {round(stop):,}원",
    ]
    return _pack(current_price, target, stop, "지지·저항 분석", target_basis, stop_basis, reasons)


def _from_config(current_price, expected_return, max_loss) -> Targets:
    """차트 데이터가 없을 때: 현재가 × 설정 비율."""
    target = current_price * (1 + expected_return / 100)
    stop = current_price * (1 - max_loss / 100)
    reasons = [
        f"목표가 = 현재가 × (1 + 기대수익률 {expected_return:g}%) = {round(target):,}원",
        f"손절 = 현재가 × (1 − 허용손실률 {max_loss:g}%) = {round(stop):,}원",
    ]
    return _pack(
        current_price, target, stop, "기대수익률 룰(차트 없음)", "기대수익률", "허용손실률", reasons
    )
