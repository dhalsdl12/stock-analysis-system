"""종합 리포트 API seam 테스트.

어댑터에 픽스처를 주입한 상태에서 "종목 코드 + 시장 구분 → 리포트 내용"을
검증한다. 내부 함수 호출 순서나 사적 상태가 아니라 외부에서 관찰 가능한
동작(리포트 JSON)만 본다.
"""
from __future__ import annotations


def test_report_returns_identity_and_price(client):
    resp = client.get("/api/report", params={"ticker": "005930", "market": "KRX"})

    assert resp.status_code == 200
    data = resp.json()

    assert data["identity"] == {"ticker": "005930", "name": "삼성전자", "market": "KRX"}
    assert data["current_price"] == 70000
    assert data["currency"] == "KRW"
    assert data["as_of"] == "2026-06-24"


def test_report_sections_are_empty_in_skeleton(client):
    # 이후 슬라이스(#3~#7)에서 채워질 영역은 워킹 스켈레톤에서 비어 있다.
    data = client.get("/api/report", params={"ticker": "005930", "market": "KRX"}).json()

    assert data["financials"] is None
    assert data["technical"] is None
    assert data["news"] is None
    assert data["targets"] is None
    assert data["recommendation"] is None


def test_unknown_ticker_returns_404(client):
    resp = client.get("/api/report", params={"ticker": "999999", "market": "KRX"})

    assert resp.status_code == 404


def test_market_defaults_to_krx(client):
    resp = client.get("/api/report", params={"ticker": "005930"})

    assert resp.status_code == 200
    assert resp.json()["identity"]["market"] == "KRX"
