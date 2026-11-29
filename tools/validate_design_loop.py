"""주 단위 재생성·검증 루프 (단위 B, 픽스처 전용).

CLI:
    python tools/validate_design_loop.py --input IN.json --skeleton SK.json --detail DT.json
    python tools/validate_design_loop.py ... --fixtures FIXTURES.json [--max-rounds 3] [--json]

동작:
    1. 상세를 통째로 한 번에 검사하지 않는다. 주차마다 그 주의 단원만 잘라 **주 단위 규칙**으로 검사한다.
       문서 전체에서만 판단할 수 있는 규칙(D-DT-001/003/008/009/011/012/013, 전역 lint)은 주 단위에서 빼고
       라운드 끝에 전체 문서로 한 번만 본다.
    2. 오류가 난 주(그리고 통째로 빠진 주)만 재생성기에 넘겨 교체하고, 다시 주 단위로 검사한다.
    3. 모든 주가 통과하면 전체 문서 교차 규칙으로 마무리해 누락(주 간 중복, CLO 순서 등)을 막는다.
    4. 출력은 오류 코드와 재시도 대상 주차다.

LLM 호출은 인터페이스(`WeekRegenerator`)만 두고 **기본 경로는 로컬 픽스처**다.
실호출 구현은 D6 결정 전까지 넣지 않는다(`LlmRegenerator`는 생성 즉시 거부).
로그에는 오류 코드·주차·건수만 남기고 응답 본문·비밀·프롬프트는 남기지 않는다.

종료 코드: 0 = 오류 0으로 수렴, 1 = 오류 남음(또는 재시도 한도 초과).
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

import validate_designer as vd

# 주 단위 검사에서 빼는 규칙: 문서 전체를 봐야 판단할 수 있다. 라운드 끝에 전체 문서로 다시 본다.
WHOLE_DOC_CODES = frozenset(
    {
        "D-DT-001",  # 단원 수 = term.weeks
        "D-DT-003",  # week_meta 대응
        "D-DT-008",  # 팀 마일스톤/동료평가 개수
        "D-DT-009",  # 모든 CLO가 평가됨(문서 전체 집계)
        "D-DT-011",  # 입력 해시
        "D-DT-012",  # assessment_map.item_ids가 다른 주 활동을 가리킴
        "D-DT-013",  # CLO 등장 순서(주 간 비교)
    }
)
# 주 단위에서 빼는 lint 코드: 문서 전체 집계·자료 참조라 조각에서는 항상 거짓 양성이 난다.
WHOLE_DOC_LINT = frozenset(
    {
        "E001",  # id 중복(주 간 중복은 전체 검사에서)
        "E003",  # requires 대상 활동
        "E004",  # requires 순환
        "E006",  # 배지 조건
        "E014",  # 인터랙티브 강의 필드
        "E015",  # 자료 참조
        "E016",  # 자료-단원 참조
        "E017",  # 자료 배포 권한
        "W101",  # CLO 평가 누락(문서 전체)
        "W102",  # CLO 활동 누락(문서 전체)
        "W104",  # 카테고리 가중치 합(문서 전체)
        "W108",  # 배지 완료 조건
        "W111",  # 자료 생성 권한
        "W112",  # 자료 이용 권리
        "W113",  # 튜터 자료
        "W115",  # 수업 내보내기
    }
)


# ---------------------------------------------------------------------------
# 재생성기 인터페이스
# ---------------------------------------------------------------------------


@dataclass
class WeekRequest:
    """한 주를 다시 만들 때 넘기는 최소 문맥. 응답 본문을 로그에 남기지 않기 위해 따로 둔다."""

    week: int
    reason_codes: list[str]
    input_data: dict[str, Any]
    skeleton_week: dict[str, Any] | None


@dataclass
class WeekFragment:
    """재생성 결과 조각. unit과 week_meta를 함께 받는다."""

    week: int
    unit: dict[str, Any]
    week_meta: dict[str, Any]


class WeekRegenerator(Protocol):
    """주 단위 재생성기. 실패한 주만 받아 조각 하나를 돌려준다."""

    name: str

    def regenerate(self, request: WeekRequest) -> WeekFragment:  # pragma: no cover - 인터페이스
        ...


class FixtureMissing(LookupError):
    """픽스처에 해당 주차 조각이 없음. 메시지에 본문을 담지 않는다."""


class FixtureRegenerator:
    """로컬 픽스처 재생성기(기본 경로). 네트워크·LLM 호출 없음."""

    name = "fixture"

    def __init__(self, fragments: dict[int, WeekFragment]):
        self._fragments = dict(fragments)
        self.calls: list[int] = []

    @classmethod
    def from_data(cls, data: dict[str, Any]) -> "FixtureRegenerator":
        raw = data.get("weeks", data)
        fragments: dict[int, WeekFragment] = {}
        for key, entry in raw.items():
            unit = entry.get("unit")
            if not unit:
                continue
            week = int(entry.get("week", key))
            fragments[week] = WeekFragment(
                week=week,
                unit=unit,
                week_meta=entry.get("week_meta") or {"week": week, "unit_id": unit.get("id")},
            )
        return cls(fragments)

    def regenerate(self, request: WeekRequest) -> WeekFragment:
        self.calls.append(request.week)
        fragment = self._fragments.get(request.week)
        if fragment is None:
            raise FixtureMissing(f"주차 {request.week}의 픽스처가 없습니다.")
        return copy.deepcopy(fragment)


class LlmRegenerator:  # pragma: no cover - 실호출 없음
    """LLM 재생성기 자리. D6(별칭·예산) 확정 전에는 기본값으로 쓰지 않는다.

    실제 호출을 붙일 때도 이 클래스는 WeekFragment만 돌려주고, 응답 본문은
    로그·예외 메시지에 남기지 않는다.
    """

    name = "llm"

    def __init__(self, *_args: Any, **_kwargs: Any):
        raise NotImplementedError("LLM 실호출은 D6 결정 전까지 비활성입니다. 픽스처를 쓰세요.")

    def regenerate(self, request: WeekRequest) -> WeekFragment:  # pragma: no cover
        raise NotImplementedError


# ---------------------------------------------------------------------------
# 상세 문서 구조
# ---------------------------------------------------------------------------


def expected_weeks(input_data: dict[str, Any], detail: dict[str, Any]) -> int:
    term_weeks = input_data.get("term", {}).get("weeks")
    if isinstance(term_weeks, int) and term_weeks > 0:
        return term_weeks
    return len(detail.get("units", []))


def unit_week(units: list[dict[str, Any]], week: int) -> dict[str, Any] | None:
    """단원 목록에서 해당 주차 단원. 자리가 비어 있거나 id가 어긋나면 None."""
    if week < 1 or week > len(units):
        return None
    u = units[week - 1]
    if u.get("id") != f"w{week:02d}":
        return None
    return u


def missing_weeks(detail: dict[str, Any], weeks: int) -> list[int]:
    """1..weeks 중 단원이 없거나 id가 어긋난 주차."""
    units = detail.get("units", [])
    return [wk for wk in range(1, weeks + 1) if unit_week(units, wk) is None]


def week_slice(detail: dict[str, Any], week: int) -> dict[str, Any] | None:
    """해당 주차 단원 하나만 남긴 문서 사본. 주 단위 검사용.

    조각 문서는 단원이 하나뿐이므로 번호를 1로 정규화한다. 주차 번호·순서·문서 전역 집계는
    전체 문서 검사(D-DT-001/002/003/013 등)의 몫이고, 여기서는 그 주의 내용만 본다.
    """
    units = detail.get("units", [])
    if unit_week(units, week) is None:
        return None
    slice_doc = copy.deepcopy(detail)
    unit = copy.deepcopy(units[week - 1])
    unit["id"] = "w01"
    slice_doc["units"] = [unit]
    univ = slice_doc.get("extensions", {}).get("univ")
    if isinstance(univ, dict):
        wm = univ.get("week_meta")
        if isinstance(wm, list) and len(wm) >= week:
            meta = copy.deepcopy(wm[week - 1])
            meta["week"] = 1
            meta["unit_id"] = "w01"
            univ["week_meta"] = [meta]
        else:
            univ["week_meta"] = []
    return slice_doc


def check_week(
    detail: dict[str, Any],
    input_data: dict[str, Any],
    skeleton_data: dict[str, Any] | None,
    week: int,
) -> list[vd.Issue]:
    """한 주만 검사한다. 문서 전역 규칙은 빼고, 남은 오류는 모두 이 주차 소속으로 표시한다."""
    slice_doc = week_slice(detail, week)
    if slice_doc is None:
        return [vd.Issue("D-DT-014", f"$.units[{week - 1}]", f"주차 {week} 단원이 없습니다(빈 주).", week=week)]

    sk_slice = None
    if skeleton_data is not None:
        sk_slice = copy.deepcopy(skeleton_data)
        sk_weeks = sk_slice.get("weeks", [])
        if len(sk_weeks) >= week:
            sk_week = copy.deepcopy(sk_weeks[week - 1])
            sk_week["week"] = 1
            sk_slice["weeks"] = [sk_week]
        else:
            sk_slice["weeks"] = []

    issues: list[vd.Issue] = []
    for it in vd.validate_detail(slice_doc, input_data, sk_slice):
        if it.code in WHOLE_DOC_CODES:
            continue
        if it.code in ("D-DT-900", "D-DT-901"):
            lint_code = _lint_code(it.message)
            if lint_code in WHOLE_DOC_LINT:
                continue
        # 조각에서는 단원 번호가 1로 정규화되어 있다. 그 주 내용이 아닌 문제
        # (outcome·grading·해시 등 문서 전역)는 전체 문서 검사의 몫으로 넘긴다.
        if it.week != 1:
            continue
        it.week = week
        issues.append(it)
    return issues


def _lint_code(message: str) -> str | None:
    """`D-DT-900` 메시지에서 원래 lint 코드(E008 등)를 꺼낸다. 메시지 본문은 보지 않는다."""
    marker = "CourseSpec "
    if not message.startswith(marker):
        return None
    rest = message[len(marker):]
    code = rest.split(" ", 1)[0]
    return code or None


def check_all_weeks(
    detail: dict[str, Any],
    input_data: dict[str, Any],
    skeleton_data: dict[str, Any] | None,
) -> dict[int, list[vd.Issue]]:
    weeks = expected_weeks(input_data, detail)
    out: dict[int, list[vd.Issue]] = {}
    for wk in range(1, weeks + 1):
        out[wk] = check_week(detail, input_data, skeleton_data, wk)
    return out


# ---------------------------------------------------------------------------
# 조각 적용
# ---------------------------------------------------------------------------


def apply_fragment(detail: dict[str, Any], fragment: WeekFragment) -> dict[str, Any]:
    """실패한 주의 단원·week_meta만 교체한다. 문서의 다른 주는 건드리지 않는다."""
    out = copy.deepcopy(detail)
    units = out.setdefault("units", [])
    week = fragment.week
    unit = copy.deepcopy(fragment.unit)
    while len(units) < week:
        n = len(units) + 1
        units.append({"id": f"w{n:02d}", "title": "", "items": []})
    units[week - 1] = unit

    univ = out.setdefault("extensions", {}).setdefault("univ", {})
    week_meta = univ.setdefault("week_meta", [])
    while len(week_meta) < week:
        n = len(week_meta) + 1
        week_meta.append({"week": n, "unit_id": f"w{n:02d}", "kind": "lecture"})
    meta = copy.deepcopy(fragment.week_meta)
    meta["week"] = week
    meta.setdefault("unit_id", unit.get("id"))
    week_meta[week - 1] = meta
    univ["week_meta"] = week_meta[: len(units)]
    return out


# ---------------------------------------------------------------------------
# 루프
# ---------------------------------------------------------------------------


@dataclass
class Round:
    number: int
    error_codes: list[str]
    retry_weeks: list[int]
    replaced_weeks: list[int] = field(default_factory=list)


@dataclass
class LoopResult:
    converged: bool
    rounds: list[Round]
    issues: list[vd.Issue]
    week_issues: dict[int, list[vd.Issue]]
    global_issues: list[vd.Issue]
    detail: dict[str, Any]

    @property
    def error_codes(self) -> list[str]:
        return _ordered_codes(it for it in self.issues if it.severity == "error")

    @property
    def retry_weeks(self) -> list[int]:
        return sorted({it.week for it in self.issues if it.severity == "error" and it.week is not None})

    def to_dict(self) -> dict[str, Any]:
        return {
            "converged": self.converged,
            "error_codes": self.error_codes,
            "retry_weeks": self.retry_weeks,
            "rounds": [
                {
                    "round": r.number,
                    "error_codes": r.error_codes,
                    "retry_weeks": r.retry_weeks,
                    "replaced_weeks": r.replaced_weeks,
                }
                for r in self.rounds
            ],
            "errors": [it.to_dict() for it in self.issues if it.severity == "error"],
        }


def _ordered_codes(issues: Any) -> list[str]:
    out: list[str] = []
    for it in issues:
        if it.code not in out:
            out.append(it.code)
    return out


def _issue_key(it: vd.Issue) -> tuple[str, str, str, int | None]:
    return (it.code, it.path, it.message, it.week)


def _merge_week_issues(*groups: list[vd.Issue]) -> list[vd.Issue]:
    out: list[vd.Issue] = []
    seen: set[tuple[str, str, str, int | None]] = set()
    for group in groups:
        for it in group:
            key = _issue_key(it)
            if key in seen:
                continue
            seen.add(key)
            out.append(it)
    return out


def _round_state(
    detail: dict[str, Any],
    input_data: dict[str, Any],
    skeleton_data: dict[str, Any] | None,
) -> tuple[dict[int, list[vd.Issue]], list[vd.Issue], list[vd.Issue]]:
    """주 단위 결과 + 전체 문서 결과를 합친다.

    반환: (주차별 오류, 문서 전역 오류, 합친 오류)
    """
    weeks = expected_weeks(input_data, detail)
    week_issues = check_all_weeks(detail, input_data, skeleton_data)

    for wk in missing_weeks(detail, weeks):
        week_issues.setdefault(wk, []).append(
            vd.Issue("D-DT-014", f"$.units[{wk - 1}]", f"주차 {wk} 단원이 없습니다(빈 주).", week=wk)
        )

    # 문서 전역 규칙은 라운드마다 한 번만. 주차에 붙는 것은 해당 주의 재시도 사유로 넘긴다.
    whole = vd.validate_detail(detail, input_data, skeleton_data)
    global_issues: list[vd.Issue] = []
    attributed: dict[int, list[vd.Issue]] = {}
    for it in whole:
        if it.week is None:
            global_issues.append(it)
        else:
            attributed.setdefault(it.week, []).append(it)

    for wk, items in attributed.items():
        week_issues[wk] = _merge_week_issues(week_issues.get(wk, []), items)
    for wk in list(week_issues):
        week_issues[wk] = _merge_week_issues(week_issues[wk])

    combined = [it for wk in sorted(week_issues) for it in week_issues[wk]] + global_issues
    return week_issues, global_issues, combined


def run_loop(
    detail: dict[str, Any],
    input_data: dict[str, Any],
    skeleton_data: dict[str, Any] | None = None,
    regenerator: WeekRegenerator | None = None,
    max_rounds: int = 3,
) -> LoopResult:
    doc = copy.deepcopy(detail)
    rounds: list[Round] = []
    week_issues, global_issues, combined = _round_state(doc, input_data, skeleton_data)

    for number in range(1, max_rounds + 1):
        errors = [it for it in combined if it.severity == "error"]
        retry = sorted({it.week for it in errors if it.week is not None})
        codes = _ordered_codes(errors)
        if not errors:
            rounds.append(Round(number, [], []))
            break
        if regenerator is None or not retry:
            # 재생성기가 없거나, 주차에 붙지 않는 오류(스키마·outcome 등)만 남으면
            # 주 단위 교체로 풀 수 없으므로 거기서 멈추고 재시도 대상을 보고한다.
            rounds.append(Round(number, codes, retry))
            break

        replaced: list[int] = []
        for wk in retry:
            reasons = _ordered_codes(
                it for it in week_issues.get(wk, []) if it.severity == "error"
            )
            request = WeekRequest(
                week=wk,
                reason_codes=reasons or codes,
                input_data=input_data,
                skeleton_week=_skeleton_week(skeleton_data, wk),
            )
            doc = apply_fragment(doc, regenerator.regenerate(request))
            replaced.append(wk)
        rounds.append(Round(number, codes, retry, replaced))
        week_issues, global_issues, combined = _round_state(doc, input_data, skeleton_data)

    week_issues, global_issues, combined = _round_state(doc, input_data, skeleton_data)
    converged = not any(it.severity == "error" for it in combined)
    return LoopResult(converged, rounds, combined, week_issues, global_issues, doc)


def _skeleton_week(skeleton_data: dict[str, Any] | None, week: int) -> dict[str, Any] | None:
    if not skeleton_data:
        return None
    weeks = skeleton_data.get("weeks", [])
    if 1 <= week <= len(weeks):
        return copy.deepcopy(weeks[week - 1])
    return None


# ---------------------------------------------------------------------------
# 로그 (본문·비밀 금지)
# ---------------------------------------------------------------------------


def log_line(result: LoopResult) -> str:
    parts: list[str] = []
    for r in result.rounds:
        head = f"{r.number}회차: 오류 코드 {r.error_codes or '없음'}"
        if r.retry_weeks:
            head += f", 재시도 주차 {r.retry_weeks}"
        if r.replaced_weeks:
            head += f", 교체 주차 {r.replaced_weeks}"
        parts.append(head)
    errors = sum(1 for it in result.issues if it.severity == "error")
    warnings = sum(1 for it in result.issues if it.severity == "warning")
    tail = f"결과: 오류 {errors}건, 경고 {warnings}건, 수렴 {'예' if result.converged else '아니오'}"
    if result.retry_weeks:
        tail += f", 재시도 대상 주차 {result.retry_weeks}"
    return "\n".join(parts + [tail])


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _load(path: str) -> dict[str, Any]:
    return json.loads(Path(path).read_text("utf-8"))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="validate_design_loop", description="주 단위 재생성·검증 루프(픽스처 기본)"
    )
    ap.add_argument("--input", required=True, help="입력 JSON")
    ap.add_argument("--skeleton", help="뼈대 JSON(선택)")
    ap.add_argument("--detail", required=True, help="상세 JSON")
    ap.add_argument("--fixtures", help="주차별 교체 조각 JSON. 없으면 재생성 없이 검사만 한다.")
    ap.add_argument("--max-rounds", type=int, default=3)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    input_data = _load(args.input)
    skeleton_data = _load(args.skeleton) if args.skeleton else None
    detail = _load(args.detail)

    regenerator: WeekRegenerator | None = None
    if args.fixtures:
        regenerator = FixtureRegenerator.from_data(_load(args.fixtures))

    try:
        result = run_loop(detail, input_data, skeleton_data, regenerator, max_rounds=args.max_rounds)
    except FixtureMissing as exc:
        print(f"재생성 실패: {exc}")
        return 1

    if args.json:
        print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
    else:
        print(log_line(result))
    return 0 if result.converged else 1


if __name__ == "__main__":
    sys.exit(main())
