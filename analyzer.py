
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

import pandas as pd


ONE_HEADERS = ["구분", "홈", "무", "원정"]
AH_HEADERS = ["라인", "홈", "원정", "Pin 홈", "Pin 원정", "Avg 홈", "Avg 원정", "초기 홈"]
OU_HEADERS = ["기준점", "Over", "Under", "Pin O", "Pin U", "Avg O", "Avg U"]
HISTORY_HEADERS = ["시간", "방향", "배당", "변화량"]


def empty_one_x_two() -> pd.DataFrame:
    return pd.DataFrame(
        [
            ["현재", None, None, None],
            ["Pinnacle", None, None, None],
            ["Average", None, None, None],
            ["초기", None, None, None],
            ["대중비율", None, None, None],
        ],
        columns=ONE_HEADERS,
    )


def empty_ah() -> pd.DataFrame:
    return pd.DataFrame([[None] * len(AH_HEADERS)], columns=AH_HEADERS)


def empty_ou() -> pd.DataFrame:
    return pd.DataFrame([[None] * len(OU_HEADERS)], columns=OU_HEADERS)


def empty_history() -> pd.DataFrame:
    return pd.DataFrame([[None] * len(HISTORY_HEADERS)], columns=HISTORY_HEADERS)


def f(value: Any, default: float = 0.0) -> float:
    try:
        if pd.isna(value):
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def no_vig(odds: list[float]) -> list[float]:
    inv = [1 / x for x in odds]
    total = sum(inv)
    return [x / total for x in inv]


def move_pct(open_odds: float, current: float) -> float:
    return ((open_odds - current) / open_odds * 100) if open_odds > 1 else 0.0


def kelly(probability: float, odds: float, max_stake_pct: float) -> float:
    if odds <= 1 or not 0 < probability < 1:
        return 0.0
    b = odds - 1
    full = (b * probability - (1 - probability)) / b
    return max(0.0, min(full * 0.25, max_stake_pct / 100)) * 100


@dataclass
class Market:
    market: str
    pick: str
    line: str
    odds: float
    score: int
    ev: float
    edge: float
    stake: float
    reasons: list[str]
    risks: list[str]
    tags: list[str]


def signal(
    current: float,
    pinnacle: float,
    average: float,
    opening: float,
    public_pct: float = 0.0,
):
    strength = 50.0
    reasons: list[str] = []
    risks: list[str] = []
    tags: list[str] = []
    movement = move_pct(opening, current)

    if movement >= 5:
        strength += 14
        reasons.append(f"초기 대비 배당 {movement:.1f}% 하락")
        tags.append("STEAM")
    elif movement >= 2:
        strength += 8
        reasons.append(f"배당 {movement:.1f}% 하락")
    elif movement <= -5:
        strength -= 12
        risks.append(f"배당 {abs(movement):.1f}% 상승")

    if pinnacle > 1 and average > 1:
        if pinnacle < average * 0.985:
            strength += 11
            reasons.append("Pinnacle이 시장 평균보다 낮음")
            tags.append("SHARP")
        elif pinnacle > average * 1.025:
            strength -= 8
            risks.append("Pinnacle 지지가 약함")

    if public_pct >= 65 and movement <= -2:
        strength += 9
        reasons.append("대중 선택 반대 방향으로 배당 이동")
        tags.append("RLM")

    if public_pct >= 70 and movement >= 4 and "SHARP" not in tags:
        strength -= 14
        risks.append("대중 과열과 가격 추종 가능성")
        tags.append("TRAP")

    return strength, reasons, risks, tags


def score_market(
    market: str,
    pick: str,
    line: str,
    odds: float,
    fair_probability: float,
    pinnacle: float,
    average: float,
    opening: float,
    public_pct: float,
    max_stake_pct: float,
) -> Market:
    strength, reasons, risks, tags = signal(
        odds, pinnacle, average, opening, public_pct
    )
    model_probability = fair_probability + (strength - 50) / 1000
    model_probability = max(0.02, min(0.95, model_probability))

    ev = (model_probability * odds - 1) * 100
    edge = (model_probability - fair_probability) * 100
    stake = kelly(model_probability, odds, max_stake_pct)
    score = round(max(0, min(99, strength + ev * 1.2 + edge * 2)))

    return Market(
        market=market,
        pick=pick,
        line=line,
        odds=odds,
        score=score,
        ev=round(ev, 2),
        edge=round(edge, 2),
        stake=round(stake, 2),
        reasons=reasons,
        risks=risks,
        tags=tags,
    )


def row_map(df: pd.DataFrame) -> dict[str, list[Any]]:
    output: dict[str, list[Any]] = {}
    for _, row in df.iterrows():
        key = str(row.iloc[0]).strip()
        output[key] = list(row.iloc[1:])
    return output


def build_markets(
    one_x_two: pd.DataFrame,
    ah: pd.DataFrame,
    ou: pd.DataFrame,
    max_stake_pct: float,
) -> list[Market]:
    markets: list[Market] = []

    if not one_x_two.empty:
        values = row_map(one_x_two)
        current = [f(x) for x in values.get("현재", [0, 0, 0])]
        pin = [f(x) for x in values.get("Pinnacle", [0, 0, 0])]
        avg = [f(x) for x in values.get("Average", [0, 0, 0])]
        opening = [f(x) for x in values.get("초기", [0, 0, 0])]
        public = [f(x) for x in values.get("대중비율", [0, 0, 0])]

        if all(x > 1 for x in current):
            fair = no_vig(current)
            for i, pick in enumerate(["홈승", "무승부", "원정승"]):
                markets.append(
                    score_market(
                        "1X2", pick, "", current[i], fair[i],
                        pin[i], avg[i], opening[i], public[i], max_stake_pct
                    )
                )

    for _, row in ah.dropna(how="all").iterrows():
        line = f(row.get("라인"))
        home, away = f(row.get("홈")), f(row.get("원정"))
        if home <= 1 or away <= 1:
            continue
        fair = no_vig([home, away])
        markets.append(
            score_market(
                "AH", "홈", line, home, fair[0],
                f(row.get("Pin 홈")), f(row.get("Avg 홈")),
                f(row.get("초기 홈")), 0, max_stake_pct
            )
        )
        markets.append(
            score_market(
                "AH", "원정", line, away, fair[1],
                f(row.get("Pin 원정")), f(row.get("Avg 원정")),
                0, 0, max_stake_pct
            )
        )

    for _, row in ou.dropna(how="all").iterrows():
        line = f(row.get("기준점"))
        over, under = f(row.get("Over")), f(row.get("Under"))
        if over <= 1 or under <= 1:
            continue
        fair = no_vig([over, under])
        markets.append(
            score_market(
                "O/U", "오버", line, over, fair[0],
                f(row.get("Pin O")), f(row.get("Avg O")),
                0, 0, max_stake_pct
            )
        )
        markets.append(
            score_market(
                "O/U", "언더", line, under, fair[1],
                f(row.get("Pin U")), f(row.get("Avg U")),
                0, 0, max_stake_pct
            )
        )

    return markets


def best(markets: list[Market], picks: set[str]) -> Market | None:
    found = [x for x in markets if x.pick in picks]
    return max(found, key=lambda x: (x.score, x.ev), default=None)


def synthesize(markets: list[Market]):
    home = best(markets, {"홈승", "홈"})
    away = best(markets, {"원정승", "원정"})
    draw = best(markets, {"무승부"})
    over = best(markets, {"오버"})
    under = best(markets, {"언더"})

    direction = "혼조"
    direction_text = "홈·원정 시장의 신호 차이가 충분하지 않습니다."
    if home and away:
        diff = home.score - away.score
        if diff >= 12:
            direction = "홈 우세"
            direction_text = "1X2와 아시안 핸디캡에서 홈 방향 신호가 상대적으로 강합니다."
        elif diff <= -12:
            direction = "원정 우세"
            direction_text = "1X2와 아시안 핸디캡에서 원정 방향 신호가 상대적으로 강합니다."

    total_view = "득점 시장 혼조"
    total_text = "오버와 언더 신호의 차이가 작습니다."
    if over and under:
        diff = over.score - under.score
        if diff >= 10:
            total_view = "오버 성향"
            total_text = "오버 라인의 시장 지지가 언더보다 강합니다."
        elif diff <= -10:
            total_view = "언더 성향"
            total_text = "언더 라인의 시장 지지가 오버보다 강합니다."

    conflicts: list[str] = []
    if home and away and home.score >= 75 and away.score >= 75:
        conflicts.append("홈과 원정 시장이 동시에 강해 방향성 충돌")
    if over and under and over.score >= 75 and under.score >= 75:
        conflicts.append("오버와 언더 시장이 동시에 강해 득점 방향 충돌")
    if any("TRAP" in x.tags for x in markets):
        conflicts.append("대중 과열 기반 Trap 신호")
    if not any("SHARP" in x.tags for x in markets):
        conflicts.append("Pinnacle의 명확한 샤프 지지가 부족함")

    ordered = sorted(markets, key=lambda x: (x.score, x.ev), reverse=True)
    recommendations: list[Market] = []
    for item in ordered:
        if item.score < 70 or item.ev < 1.5 or item.edge < 1.0:
            continue
        if "TRAP" in item.tags:
            continue
        if any(
            x.market == item.market and x.pick == item.pick
            for x in recommendations
        ):
            continue
        recommendations.append(item)
        if len(recommendations) == 3:
            break

    decision = "PASS" if len(conflicts) >= 2 or not recommendations else "BET 후보"
    if decision == "PASS":
        recommendations = recommendations[:1]

    selected_side = next(
        (x for x in recommendations if x.pick in {"홈승", "원정승", "홈", "원정"}),
        home or away,
    )
    selected_total = next(
        (x for x in recommendations if x.market == "O/U"),
        over if over and (not under or over.score >= under.score) else under,
    )

    predicted = "판단 보류"
    if selected_side:
        is_home = selected_side.pick in {"홈승", "홈"}
        if selected_total:
            high = selected_total.pick == "오버"
            line = f(selected_total.line, 2.5)
            if is_home:
                predicted = "2-1" if high and line <= 2.5 else ("3-1" if high else "1-0")
            else:
                predicted = "1-2" if high and line <= 2.5 else ("1-3" if high else "0-1")
        else:
            predicted = "1-0" if is_home else "0-1"

    confidence = (
        round(sum(x.score for x in recommendations) / len(recommendations))
        if recommendations else 0
    )

    return {
        "decision": decision,
        "confidence": confidence,
        "direction": direction,
        "direction_text": direction_text,
        "total_view": total_view,
        "total_text": total_text,
        "conflicts": conflicts,
        "recommendations": recommendations,
        "predicted": predicted,
    }


def analyze_match(
    match_name: str,
    sport: str,
    bankroll: float,
    max_stake_pct: float,
    one_x_two: pd.DataFrame,
    ah: pd.DataFrame,
    ou: pd.DataFrame,
    history: pd.DataFrame,
):
    markets = build_markets(one_x_two, ah, ou, max_stake_pct)
    if not markets:
        report = "## PASS\n분석 가능한 유효 배당이 없습니다. OCR 추출값을 확인하세요."
        return report, pd.DataFrame(), {"error": "no_valid_markets"}

    ai = synthesize(markets)
    match_name = match_name.strip() or "경기명 미입력"

    risk_text = (
        "\n".join(f"- {x}" for x in ai["conflicts"])
        if ai["conflicts"] else "- 주요 충돌 신호 없음"
    )

    pick_text = []
    for idx, pick in enumerate(ai["recommendations"], 1):
        amount = round(bankroll * pick.stake / 100)
        pick_text.append(
            f"### {idx}순위 — {pick.pick} {pick.line}\n"
            f"- 시장: {pick.market} @ {pick.odds:.2f}\n"
            f"- 신뢰도: {pick.score}점\n"
            f"- EV: {pick.ev:+.2f}% / Edge: {pick.edge:+.2f}%p\n"
            f"- 권장 비중: {pick.stake:.2f}% · 약 {amount:,}원\n"
            f"- 근거: {', '.join(pick.reasons) or '강한 시장 근거 없음'}"
        )

    picks_block = "\n\n".join(pick_text) if pick_text else "### PASS\n현재 가격에서는 추천하지 않습니다."

    report = f"""
# {match_name}

**최종 판단: {ai['decision']}**  
**종합 신뢰도: {ai['confidence']}점**  
**예상 스코어: {ai['predicted']}**

## 경기 흐름
- 방향: **{ai['direction']}**
- {ai['direction_text']}
- 득점 전망: **{ai['total_view']}**
- {ai['total_text']}

## 위험 신호
{risk_text}

## 최종 추천
{picks_block}

> 이 결과는 배당시장 기반 분석입니다. 팀 전력, 선발, 부상, 날씨 정보가 없으면 실제 승률 모델이 아니라 시장 신호 모델로 해석해야 합니다.
"""

    rows = []
    for m in sorted(markets, key=lambda x: x.score, reverse=True):
        rows.append(
            {
                "시장": m.market,
                "선택": m.pick,
                "라인": m.line,
                "배당": m.odds,
                "신뢰도": m.score,
                "EV%": m.ev,
                "Edge%p": m.edge,
                "Kelly%": m.stake,
                "신호": " | ".join(m.tags),
                "근거": " | ".join(m.reasons),
                "위험": " | ".join(m.risks),
            }
        )
    market_df = pd.DataFrame(rows)

    export = {
        "match": match_name,
        "sport": sport,
        "decision": ai["decision"],
        "confidence": ai["confidence"],
        "predicted_score": ai["predicted"],
        "direction": ai["direction"],
        "total_view": ai["total_view"],
        "conflicts": ai["conflicts"],
        "recommendations": [asdict(x) for x in ai["recommendations"]],
        "markets": [asdict(x) for x in markets],
    }
    return report, market_df, export
