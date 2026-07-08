"""종합 리포트 조립.

어댑터(주입됨)에서 받은 도메인 모델을 ``Report`` 로 조립한다. 이 함수가 주
테스트 seam의 핵심 — 어댑터에 픽스처를 주입한 상태에서 출력을 검증한다.
"""
from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor

from app.adapters.base import MarketDataAdapter
from app.analysis.financials import analyze_financials
from app.analysis.news import analyze_news
from app.analysis.recommendation import recommend
from app.analysis.targets import suggest_targets
from app.analysis.technical import analyze_technical
from app.models import (
    RecommendationItem,
    RecommendationList,
    Report,
    StockIdentity,
)


def build_report(ticker: str, adapter: MarketDataAdapter, include_news: bool = True) -> Report:
    """종목 코드 + 주입된 어댑터로 종합 리포트를 조립한다.

    식별 정보 + 현재가는 항상 채운다. 재무(#3)·차트(#4)·뉴스(#5)·목표가(#6)·
    추천(#7)은 어댑터/데이터가 제공하면 분석해 붙인다. 일부 영역 수집·분석에
    실패해도 전체 리포트 생성을 막지 않는다(해당 영역은 ``None``).

    ``include_news=False`` 면 뉴스 수집(가장 느린 단계)을 건너뛴다 — 다수 종목을
    빠르게 점수화하는 추천 스캔용.
    """
    quote = adapter.get_quote(ticker)
    report = Report(
        identity=StockIdentity(ticker=quote.ticker, name=quote.name, market=quote.market),
        current_price=quote.current_price,
        currency=quote.currency,
        as_of=quote.as_of,
    )

    try:
        report.financials = analyze_financials(adapter.get_financials(ticker))
    except (KeyError, LookupError):
        report.financials = None

    try:
        report.technical = analyze_technical(adapter.get_ohlcv(ticker))
    except (KeyError, LookupError):
        report.technical = None

    # 뉴스(#5) — 어댑터가 실패/차단되거나 헤드라인이 없으면 뉴스 영역만 비운다.
    if include_news:
        try:
            report.news = analyze_news(adapter.get_news(ticker))
        except Exception:  # 크롤링은 무엇이든 던질 수 있어 광범위 폴백
            report.news = None

    # 목표가/손절(#6) — 차트가 있으면 지지·저항 분석, 없으면 설정값 룰.
    try:
        report.targets = suggest_targets(quote.current_price, report.technical)
    except (LookupError, ValueError):
        report.targets = None

    # 추천 합산 점수(#7) — 재무+차트+뉴스 점수를 합산(있는 영역만).
    report.recommendation = recommend(report.financials, report.technical, report.news)

    return report


def _change_pct(report: Report) -> float | None:
    """차트 시리즈의 마지막 두 종가로 등락률(%)을 산출한다."""
    tech = report.technical
    if not tech or len(tech.series) < 2:
        return None
    cur, prev = tech.series[-1].close, tech.series[-2].close
    if not prev:
        return None
    return round((cur / prev - 1) * 100, 2)


def _item_from_report(report: Report) -> RecommendationItem:
    rec = report.recommendation
    return RecommendationItem(
        identity=report.identity,
        current_price=report.current_price,
        currency=report.currency,
        signal=report.technical.signal if report.technical else None,
        valuation=report.financials.valuation if report.financials else None,
        score=rec.score if rec else 0.0,
        grade=rec.grade if rec else "—",
        target_price=report.targets.target_price if report.targets else None,
        change_pct=_change_pct(report),
    )


# 추천 스캔은 종목당 여러 네트워크 호출이라 비싸다 → 결과를 짧게 캐시한다.
_REC_TTL = 300  # 초
_rec_cache: dict[tuple, tuple[float, RecommendationList]] = {}
_rec_lock = threading.Lock()


def build_recommendation_list(
    tickers: list[str],
    adapter: MarketDataAdapter,
    include_news: bool = True,
    workers: int = 8,
    cache_key: tuple | None = None,
) -> RecommendationList:
    """여러 종목을 병렬로 분석해 추천 점수(합산) 내림차순으로 정렬한다.

    각 종목의 재무·차트(+선택적 뉴스)를 합산해 점수·시그널·목표가를 매긴다.
    개별 종목 실패는 건너뛴다. ``cache_key`` 가 주어지면 결과를 TTL 캐시한다
    (동일 스캔 반복 시 즉시 반환).
    """
    if cache_key is not None:
        now = time.time()
        with _rec_lock:
            hit = _rec_cache.get(cache_key)
            if hit and now - hit[0] < _REC_TTL:
                return hit[1]

    def _score(ticker: str) -> Report | None:
        try:
            return build_report(ticker, adapter, include_news=include_news)
        except (KeyError, LookupError):
            return None

    reports: list[Report] = []
    with ThreadPoolExecutor(max_workers=max(1, min(workers, len(tickers) or 1))) as ex:
        for report in ex.map(_score, tickers):
            if report is not None:
                reports.append(report)

    items = [_item_from_report(r) for r in reports]
    items.sort(key=lambda it: it.score, reverse=True)
    as_of = reports[0].as_of if reports else ""
    result = RecommendationList(items=items, as_of=as_of)

    if cache_key is not None:
        with _rec_lock:
            _rec_cache[cache_key] = (time.time(), result)
    return result
