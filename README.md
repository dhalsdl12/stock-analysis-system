# 주식 종합 분석 시스템 (V1 — 분석·추천)

종목 코드를 입력하면 재무·차트·뉴스를 한 장으로 묶고 룰 기반 매수/매도/관망
시그널과 목표가·손절선을 붙인 **종합 분석 리포트**를 웹 대시보드에 띄운다.
분석·추천까지만 다루며 주문·체결(자동매매)은 V2 범위다.

자세한 배경·범위는 [`PRD.md`](PRD.md), [`spec.md`](spec.md), 기술 스택 조사는
[`tech-stack-research.md`](tech-stack-research.md) 참고.

## 구조

```
backend/    Python 분석 백엔드 (FastAPI) — 종합 리포트 API + 데이터 소스 어댑터
frontend/   Vue 대시보드 (현재는 CDN 단일 파일 셸)
docs/       에이전트/도메인 문서
PRD.md      제품 요구사항 정의
spec.md     MVP 스펙
```

설계의 두 경계:

- **종합 리포트 API** — 종목 코드 + 시장 구분 → 단일 리포트 JSON. 대시보드는 이
  응답만으로 한 종목 리포트를 렌더한다.
- **데이터 소스 어댑터 경계** — PYKRX/yfinance/뉴스 크롤러를 어댑터 뒤로 격리하고,
  테스트·오프라인 데모에서는 고정 픽스처를 주입한다(주 테스트 seam).

## 빠른 시작 (오프라인 데모)

```bash
# 1) 백엔드
cd backend
python -m venv .venv && .venv/Scripts/activate   # (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
STOCK_DATA_MODE=fixture uvicorn app.main:app --reload

# 2) 프론트엔드 (다른 터미널)
cd frontend && python -m http.server 5173
# http://localhost:5173 에서 005930 / 000660 조회
```

테스트: `cd backend && .venv/Scripts/python -m pytest`

## 작업 현황

PRD를 트레이서 불릿 이슈로 분해해 GitHub Issues에서 추적한다. 현재 구현된 것은
**#2 워킹 스켈레톤**(리포트 API + 어댑터 경계 + 대시보드 셸)이며, 재무(#3)·차트(#4)·
뉴스(#5)·목표가(#6)·추천(#7)·해외(#8) 슬라이스가 이 골격 위에 올라간다.
