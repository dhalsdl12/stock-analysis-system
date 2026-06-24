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
from app.models import Market, Report
from app.report_service import build_report

AdapterResolver = Callable[[Market], MarketDataAdapter]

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
