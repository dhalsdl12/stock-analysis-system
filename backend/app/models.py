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


class OHLCVBar(BaseModel):
    """일별 시고저종·거래량 한 봉."""

    date: str  # YYYY-MM-DD
    open: float
    high: float
    low: float
    close: float
    volume: float


class OHLCVSeries(BaseModel):
    """어댑터가 제공하는 OHLCV 시계열."""

    ticker: str
    bars: list[OHLCVBar]


class TechnicalSignal(str, Enum):
    """기술적 지표 조합 룰로 산출한 매수/매도/관망 시그널."""

    BUY = "매수"
    SELL = "매도"
    HOLD = "관망"


class TechnicalIndicators(BaseModel):
    """최신 기술적 지표 스냅샷. 데이터가 부족한 항목은 ``None``."""

    ma5: float | None = None
    ma20: float | None = None
    ma60: float | None = None
    rsi: float | None = None
    macd: float | None = None
    macd_signal: float | None = None
    bb_upper: float | None = None
    bb_middle: float | None = None
    bb_lower: float | None = None
    bb_position: float | None = None  # 볼린저밴드 내 위치 0~100(%)
    volume: float | None = None
    volume_avg20: float | None = None


class ChartPoint(BaseModel):
    """대시보드 차트 시각화용 포인트(캔들 OHLC + 거래량 + MA 오버레이)."""

    date: str
    open: float
    high: float
    low: float
    close: float
    volume: float
    ma20: float | None = None
    ma60: float | None = None


class Technical(BaseModel):
    """차트 분석 결과 — 지표 + 매수/매도/관망 시그널 + 차트 시리즈."""

    indicators: TechnicalIndicators
    signal: TechnicalSignal
    reasons: list[str]
    series: list[ChartPoint]


class NewsSentiment(str, Enum):
    """뉴스 헤드라인의 호재/악재/중립 분류."""

    POSITIVE = "긍정"
    NEUTRAL = "중립"
    NEGATIVE = "부정"


class RawHeadline(BaseModel):
    """어댑터가 제공하는 뉴스 헤드라인 원자료(점수화 이전)."""

    title: str
    source: str
    published: str  # 상대 시각("2시간 전") 또는 날짜


class ScoredHeadline(BaseModel):
    """키워드 룰로 점수화된 헤드라인."""

    title: str
    source: str
    published: str
    sentiment: NewsSentiment
    score: int  # 헤드라인 단위 가감점 (+호재 / -악재)


class News(BaseModel):
    """뉴스 분석 결과 — 헤드라인 + 호재/악재 합산 점수 (#5)."""

    headlines: list[ScoredHeadline]
    score: int                 # 합산 호재/악재 점수
    sentiment: NewsSentiment   # 종합 감성
    reasons: list[str]


class Targets(BaseModel):
    """목표가 / 손절 라인 + 계산 근거 (#6)."""

    target_price: float
    stop_loss: float
    expected_return: float  # 기대수익률 (%) — 분석 시 상승여력과 동일
    max_loss: float         # 허용손실률 (%) — 분석 시 하방리스크와 동일
    upside_pct: float       # 현재가 대비 목표가 상승여력 (%)
    downside_pct: float     # 현재가 대비 손절선 하방리스크 (%)
    risk_reward: float      # 기대 손익비 (상승여력 / 하방리스크)
    method: str = "기대수익률 룰"  # 산출 방식 (지지·저항 분석 / ATR / 기대수익률 룰)
    target_basis: str = ""  # 목표가 근거 레벨 (예: 최근 고점, 볼린저 상단)
    stop_basis: str = ""    # 손절가 근거 레벨 (예: MA60, 볼린저 하단)
    reasons: list[str]


class ScoreBreakdown(BaseModel):
    """추천 합산 점수의 구성 요소 (각 0~100). 데이터 없으면 ``None``."""

    financial: float | None = None
    technical: float | None = None
    news: float | None = None


class Recommendation(BaseModel):
    """재무+차트+뉴스 합산 추천 점수 (#7)."""

    score: float                 # 종합 추천 점수 (0~100)
    breakdown: ScoreBreakdown    # 구성 점수
    weights: dict[str, float]    # 사용된 가중치
    grade: str                   # 매력도 등급 (우수/양호/보통/주의)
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

    데이터 수집/분석에 실패한 영역은 ``None`` 으로 두고, 전체 리포트 생성은
    막지 않는다(일부 실패가 전체를 막지 않는다).
    """

    identity: StockIdentity
    current_price: float
    currency: str
    as_of: str

    financials: Financials | None = None
    technical: Technical | None = None
    news: News | None = None
    targets: Targets | None = None
    recommendation: Recommendation | None = None


class RecommendationItem(BaseModel):
    """추천 종목 리스트의 한 행 (#7).

    다중 종목 스크리닝용 요약 — 클릭하면 종합 리포트로 이동한다.
    """

    identity: StockIdentity
    current_price: float
    currency: str
    signal: TechnicalSignal | None = None
    valuation: ValuationSignal | None = None
    score: float                       # 종합 추천 점수 (0~100)
    grade: str
    target_price: float | None = None
    change_pct: float | None = None    # 등락률 (%)


class RecommendationList(BaseModel):
    """정렬된 추천 종목 리스트 응답."""

    items: list[RecommendationItem]  # 합산 점수 내림차순
    as_of: str


class ScreenerItem(BaseModel):
    """시총 스크리너의 한 행 — 전 종목 일괄 데이터(FDR) 기반 경량 정보.

    깊은 합산 점수/시그널/목표가는 종목 클릭 시 종합 리포트에서 산출한다
    (전 종목 실시간 점수화는 비현실적이므로).
    """

    rank: int             # 시총 순위 (선택 시장 내)
    code: str
    name: str
    market: str           # KOSPI / KOSDAQ
    tier: str             # large / mid / small
    marcap: float         # 시가총액 (원)
    price: float          # 현재가
    change_pct: float     # 등락률 (%)
    amount: float         # 거래대금 (원)
    sector: str | None = None


class ScreenerResponse(BaseModel):
    """시총 스크리너 응답(필터·정렬·페이지 적용)."""

    items: list[ScreenerItem]
    total: int                    # 필터 적용 후 총 종목 수
    tier_counts: dict[str, int]   # 시총 구간별 종목 수 (all/large/mid/small)
    offset: int
    limit: int
    as_of: str


class MarketIndex(BaseModel):
    """메인 화면용 시장 지표 한 개 (지수 또는 환율)."""

    key: str
    name: str
    value: float
    change_pct: float | None = None
    unit: str            # 'pt'(지수) 또는 'KRW'(환율)
    group: str           # 국내 / 환율 / 해외


class IndicesResponse(BaseModel):
    """메인 화면 시장 지표 응답."""

    items: list[MarketIndex]
    as_of: str
