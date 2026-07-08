"""시총 스크리너(전 종목) 테스트.

FDR 네트워크 없이, 유니버스를 주입해 시총 구간 분류·정렬·페이지네이션 로직만
검증한다.
"""
from __future__ import annotations

import app.screener as screener


def _fake_universe(n=350):
    """시총 내림차순 + 순위/구간이 매겨진 가짜 유니버스."""
    rows = []
    for i in range(n):
        rank = i + 1
        rows.append({
            "code": f"{rank:06d}", "name": f"종목{rank}", "market": "KOSPI",
            "marcap": float((n - i) * 1_000_000_000), "price": 10000.0,
            "change_pct": float((i % 7) - 3), "amount": float((n - i) * 1000),
            "sector": None, "rank": rank, "tier": screener._tier_of(rank),
        })
    return rows, "2026-07-08"


def _patch(monkeypatch, n=350):
    monkeypatch.setattr(screener, "_universe", lambda market: _fake_universe(n))


def test_tier_bounds():
    assert screener._tier_of(1) == "large"
    assert screener._tier_of(100) == "large"
    assert screener._tier_of(101) == "mid"
    assert screener._tier_of(300) == "mid"
    assert screener._tier_of(301) == "small"


def test_tier_counts_and_filter(monkeypatch):
    _patch(monkeypatch, n=350)
    resp = screener.screen(market="KOSPI", tier="mid", limit=1000)
    assert resp.tier_counts == {"all": 350, "large": 100, "mid": 200, "small": 50}
    assert resp.total == 200
    assert all(it.tier == "mid" for it in resp.items)


def test_default_sorted_by_marcap_desc(monkeypatch):
    _patch(monkeypatch)
    resp = screener.screen(market="KOSPI", tier="all", limit=5)
    caps = [it.marcap for it in resp.items]
    assert caps == sorted(caps, reverse=True)
    assert resp.items[0].rank == 1


def test_sort_by_change(monkeypatch):
    _patch(monkeypatch)
    resp = screener.screen(market="KOSPI", sort="change", limit=5)
    chgs = [it.change_pct for it in resp.items]
    assert chgs == sorted(chgs, reverse=True)


def test_pagination(monkeypatch):
    _patch(monkeypatch)
    page1 = screener.screen(market="KOSPI", tier="all", limit=10, offset=0)
    page2 = screener.screen(market="KOSPI", tier="all", limit=10, offset=10)
    assert len(page1.items) == 10 and len(page2.items) == 10
    assert page1.items[0].rank == 1
    assert page2.items[0].rank == 11
    assert page1.total == 350
