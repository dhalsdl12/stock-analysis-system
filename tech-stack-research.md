# 📊 주식 분석 시스템 MVP — 기술 스택 최신 문서 조사 리포트

> spec.md에서 식별한 8개 핵심 기술을 **Context7 MCP**로 조사한 결과입니다. 각 항목은 *Context7 라이브러리 ID + 최신 API 사용법 + 버전 주의사항*으로 구성됩니다.

## 🗂 데이터 수집

### ① PYKRX (국내 KRX 시세·재무)

- **Context7 ID**: `/sharebook-kr/pykrx` (319 snippets, 신뢰도 High)
- **핵심 API**:

```python
from pykrx import stock
# OHLCV (날짜는 YYYYMMDD 문자열, 대시 없음)
df = stock.get_market_ohlcv_by_date("20210118", "20210126", "005930")
# 컬럼: 시가/고가/저가/종가/거래량, freq="d|m|y", adjusted=True(수정주가)
# 재무지표 (BPS, PER, PBR, EPS, DIV, DPS)
fund = stock.get_market_fundamental("20210104", "20210108", "005930")
# 시가총액
cap = stock.get_market_cap("20210104", "20210108", "005930")
```

- **주의**: 단일 날짜만 주면 전체 시장 스냅샷, 범위+티커면 시계열 반환. 데이터는 KRX/네이버 스크래핑 기반이라 비거래일·지연 시 빈 값 가능. 지수에는 PER/PBR 없음.

### ② yfinance (해외 Yahoo Finance)

- **Context7 ID**: `/ranaroussi/yfinance` (101 snippets) — 더 넓은 커버리지는 `/websites/ranaroussi_github_io_yfinance` (666 snippets)
- **핵심 API**:

```python
import yfinance as yf
dat = yf.Ticker("MSFT")
hist = dat.history(period="1mo")        # auto_adjust=True가 기본값
info = dat.info                          # trailingPE, priceToBook, returnOnEquity, trailingEps, dividendYield
news = dat.news                          # ✅ 종목 뉴스 헤드라인 지원 (spec ③에 직접 활용)
yf.download("AAPL MSFT", start=..., end=...)  # 다종목 일괄
```

- **주의**: `auto_adjust=True`가 이제 기본값(구버전은 False) → 별도 Adj Close 없을 수 있음. `info`는 비공식 스크래핑이라 키가 None일 수 있으니 `.get()`으로 방어. `dividendYield` 포맷(분수 vs 퍼센트)이 버전마다 다름.

## 🧮 분석 / 기술적 지표

### ③ pandas

- **Context7 ID**: `/pandas-dev/pandas` (~8,200 snippets) — 또는 `/websites/pandas_pydata` (14,040)
- **핵심 API**:

```python
df = pd.read_csv("ohlcv.csv", parse_dates=["Date"], index_col="Date")
df["MA20"] = df["Close"].rolling(window=20).mean()        # 이동평균
df["EMA"]  = df["Close"].ewm(span=20, adjust=False).mean() # MACD 내부에 쓰임
df["Close"].resample("ME").ohlc()                          # 월별 OHLC 바
```

- **⚠️ 버전 핵심 (spec의 "Python 3.9+"와 충돌 주의)**:
    - **pandas 2.1+는 Python 3.9 지원을 중단**했습니다 (3.9는 2025년 10월 EOL). 3.9를 써야 하면 `pandas<2.1`로 핀 고정.
    - **권장: Python 3.10+로 올리면** pandas 2.x 전체 기능을 쓸 수 있습니다.
    - 빈도 별칭 변경: `"M"→"ME"`, `"H"→"h"` (pandas 2.2+ FutureWarning).

### ④ ta (bukosabino/ta)

- **Context7 ID**: `/bukosabino/ta` (291 snippets, ~43개 지표)
- **핵심 API (MVP엔 개별 클래스 권장)**:

```python
from ta.momentum import RSIIndicator
from ta.trend import MACD, SMAIndicator
from ta.volatility import BollingerBands
from ta.volume import OnBalanceVolumeIndicator

df["rsi"]  = RSIIndicator(close=df["Close"], window=14).rsi()
macd = MACD(close=df["Close"]); df["macd"] = macd.macd(); df["macd_sig"] = macd.macd_signal()
bb = BollingerBands(close=df["Close"], window=20, window_dev=2)
df["bb_h"], df["bb_m"], df["bb_l"] = bb.bollinger_hband(), bb.bollinger_mavg(), bb.bollinger_lband()
```

- **주의 & 대안**:
    - 계산 전 `from ta.utils import dropna` 적용 필수. 윈도우 지표 앞부분은 NaN.
    - `add_all_ta_features()`는 ~85개 컬럼을 추가하니 MVP엔 비효율 → **개별 클래스로 필요한 지표만**.
    - `ta`는 **유지보수 소강 상태**지만 순수 pandas라 설치 간편(TA-Lib C 빌드 불필요) → MVP에 적합.
    - 대안: `pandas-ta`(원본은 사실상 미유지, 활성 포크 `/freqtrade/pandas-ta`), `TA-Lib`(최고 속도지만 네이티브 C 라이브러리 필요).

## 🌐 백엔드 / 크롤링

### ⑤ FastAPI

- **Context7 ID**: `/websites/fastapi_tiangolo` (5,270 snippets, 커버리지 우수) — 소스 레포는 `/fastapi/fastapi` (~0.128.0)
- **핵심 API**:

```python
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI()
class StockReport(BaseModel):
    ticker: str; summary: str; price: float; tags: list[str] = []

@app.get("/reports/", response_model=list[StockReport])
async def read_reports(): ...
# 실행: uvicorn main:app --reload
```

- **⚠️ Vue 연동 CORS (반드시 설정)**:

```python
from fastapi.middleware.cors import CORSMiddleware
app.add_middleware(CORSMiddleware,
    allow_origins=["http://localhost:5173"],  # Vite 기본 포트
    allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
```

- **함정**: `allow_credentials=True`면 `allow_origins=["*"]` 금지 → 출처를 명시해야 함. 쿠키/인증 불필요하면 `allow_credentials=False`. 최신 문서는 `Annotated[..., Query()]` 스타일 권장 (Pydantic V2 기준).

### ⑥ BeautifulSoup (bs4) — 국내 뉴스 크롤링

- **Context7 ID**: `/websites/crummy_software_beautifulsoup_bs4_doc` (626 snippets)
- **핵심 API**:

```python
import requests
from bs4 import BeautifulSoup
resp = requests.get(url, headers={"User-Agent": "Mozilla/5.0"})
resp.encoding = "utf-8"                       # 한글 깨짐 방지 필수
soup = BeautifulSoup(resp.text, "html.parser")
for a in soup.select("a.news_title"):
    headline, link = a.get_text(strip=True), a.get("href")
```

- **주의**: 파서는 명시 권장(`html.parser`=무의존 기본, `lxml`=빠름/C의존). 한글 인코딩 명시, 상대경로는 `urllib.parse.urljoin`으로 절대화. (spec 위험요소 "크롤링 차단"에 대비해 샘플/캐시 대체 설계 권장 — spec과 일치)

## 🎨 프론트엔드 / 저장소

### ⑦ Vue 3

- **Context7 ID**: `/llmstxt/vuejs_llms-full_txt` (8,977 snippets, vuejs.org 직접 소스)
- **핵심 API (Vite + `<script setup>` Composition API 권장)**:

```vue
<script setup>
import { ref, onMounted } from 'vue'
const reports = ref([]), loading = ref(true)
onMounted(async () => {
  const res = await fetch('/api/reports')   // FastAPI 백엔드
  reports.value = await res.json(); loading.value = false
})
</script>
<template>
  <div v-if="loading">Loading…</div>
  <ul v-else><li v-for="r in reports" :key="r.id">{{ r.symbol }} — {{ r.score }}</li></ul>
</template>
```

- 스캐폴딩: `npm create vue@latest`
- **주의**: **Vue 3 + Composition API** 타겟 (Vue 2/Options API 아님). `ref`는 JS에선 `.value`, 템플릿에선 자동 언랩.
- **📈 차트**: Vue 자체엔 공식 차트 컴포넌트 **없음**. 표준 선택지는 **Chart.js + `vue-chartjs`** 또는 **ECharts + `vue-echarts`** (spec ⑤ 차트 시각화에 필요 — 별도 선정 권장).

### ⑧ SQLite (Python `sqlite3` 표준 라이브러리)

- **Context7 ID**: `/python/cpython` (sqlite3 stdlib, v3.9~3.13 커버) — *엔진 자체는 `/websites/sqlite_docs`지만 파이썬 사용엔 cpython이 정답*
- **핵심 API**:

```python
import sqlite3
con = sqlite3.connect("stocks.db")
con.execute("CREATE TABLE analysis(symbol TEXT, score REAL, ran_at TEXT)")
con.executemany("INSERT INTO analysis VALUES(?, ?, ?)", data)
with con:                                       # 트랜잭션 자동 commit/rollback
    con.execute("INSERT INTO analysis VALUES(?,?,?)", row)
for r in con.execute("SELECT symbol, score FROM analysis WHERE score > ?", (7.0,)): ...
con.close()
```

- **주의**: ① **반드시 파라미터 바인딩(`?`)** — 문자열 포맷 금지(SQL 인젝션). ② `with con:`은 트랜잭션만 관리하고 **연결은 안 닫음** → `con.close()` 별도 호출. ③ `with` 미사용 시 INSERT/UPDATE 후 `commit()` 필수. 별도 설치 불필요(표준 라이브러리).

## 🎯 spec 관점 종합 제언

| 항목 | 발견 사항 | 권장 액션 |
| --- | --- | --- |
| Python 버전 | spec은 "3.9+"지만 pandas 2.1+는 3.9 미지원 | **Python 3.10+로 상향** 또는 `pandas<2.1` 핀 |
| 뉴스 수집 | yfinance는 `.news` 지원, 국내는 bs4 크롤링 필요 | 국내 뉴스는 크롤링 차단 대비 **캐시/샘플 대체 설계** |
| 기술적 지표 | `ta`는 유지보수 소강이나 설치 간편 | MVP는 `ta` 개별 클래스로 충분, 고도화 시 pandas-ta 포크 검토 |
| 차트 시각화 | Vue에 공식 차트 없음 | **vue-chartjs(Chart.js)** 권장 — 별도 조사 필요 |
| CORS | FastAPI↔Vue 연동 시 필수 설정 | Vite 포트(5173) 명시, credentials 사용 시 `*` 금지 |

---

*조사 도구: Context7 MCP · 작성일: 2026-06-24*
