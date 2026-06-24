# Backend — 종합 리포트 API

Python 분석 백엔드. 최상위 진입점은 **종합 리포트 API**: 종목 코드 + 시장
구분을 입력받아 단일 리포트 객체(JSON)를 반환한다.

## 구조

```
app/
  main.py            종합 리포트 API (FastAPI 진입점)
  models.py          도메인 모델 (Quote, Financials, Report, ...)
  report_service.py  리포트 조립 (build_report — 주 테스트 seam)
  dependencies.py    시장 구분 → 어댑터 선택
  adapters/
    base.py            데이터 소스 어댑터 경계 (Protocol)
    pykrx_adapter.py   국내(KRX) 시세·재무 — 실제 호출
    fixture_adapter.py 고정 픽스처 (테스트/오프라인 데모)
  analysis/
    financials.py      재무 지표 → 저평가/고평가 시그널 (룰 기반)
  sample/fixtures.json 오프라인 데모용 샘플 (시세 + 재무)
tests/
  test_report_api.py 어댑터에 픽스처 주입 → 리포트 출력 검증
  test_financials.py 재무 분석 룰 + 리포트 재무 영역 검증
```

## 설치 & 실행

```bash
cd backend
python -m venv .venv
.venv/Scripts/activate        # Windows
# source .venv/bin/activate   # macOS/Linux
pip install -r requirements.txt

# 실제 데이터(국내, PYKRX)
uvicorn app.main:app --reload

# 네트워크 없는 오프라인 데모 (번들 샘플)
STOCK_DATA_MODE=fixture uvicorn app.main:app --reload
```

API: `GET /api/report?ticker=005930&market=KRX`

## 테스트

```bash
cd backend
.venv/Scripts/python -m pytest
```

외부 네트워크에 의존하지 않는다 — 어댑터 경계에 고정 픽스처를 주입해
결정론적으로 실행한다. 첫 테스트가 이후 슬라이스의 기준 선례다.
