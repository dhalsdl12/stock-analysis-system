"""메인 화면용 시장 지표 — 코스피·코스닥·환율·미국 지수.

FinanceDataReader 로 각 지수/환율의 최근 종가와 등락률을 가져온다. 지수마다
병렬로 조회하고 결과를 짧게 캐시한다. 개별 지표 실패는 건너뛴다(일부 실패가
전체를 막지 않는다).
"""
from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor

from app.models import IndicesResponse, MarketIndex

# (FDR 심볼, 표시명, 단위, 그룹)
_INDEX_DEFS = [
    ("KS11", "코스피", "pt", "국내"),
    ("KQ11", "코스닥", "pt", "국내"),
    ("USD/KRW", "원/달러 환율", "KRW", "환율"),
    ("US500", "S&P 500", "pt", "해외"),
    ("IXIC", "나스닥 종합", "pt", "해외"),
    ("DJI", "다우존스", "pt", "해외"),
]

_TTL = 180  # 초
_cache: tuple[float, IndicesResponse] | None = None
_lock = threading.Lock()


def _fetch_one(sym: str, name: str, unit: str, group: str) -> MarketIndex | None:
    try:
        import FinanceDataReader as fdr  # 지연 임포트

        # 최근 3주치만 — 등락률 계산에 유효 종가 2개면 충분.
        start = time.strftime("%Y-%m-%d", time.localtime(time.time() - 21 * 86400))
        df = fdr.DataReader(sym, start)
        if df is None or df.empty:
            return None
        closes = df["Close"].dropna()
        if closes.empty:
            return None
        value = round(float(closes.iloc[-1]), 2)
        change_pct = (
            round((float(closes.iloc[-1]) / float(closes.iloc[-2]) - 1) * 100, 2)
            if len(closes) >= 2
            else None
        )
        return MarketIndex(
            key=sym, name=name, value=value, change_pct=change_pct, unit=unit, group=group
        )
    except Exception:
        return None


def get_indices() -> IndicesResponse:
    """6개 시장 지표를 병렬 조회해 반환한다(캐시)."""
    global _cache
    now = time.time()
    with _lock:
        if _cache and now - _cache[0] < _TTL:
            return _cache[1]

    with ThreadPoolExecutor(max_workers=len(_INDEX_DEFS)) as ex:
        results = list(ex.map(lambda d: _fetch_one(*d), _INDEX_DEFS))
    items = [r for r in results if r is not None]
    resp = IndicesResponse(items=items, as_of=time.strftime("%Y-%m-%d"))

    with _lock:
        _cache = (now, resp)
    return resp
