"""종합 리포트 API (최상위 진입점).

종목 코드 + 시장 구분을 입력받아 단일 리포트 객체(JSON)를 반환한다. 대시보드는
이 응답만으로 한 종목 리포트를 렌더한다.

실행: ``uvicorn app.main:app --reload``  (backend/ 디렉터리에서)
오프라인 데모: ``STOCK_DATA_MODE=fixture`` 환경변수 설정 후 실행
"""
from __future__ import annotations

from typing import Callable

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from app.adapters.base import MarketDataAdapter
from app.dependencies import resolve_adapter
from app.indices import get_indices
from app.models import (
    IndicesResponse,
    Market,
    RecommendationList,
    Report,
    ScreenerResponse,
)
from app.report_service import build_recommendation_list, build_report
from app.screener import screen

AdapterResolver = Callable[[Market], MarketDataAdapter]

# 추천 리스트 기본 유니버스(국내). 어댑터가 유니버스를 제공하면(픽스처 모드)
# 그쪽을 우선하고, 없으면 이 대형주 목록을 스캔한다.
DEFAULT_KRX_UNIVERSE = [
    "005930", "000660", "005380", "068270", "035420",
    "373220", "323410", "086520", "035720",
]

app = FastAPI(title="주식 종합 분석 시스템 API", version="0.1.0")

# Vue 대시보드(Vite 기본 포트) 연동용 CORS.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_adapter_resolver() -> AdapterResolver:
    """어댑터 resolver 의존성. 테스트는 이 의존성을 오버라이드해 픽스처를 주입한다."""
    return resolve_adapter


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/indices", response_model=IndicesResponse)
def get_market_indices() -> IndicesResponse:
    """메인 화면용 시장 지표(코스피·코스닥·환율·미국 지수)."""
    return get_indices()


@app.get("/api/report", response_model=Report)
def get_report(
    ticker: str = Query(..., description="종목 코드 (예: 005930)"),
    market: Market = Query(Market.KRX, description="시장 구분 (KRX/US)"),
    resolver: AdapterResolver = Depends(get_adapter_resolver),
) -> Report:
    """한 종목의 종합 리포트를 반환한다."""
    adapter = resolver(market)
    try:
        return build_report(ticker, adapter)
    except (KeyError, LookupError) as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except NotImplementedError as exc:
        raise HTTPException(status_code=501, detail=str(exc)) from exc


@app.get("/api/recommendations", response_model=RecommendationList)
def get_recommendations(
    tickers: str | None = Query(None, description="직접 지정할 종목 코드(쉼표 구분)"),
    segment: str = Query("KOSPI", description="스캔 대상 시장: KOSPI / KOSDAQ / ALL"),
    tier: str = Query("all", description="시총 구간: all / large / mid / small"),
    limit: int = Query(20, ge=1, le=40, description="분석할 시총 상위 종목 수"),
    market: Market = Query(Market.KRX, description="데이터 소스 시장 (KRX/US)"),
    resolver: AdapterResolver = Depends(get_adapter_resolver),
) -> RecommendationList:
    """시총 상위 후보를 실시간 분석해 합산 점수순으로 추천한다.

    전 종목 실시간 점수화는 비현실적이므로, 선택한 시장·시총 구간의 **시총 상위
    N종목**만 재무+차트로 점수화(뉴스는 속도상 생략)해 매수/관망/매도·목표가와
    함께 점수 내림차순으로 돌려준다.
    """
    adapter = resolver(market)
    cache_key: tuple | None = None
    if tickers:
        universe = [t.strip() for t in tickers.split(",") if t.strip()]
    elif hasattr(adapter, "available_tickers"):
        universe = adapter.available_tickers()  # 픽스처 모드: 번들 종목 전체
    else:
        # 라이브: 선택 구간의 시총 상위 N종목을 후보로 스캔한다.
        try:
            top = screen(market=segment, tier=tier, sort="marcap", limit=limit, offset=0)
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"종목 목록 조회 실패: {exc}") from exc
        universe = [it.code for it in top.items]
        cache_key = ("rec", segment, tier, limit)
    try:
        return build_recommendation_list(
            universe, adapter, include_news=False, cache_key=cache_key
        )
    except NotImplementedError as exc:
        raise HTTPException(status_code=501, detail=str(exc)) from exc


@app.get("/api/screener", response_model=ScreenerResponse)
def get_screener(
    market: str = Query("KOSPI", description="KOSPI / KOSDAQ / ALL"),
    tier: str = Query("all", description="시총 구간: all / large / mid / small"),
    sort: str = Query("marcap", description="정렬: marcap / change / amount"),
    limit: int = Query(30, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> ScreenerResponse:
    """전 상장 종목을 시가총액 구간별로 나눠 스크리닝한다(FDR 일괄 데이터)."""
    try:
        return screen(market=market, tier=tier, sort=sort, limit=limit, offset=offset)
    except Exception as exc:  # FDR/네트워크 실패
        raise HTTPException(status_code=502, detail=f"종목 목록 조회 실패: {exc}") from exc
