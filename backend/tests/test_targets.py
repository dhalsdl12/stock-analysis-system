"""목표가/손절(#6) 테스트.

- 차트 데이터가 있으면 지지·저항 분석 기반, 없으면 설정값 룰(폴백).
- 리포트 seam: 리포트에 목표가 영역이 채워짐.
"""
from __future__ import annotations

import pytest

from app.analysis.targets import suggest_targets
from app.analysis.technical import analyze_technical

from tests.conftest import make_ohlcv


def test_config_fallback_when_no_technical():
    # 차트 데이터 없음 → 현재가 × 설정 비율.
    t = suggest_targets(current_price=10000, expected_return=15, max_loss=8)
    assert t.target_price == 11500  # 10000 × 1.15
    assert t.stop_loss == 9200      # 10000 × 0.92
    assert t.method.startswith("기대수익률")


def test_config_values_and_risk_reward():
    t = suggest_targets(current_price=10000, expected_return=20, max_loss=10)
    assert t.upside_pct == 20
    assert t.downside_pct == -10
    assert t.risk_reward == 2.0  # 20 / 10
    assert t.reasons


def test_targets_from_support_resistance():
    # 차트가 있으면 지지·저항 분석: 목표가 > 현재가 > 손절가, 근거 레벨 명시.
    tech = analyze_technical(make_ohlcv("T", base=50000, trend=0.1, n=80))
    last_close = tech.series[-1].close
    t = suggest_targets(last_close, tech)
    assert t.method == "지지·저항 분석"
    assert t.target_price > last_close > t.stop_loss
    assert t.risk_reward > 0
    assert t.target_basis and t.stop_basis


def test_invalid_price_raises():
    with pytest.raises(LookupError):
        suggest_targets(current_price=0)


def test_report_includes_targets(client):
    targets = client.get("/api/report", params={"ticker": "005930"}).json()["targets"]
    assert targets is not None
    assert targets["target_price"] > targets["stop_loss"]
    assert targets["risk_reward"] > 0
    assert targets["method"]         # 산출 방식이 명시된다
    assert targets["target_basis"]   # 목표가 근거 레벨
