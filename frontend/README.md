# Frontend — 종합 분석 대시보드 (셸)

워킹 스켈레톤(#2)의 대시보드 셸. 종합 리포트 API 응답만으로 종목 식별정보와
현재가를 렌더하고, 이후 슬라이스(#3~#7)가 채울 영역을 placeholder로 표시한다.

현재는 빌드 단계 없이 **Vue 3 (CDN)** 단일 파일로 동작한다. 차트 시각화·컴포넌트가
늘어나면 `npm create vue@latest` (Vite) 기반으로 이전한다.

## 실행

백엔드를 먼저 띄운 뒤(아래 백엔드 README 참고), 정적 파일을 서빙한다:

```bash
cd frontend
python -m http.server 5173
# 브라우저에서 http://localhost:5173 접속
```

백엔드 기본 주소는 `http://localhost:8000` (index.html의 `API` 상수). 오프라인
데모는 백엔드를 `STOCK_DATA_MODE=fixture` 로 띄우고 종목 코드 `005930` 또는
`000660` 을 조회한다.
