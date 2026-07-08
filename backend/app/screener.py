"""시총 스크리너 — 전 상장 종목을 시가총액 기준으로 나눠 보여준다.

FinanceDataReader(FDR)로 KOSPI/KOSDAQ 전 종목의 시총·현재가·등락률·거래대금을
일괄 조회한다(pykrx 전 종목 API는 이 환경에서 KRX 로그인 필요로 막혀 있어 FDR
사용). 전 종목을 실시간 점수화하는 건 비현실적이므로, 이 화면은 시총 구간
필터 + 정렬 + 페이지네이션까지만 하고, 깊은 합산 점수·시그널·목표가는 종목
클릭 시 종합 리포트(/api/report)에서 산출한다.
"""
from __future__ import annotations

import threading
import time

from app.models import ScreenerItem, ScreenerResponse

# KRX 대형/중형/소형주 정의(시총 순위 기반): 1~100 대형, 101~300 중형, 그 외 소형.
_TIER_BOUNDS = {"large": (1, 100), "mid": (101, 300), "small": (301, None)}
_CACHE_TTL = 600  # 초. FDR 일괄 조회는 무거우니 시장별로 캐시한다.
_cache: dict[str, tuple[float, list[dict], str]] = {}
_lock = threading.Lock()


def _tier_of(rank: int) -> str:
    if rank <= 100:
        return "large"
    if rank <= 300:
        return "mid"
    return "small"


def _fetch_market(market: str) -> tuple[list[dict], str]:
    """FDR로 한 시장(KOSPI/KOSDAQ) 전 종목을 조회해 시총 순위를 매긴다."""
    import FinanceDataReader as fdr  # 지연 임포트

    df = fdr.StockListing(market)
    as_of = time.strftime("%Y-%m-%d")
    rows: list[dict] = []
    for _, r in df.iterrows():
        marcap = r.get("Marcap")
        try:
            marcap = float(marcap)
        except (TypeError, ValueError):
            continue
        if marcap != marcap or marcap <= 0:  # NaN/0 제외(우선주·ETF 등 결측)
            continue
        try:
            price = float(r.get("Close"))
        except (TypeError, ValueError):
            continue
        rows.append(
            {
                "code": str(r["Code"]),
                "name": str(r["Name"]),
                "market": market,
                "marcap": marcap,
                "price": price,
                "change_pct": round(float(r.get("ChagesRatio") or 0.0), 2),
                "amount": float(r.get("Amount") or 0.0),
                "sector": None,
            }
        )
    return rows, as_of


def _universe(market: str) -> tuple[list[dict], str]:
    """시장 구분에 맞는 전 종목(시총 내림차순 + 순위). 캐시 사용.

    ``market`` 은 KOSPI / KOSDAQ / ALL.
    """
    market = market.upper()
    now = time.time()
    with _lock:
        hit = _cache.get(market)
        if hit and now - hit[0] < _CACHE_TTL:
            return hit[1], hit[2]

    if market == "ALL":
        kospi, as_of = _fetch_market("KOSPI")
        kosdaq, _ = _fetch_market("KOSDAQ")
        rows = kospi + kosdaq
    else:
        rows, as_of = _fetch_market(market)

    rows.sort(key=lambda x: x["marcap"], reverse=True)
    for i, row in enumerate(rows):
        row["rank"] = i + 1
        row["tier"] = _tier_of(i + 1)

    with _lock:
        _cache[market] = (now, rows, as_of)
    return rows, as_of


def screen(
    market: str = "KOSPI",
    tier: str = "all",
    sort: str = "marcap",
    limit: int = 30,
    offset: int = 0,
) -> ScreenerResponse:
    """전 종목을 시총 구간으로 나눠 정렬·페이지네이션해 돌려준다."""
    rows, as_of = _universe(market)

    tier_counts = {
        "all": len(rows),
        "large": sum(1 for r in rows if r["tier"] == "large"),
        "mid": sum(1 for r in rows if r["tier"] == "mid"),
        "small": sum(1 for r in rows if r["tier"] == "small"),
    }

    filtered = rows if tier == "all" else [r for r in rows if r["tier"] == tier]

    key = {"marcap": "marcap", "change": "change_pct", "amount": "amount"}.get(sort, "marcap")
    filtered = sorted(filtered, key=lambda r: r[key], reverse=True)

    total = len(filtered)
    page = filtered[offset : offset + limit]
    items = [ScreenerItem(**r) for r in page]
    return ScreenerResponse(
        items=items,
        total=total,
        tier_counts=tier_counts,
        offset=offset,
        limit=limit,
        as_of=as_of,
    )
