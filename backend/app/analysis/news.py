"""뉴스 분석 — 키워드 룰 기반 호재/악재 점수화 (#5).

감성분석/ML이 아니라 **호재/악재 키워드 사전** 기반 가감점 룰이다(정확도보다
동작 우선, PRD 명시). 헤드라인마다 사전을 매칭해 ±점수를 매기고, 합산해 종목
단위 호재/악재 점수를 낸다.
"""
from __future__ import annotations

from app.models import News, NewsSentiment, RawHeadline, ScoredHeadline

# 호재/악재 키워드 사전. 매칭될 때마다 헤드라인 점수에 가감한다. 국내(네이버)
# 헤드라인은 한글, 해외(yfinance)는 영문이라 두 언어를 모두 담는다. 매칭은
# 대소문자 무시(헤드라인을 소문자로 비교)한다.
POSITIVE_KEYWORDS = (
    # 한글
    "호조", "상향", "최대", "흑자", "수주", "신고가", "개선", "성장", "돌파",
    "급등", "호실적", "기대", "확대", "반등", "선정", "계약", "승인", "역대",
    "순매수", "목표주가 상향",
    # 영문 (소문자)
    "record", "beat", "surge", "upgrade", "rally", "soar", "outperform",
    "jumps", "growth", "profit", "strong", "wins", "all-time high", "boost",
)
NEGATIVE_KEYWORDS = (
    # 한글
    "하향", "부진", "적자", "리콜", "급락", "규제", "쇼크", "둔화", "축소",
    "우려", "악재", "하락", "손실", "매도", "감소", "경고", "조사", "제재",
    "차익 실현", "목표주가 하향",
    # 영문 (소문자)
    "miss", "plunge", "downgrade", "tumble", "slump", "warning", "probe",
    "lawsuit", "recall", "weak", "cuts", "decline", "bear market", "ominous",
)

# 합산 점수 → 종합 감성 임계값
_POS_THRESHOLD = 1
_NEG_THRESHOLD = -1


def _score_headline(title: str) -> tuple[int, NewsSentiment, list[str]]:
    """헤드라인 하나를 키워드 사전으로 점수화한다(대소문자 무시)."""
    score = 0
    hits: list[str] = []
    haystack = title.lower()  # 영문 대소문자 무시(한글은 영향 없음)
    for kw in POSITIVE_KEYWORDS:
        if kw in haystack:
            score += 1
            hits.append(f"+{kw}")
    for kw in NEGATIVE_KEYWORDS:
        if kw in haystack:
            score -= 1
            hits.append(f"-{kw}")
    if score > 0:
        sentiment = NewsSentiment.POSITIVE
    elif score < 0:
        sentiment = NewsSentiment.NEGATIVE
    else:
        sentiment = NewsSentiment.NEUTRAL
    return score, sentiment, hits


def analyze_news(headlines: list[RawHeadline]) -> News:
    """헤드라인 목록 → 점수화된 헤드라인 + 합산 호재/악재 점수.

    빈 목록이면 ``LookupError`` — 호출부(리포트 조립)가 뉴스 영역을 비운 채로
    리포트를 정상 생성한다(폴백).
    """
    if not headlines:
        raise LookupError("뉴스 헤드라인이 없습니다")

    scored: list[ScoredHeadline] = []
    total = 0
    pos_hits: list[str] = []
    neg_hits: list[str] = []
    for h in headlines:
        s, sentiment, hits = _score_headline(h.title)
        total += s
        scored.append(
            ScoredHeadline(
                title=h.title, source=h.source, published=h.published,
                sentiment=sentiment, score=s,
            )
        )
        for hit in hits:
            (pos_hits if hit.startswith("+") else neg_hits).append(hit[1:])

    if total >= _POS_THRESHOLD:
        overall = NewsSentiment.POSITIVE
    elif total <= _NEG_THRESHOLD:
        overall = NewsSentiment.NEGATIVE
    else:
        overall = NewsSentiment.NEUTRAL

    reasons: list[str] = []
    pos_n = sum(1 for s in scored if s.sentiment == NewsSentiment.POSITIVE)
    neg_n = sum(1 for s in scored if s.sentiment == NewsSentiment.NEGATIVE)
    reasons.append(f"헤드라인 {len(scored)}건 · 호재 {pos_n} / 악재 {neg_n} → 합산 {total:+d}")
    if pos_hits:
        reasons.append("호재 키워드: " + ", ".join(dict.fromkeys(pos_hits)))
    if neg_hits:
        reasons.append("악재 키워드: " + ", ".join(dict.fromkeys(neg_hits)))

    return News(headlines=scored, score=total, sentiment=overall, reasons=reasons)
