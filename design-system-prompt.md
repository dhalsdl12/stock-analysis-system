# Claude Design 디자인 시스템 프롬프트 — 주식 종합 분석 시스템 (Stock Insight)

Claude Design → 디자인 시스템 만들기 → **설명 입력칸**에 아래 텍스트를 붙여넣고 생성하세요.
생성 후 **공개(Publish) → 기본(Default)** 으로 설정하면 이후 모든 화면이 이 시스템을 따릅니다.

## 선택 요약

| 항목 | 값 |
|---|---|
| 무드 | 신뢰·차분 (업무 도구) |
| 프라이머리 | 블루 `#2563EB` (세컨더리 `#0EA5E9` / 액센트 `#F59E0B`) |
| 모드 | 라이트 |
| 밀도 | 여유 |
| 강조 | 색으로 |
| 모서리 | 8px |

## 한국어 버전

```
주식 종합 분석 시스템(Stock Insight): 종목 코드만 넣으면 재무·차트·뉴스를 한 장으로
묶고, 룰 기반 매수/매도/관망 시그널과 목표가·손절선까지 붙인 종합 분석 리포트를
웹 대시보드로 보여주는 분석 업무용 웹앱. 대상은 후보 종목을 여러 개 굴리지만
일일이 분석할 시간이 없는 적극 투자자. 무드는 신뢰감 있고 차분하며 정밀한 업무 도구.

색: 프라이머리 #2563EB, 세컨더리 #0EA5E9, 액센트 #F59E0B.
성공(매수·상승) #16A34A, 경고(관망) #F59E0B, 에러(매도·하락) #DC2626.
배경 #FFFFFF / 서브배경 #F8FAFC, 테두리 #E2E8F0, 텍스트 #0F172A / 보조텍스트 #64748B.
라이트 모드.

폰트: 'Malgun Gothic', 'Segoe UI', system-ui, -apple-system, sans-serif (웹폰트 설치 없이).
숫자·코드·가격은 Consolas, 'Courier New', monospace.
제목 24/20/16px Bold, 본문 14px, 캡션 12px, 행간 1.6.
간격 4·8·16·24·32px, 모서리 8px, 그림자 최소(얇게).

주요 화면: ①종목 종합 리포트(재무·차트·뉴스·목표가/손절 한 장) · ②추천 종목 리스트
(합산 점수 정렬) · ③차트 시각화 · ④다중 종목 비교.
리포트 화면 최상단에 매수/매도/관망 시그널과 목표가·손절선을 가장 크게 - 이게 시그니처.
그 아래 재무·차트·뉴스 근거를 카드로 배치. 매수/상승은 성공색, 매도/하락은 에러색,
관망은 경고색으로 즉시 구분. 강조는 프라이머리 색으로.

피할 것: 보라 그라데이션, 크림+테라코타, 이모지 남발, 위 팔레트 밖의 색.
과감함은 '시그널 + 목표가/손절' 영역 한 곳에만.
```

## English version

```
Stock Insight: a business-grade analytics web app for active investors. Enter a ticker
and it pulls financials, charts, and news into a single comprehensive report — with
rule-based buy/hold/sell signals and auto-suggested target price and stop-loss — shown
on a web dashboard. Users are active investors juggling many candidate stocks with no
time to analyze each one. Mood: trustworthy, calm, precise — a professional work tool.

Colors: primary #2563EB, secondary #0EA5E9, accent #F59E0B.
Success (buy/up) #16A34A, warning (hold) #F59E0B, error (sell/down) #DC2626.
Background #FFFFFF / subtle #F8FAFC, border #E2E8F0, text #0F172A / muted #64748B.
Light mode.

Font: 'Malgun Gothic', 'Segoe UI', system-ui, -apple-system, sans-serif (no web-font install).
Numbers, code, and prices in Consolas, 'Courier New', monospace.
Headings 24/20/16px Bold, body 14px, caption 12px, line-height 1.6.
Spacing 4·8·16·24·32px, corner radius 8px, minimal (thin) shadows.

Key screens: (1) full stock report (financials, chart, news, target/stop on one page),
(2) recommendation list sorted by combined score, (3) chart visualization,
(4) multi-stock comparison.
At the top of the report, show the buy/hold/sell signal plus target price and stop-loss
largest of all — this is the signature. Below it, arrange financial/chart/news evidence
as cards. Buy/up in success color, sell/down in error color, hold in warning color for
instant scanning. Emphasize with the primary color.

Avoid: purple gradients, cream+terracotta, emoji overuse, any color outside the palette.
Keep boldness to the single 'signal + target/stop' area.
```
