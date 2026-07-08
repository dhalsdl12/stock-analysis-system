"""데이터 소스 어댑터 경계.

실제 PYKRX/yfinance/뉴스 크롤러 호출을 이 경계 뒤로 격리한다. 어댑터는 모두
동일한 도메인 모델(``Quote`` 등)을 반환한다. 테스트와 오프라인 데모는 이
경계에 고정 픽스처를 주입한다(주 테스트 seam).
"""
from __future__ import annotations

from typing import Protocol

from app.models import OHLCVSeries, Quote, RawFinancials, RawHeadline


class MarketDataAdapter(Protocol):
    """시세/재무/뉴스 데이터 소스의 공통 인터페이스.

    이후 슬라이스가 OHLCV, 뉴스 헤드라인 등을 반환하는 메서드를 동일한 경계에
    계속 추가한다.
    """

    def get_quote(self, ticker: str) -> Quote:
        """종목의 현재 시세 스냅샷을 반환한다. 없으면 예외를 던진다."""
        ...

    def get_financials(self, ticker: str) -> RawFinancials:
        """종목의 재무 원자료(지표 + 비교 기준)를 반환한다. 없으면 예외를 던진다."""
        ...

    def get_ohlcv(self, ticker: str) -> OHLCVSeries:
        """종목의 과거 OHLCV 시계열을 반환한다. 없으면 예외를 던진다."""
        ...

    def get_news(self, ticker: str) -> list[RawHeadline]:
        """종목 관련 뉴스 헤드라인을 반환한다.

        수집 실패/차단 시 빈 목록을 반환하거나 예외를 던질 수 있다. 리포트
        조립부가 이를 폴백 처리해, 뉴스가 없어도 리포트는 정상 생성된다.
        """
        ...
