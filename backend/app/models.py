"""도메인 모델.

데이터 소스 어댑터(PYKRX/yfinance/뉴스 크롤러)는 모두 여기 정의된 동일한
도메인 모델을 반환하도록 한다. 대시보드는 ``Report`` JSON 하나만으로 한 종목
리포트를 렌더한다.
"""
from __future__ import annotations

from enum import Enum

from pydantic import BaseModel


class Market(str, Enum):
    """시장 구분."""

    KRX = "KRX"  # 국내 (PYKRX)
    US = "US"    # 해외 (yfinance) — #8에서 추가


class Quote(BaseModel):
    """시세 스냅샷 — 어댑터가 반환하는 최소 도메인 모델."""

    ticker: str
    name: str
    market: Market
    current_price: float
    currency: str
    as_of: str  # 기준일 YYYY-MM-DD


class StockIdentity(BaseModel):
    """종목 식별 정보."""

    ticker: str
    name: str
    market: Market


class ValuationSignal(str, Enum):
    """저평가/고평가 시그널."""

    UNDERVALUED = "저평가"
    FAIR = "적정"
    OVERVALUED = "고평가"


class FinancialMetrics(BaseModel):
    """주요 재무 지표. 수집 불가한 항목은 ``None``."""

    per: float | None = None            # 주가수익비율
    pbr: float | None = None            # 주가순자산비율
    roe: float | None = None            # 자기자본이익률 (%)
    eps: float | None = None            # 주당순이익
    debt_ratio: float | None = None     # 부채비율 (%)
    dividend_yield: float | None = None  # 배당수익률 (%)


class FinancialBaseline(BaseModel):
    """비교 기준 — 동종 업종 또는 과거 평균."""

    per: float | None = None
    pbr: float | None = None
    basis: str  # 예: "동종 업종 평균", "과거 1년 평균"


class RawFinancials(BaseModel):
    """어댑터가 제공하는 재무 원자료(지표 + 비교 기준)."""

    metrics: FinancialMetrics
    baseline: FinancialBaseline


class Financials(BaseModel):
    """재무 분석 결과 — 지표 + 저평가/고평가 시그널 + 근거."""

    metrics: FinancialMetrics
    baseline: FinancialBaseline
    valuation: ValuationSignal
    reasons: list[str]


class Report(BaseModel):
    """종합 분석 리포트.

    워킹 스켈레톤(#2)은 식별 정보 + 현재가만 채운다. 이후 슬라이스가 아래
    영역을 채운다:

    - ``financials``   재무 지표 + 저평가/고평가 시그널          (#3)
    - ``technical``    기술적 지표 + 매수/매도/관망 시그널        (#4)
    - ``news``         뉴스 헤드라인 + 호재/악재 점수             (#5)
    - ``targets``      목표가 / 손절 라인 + 계산 근거             (#6)
    - ``recommendation`` 재무+차트+뉴스 합산 추천 점수            (#7)

    지금은 ``None`` placeholder이며, 각 슬라이스에서 전용 모델로 대체한다.
    """

    identity: StockIdentity
    current_price: float
    currency: str
    as_of: str

    financials: Financials | None = None
    technical: dict | None = None
    news: dict | None = None
    targets: dict | None = None
    recommendation: dict | None = None
