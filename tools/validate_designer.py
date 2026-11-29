"""designer.input.v1 / skeleton.v1 / detail.v1 검사기.

CLI:
    python tools/validate_designer.py input FILE
    python tools/validate_designer.py skeleton FILE --input INPUT
    python tools/validate_designer.py detail FILE --input INPUT [--skeleton SKEL]
    python tools/validate_designer.py all samples/sample-a [--json]

주 단위 재생성·검증 루프는 `tools/validate_design_loop.py`(픽스처 기본)에 있다.

종료 코드: 0 = 통과(오류 없음), 1 = 오류 있음. 경고는 종료 코드에 영향을 주지 않는다.
라이브러리로도 쓴다: validate_input(data) -> list[Issue] 등.
외부 네트워크 호출·LLM 호출 없음.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012

import coursespec.lint as cslint
import coursespec.spec as csspec

SCHEMA_DIR = Path(__file__).resolve().parent.parent / "schemas"

INPUT_SCHEMA_ID = "designer.input.v1"
SKELETON_SCHEMA_ID = "designer.skeleton.v1"
DETAIL_SCHEMA_ID = "designer.detail.v1"


@dataclass
class Issue:
    code: str
    path: str
    message: str
    severity: str = "error"  # "error" | "warning"
    week: int | None = None  # 주 단위로 귀속 가능한 경우 1부터. 문서 전체 문제면 None.

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {"code": self.code, "path": self.path, "message": self.message, "severity": self.severity}
        if self.week is not None:
            out["week"] = self.week
        return out


# ---------------------------------------------------------------------------
# 스키마 로딩
# ---------------------------------------------------------------------------


def _load_schema(name: str) -> dict[str, Any]:
    path = SCHEMA_DIR / name
    return json.loads(path.read_text("utf-8"))


def _detail_registry() -> Registry:
    cs_schema = csspec.schema()
    return Registry().with_resource(
        cs_schema["$id"], Resource.from_contents(cs_schema, default_specification=DRAFT202012)
    )


def _validator_for(schema: dict[str, Any]) -> Draft202012Validator:
    if schema.get("$id", "").endswith("designer.detail.v1.schema.json"):
        return Draft202012Validator(schema, registry=_detail_registry())
    return Draft202012Validator(schema)


def _schema_issues(schema: dict[str, Any], data: Any, code: str) -> list[Issue]:
    out: list[Issue] = []
    validator = _validator_for(schema)
    for err in sorted(validator.iter_errors(data), key=lambda e: e.json_path):
        out.append(Issue(code, err.json_path, err.message, "error"))
    return out


# ---------------------------------------------------------------------------
# 공용 헬퍼
# ---------------------------------------------------------------------------


def canonical_sha256(data: Any) -> str:
    text = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _load_json(path: str) -> dict[str, Any]:
    return json.loads(Path(path).read_text("utf-8"))


# ---------------------------------------------------------------------------
# 입력(input) 검사
# ---------------------------------------------------------------------------


def validate_input(data: Any) -> list[Issue]:
    schema = _load_schema("designer.input.v1.schema.json")
    issues = _schema_issues(schema, data, "D-IN-SCHEMA")
    if any(i.severity == "error" for i in issues):
        return issues
    return issues + _input_cross_rules(data)


def _input_cross_rules(data: dict[str, Any]) -> list[Issue]:
    issues: list[Issue] = []
    term = data.get("term", {})
    weeks = term.get("weeks")
    assessment = data.get("assessment", {})
    components = assessment.get("components", [])
    outcomes = data.get("outcomes", {})
    clo = outcomes.get("clo", [])
    plo = outcomes.get("plo", [])
    team = data.get("team") or {}

    total = sum(c.get("weight", 0) for c in components)
    if components and abs(total - 100) > 1e-6:
        issues.append(Issue("D-IN-001", "$.assessment.components", f"평가 비중 합계가 {total:g}입니다 (100이어야 함)."))

    for key in ("midterm_week", "final_week"):
        w = term.get(key)
        if w is not None and weeks is not None and not (1 <= w <= weeks):
            issues.append(Issue("D-IN-002", f"$.term.{key}", f"{key} {w}이(가) [1, {weeks}] 범위 밖입니다."))

    clo_ids = [c["id"] for c in clo]
    for dup in sorted({x for x in clo_ids if clo_ids.count(x) > 1}):
        issues.append(Issue("D-IN-003", "$.outcomes.clo", f"CLO id '{dup}'가 중복입니다."))

    plo_ids = {p["id"] for p in plo}
    for c in clo:
        for pid in c.get("plo_ids", []):
            if pid not in plo_ids:
                issues.append(Issue("D-IN-004", f"$.outcomes.clo[{c['id']}]", f"plo_ids의 '{pid}'가 plo에 없습니다."))

    for i, c in enumerate(components):
        for cid in c.get("clo_ids", []):
            if cid not in clo_ids:
                issues.append(Issue("D-IN-005", f"$.assessment.components[{i}]", f"clo_ids의 '{cid}'가 CLO에 없습니다."))

    if team.get("enabled"):
        ts = team.get("team_size")
        if ts is None or ts < 2:
            issues.append(Issue("D-IN-006", "$.team", "팀 사용 시 team_size는 2 이상이어야 합니다."))

    if team.get("enabled") and not any(c.get("type") == "team_project" for c in components):
        issues.append(Issue("D-IN-007", "$.team", "팀을 사용하는데 team_project 평가 요소가 없습니다.", "warning"))

    comp_types = {c.get("type") for c in components}
    for ctype, key in (("midterm", "midterm_week"), ("final", "final_week")):
        if ctype in comp_types and term.get(key) is None:
            issues.append(
                Issue("D-IN-008", "$.assessment.components", f"{ctype} 평가 요소가 있는데 term.{key}가 지정되지 않았습니다.")
            )

    if assessment.get("relative_distribution") and assessment.get("grading_mode") != "relative":
        issues.append(
            Issue("D-IN-009", "$.assessment.relative_distribution", "상대평가가 아닌데 relative_distribution이 있습니다.", "warning")
        )

    for i, n in enumerate(outcomes.get("ncs_units", [])):
        if not n.get("verified"):
            issues.append(
                Issue("D-IN-010", f"$.outcomes.ncs_units[{i}]", "NCS 능력단위 코드가 검증되지 않았습니다(verified: false).", "warning")
            )

    return issues


# ---------------------------------------------------------------------------
# CLO 등장 순서 (뼈대·상세 공용)
# ---------------------------------------------------------------------------

# 성과를 본격적으로 다루는 주차 유형. 복습·평가는 여기에 넣지 않는다.
SUBSTANTIVE_KINDS = frozenset({"lecture", "lab", "team", "presentation"})
# 복습·평가 주차 유형. 이 주차에만 먼저 나오면 순서 오류다.
REVIEW_KINDS = frozenset({"review", "midterm", "final"})


def _clo_first_appearance_issues(
    rows: list[tuple[int | None, str | None, list[str]]],
    code: str,
    path_for_week: Any,
) -> list[Issue]:
    """CLO가 본격 주차보다 앞선 복습·평가 주차에만 먼저 나오면 오류.

    rows: (week, kind, clo_ids) 를 주차 순서대로.
    """
    issues: list[Issue] = []
    first: dict[str, tuple[int | None, str | None]] = {}
    substantive: dict[str, list[int | None]] = {}
    for week, kind, clo_ids in rows:
        for cid in clo_ids:
            if cid not in first:
                first[cid] = (week, kind)
        if kind in SUBSTANTIVE_KINDS:
            for cid in clo_ids:
                substantive.setdefault(cid, []).append(week)

    for cid, (week, kind) in sorted(first.items(), key=lambda kv: (kv[1][0] or 0, kv[0])):
        if kind not in REVIEW_KINDS:
            continue
        later = substantive.get(cid)
        if not later:
            continue
        issues.append(
            Issue(
                code,
                path_for_week(week),
                f"CLO '{cid}'가 본격적으로 다루는 주차({', '.join(f'{w}주' for w in later)})보다 앞선 "
                f"{week}주({kind})에 먼저 나옵니다. 복습·평가 전에 강의·팀·발표 주차에서 먼저 다뤄야 합니다.",
            )
        )
    return issues


# ---------------------------------------------------------------------------
# 뼈대(skeleton) 검사
# ---------------------------------------------------------------------------


def validate_skeleton(data: Any, input_data: Any) -> list[Issue]:
    schema = _load_schema("designer.skeleton.v1.schema.json")
    issues = _schema_issues(schema, data, "D-SK-SCHEMA")
    if any(i.severity == "error" for i in issues):
        return issues
    return issues + _skeleton_cross_rules(data, input_data)


def _skeleton_cross_rules(data: dict[str, Any], input_data: dict[str, Any]) -> list[Issue]:
    issues: list[Issue] = []
    weeks = data.get("weeks", [])
    term = input_data.get("term", {})
    total_weeks = term.get("weeks")
    midterm = term.get("midterm_week")
    final = term.get("final_week")
    clo_ids = {c["id"] for c in input_data.get("outcomes", {}).get("clo", [])}

    if total_weeks is not None and len(weeks) != total_weeks:
        issues.append(Issue("D-SK-001", "$.weeks", f"주차 수 {len(weeks)}가 term.weeks({total_weeks})와 다릅니다."))

    nums = sorted(w.get("week") for w in weeks)
    if nums != list(range(1, len(weeks) + 1)):
        issues.append(Issue("D-SK-002", "$.weeks", "주차 번호가 1부터 연속되지 않거나 중복입니다."))

    kind_by_week = {w.get("week"): w.get("kind") for w in weeks}
    for wk, expected in ((midterm, "midterm"), (final, "final")):
        if wk is not None and wk in kind_by_week and kind_by_week[wk] != expected:
            issues.append(Issue("D-SK-003", f"$.weeks[week={wk}]", f"{wk}주차 kind가 '{expected}'여야 합니다."))
    for w in weeks:
        wk = w.get("week")
        if wk not in (midterm, final) and w.get("kind") in ("midterm", "final"):
            issues.append(Issue("D-SK-003", f"$.weeks[week={wk}]", f"중간/기말 주차가 아닌 {wk}주차에 '{w['kind']}' kind가 있습니다."))

    covered: set[str] = set()
    for w in weeks:
        covered |= set(w.get("clo_ids", []))
    for cid in sorted(clo_ids):
        if cid not in covered:
            issues.append(Issue("D-SK-004", "$.weeks", f"CLO '{cid}'가 어떤 주차에도 연결되지 않았습니다."))

    for w in weeks:
        for cid in w.get("clo_ids", []):
            if cid not in clo_ids:
                issues.append(Issue("D-SK-005", f"$.weeks[week={w.get('week')}]", f"clo_ids의 '{cid}'가 입력 CLO에 없습니다."))

    if len(data.get("sub_questions", [])) > 5:
        issues.append(Issue("D-SK-006", "$.sub_questions", "sub_questions는 5개 이하여야 합니다."))

    rows = [(w.get("week"), w.get("kind"), w.get("clo_ids", [])) for w in weeks]
    issues.extend(_clo_first_appearance_issues(rows, "D-SK-007", lambda wk: f"$.weeks[week={wk}]"))

    return issues


# ---------------------------------------------------------------------------
# 상세(detail) 검사
# ---------------------------------------------------------------------------


def validate_detail(data: Any, input_data: Any, skeleton_data: Any = None) -> list[Issue]:
    schema = _load_schema("designer.detail.v1.schema.json")
    issues = _schema_issues(schema, data, "D-DT-SCHEMA")
    if any(i.severity == "error" for i in issues):
        return issues
    issues = issues + _detail_cross_rules(data, input_data, skeleton_data)
    return _attribute_weeks(issues, data)


# 활동 id / 문항 경로에서 주차를 되찾기 위한 패턴
_UNIT_PATH_RE = re.compile(r"^\$\.units\[(\d+)\]")
_WEEK_META_PATH_RE = re.compile(r"^\$\.extensions\.univ\.week_meta\[(\d+)\]")


def _attribute_weeks(issues: list[Issue], data: dict[str, Any]) -> list[Issue]:
    """검사 결과에 주차를 붙인다. 주차에 귀속되지 않으면 week=None으로 둔다.

    활동 id는 `w<NN>-…`, 단원 id는 `w<NN>` 규약을 쓴다(§4 ID 규칙).
    """
    unit_week: dict[str, int] = {}
    item_week: dict[str, int] = {}
    for i, u in enumerate(data.get("units", [])):
        week = i + 1
        unit_id = u.get("id")
        if isinstance(unit_id, str):
            unit_week.setdefault(unit_id, week)
        for it in u.get("items", []):
            iid = it.get("id")
            if isinstance(iid, str):
                item_week.setdefault(iid, week)

    for it in issues:
        if it.week is not None:
            continue
        m = _UNIT_PATH_RE.match(it.path)
        if m:
            it.week = int(m.group(1)) + 1
            continue
        m = _WEEK_META_PATH_RE.match(it.path)
        if m:
            it.week = int(m.group(1)) + 1
            continue
        target = it.path.split("#", 1)[0]
        if target in item_week:
            it.week = item_week[target]
            continue
        if target in unit_week:
            it.week = unit_week[target]
    return issues


def _detail_cross_rules(data: dict[str, Any], input_data: dict[str, Any], skeleton_data: Any) -> list[Issue]:
    issues: list[Issue] = []
    units = data.get("units", [])
    outcomes = data.get("outcomes", [])
    univ = data.get("extensions", {}).get("univ", {})
    week_meta = univ.get("week_meta", [])
    term = input_data.get("term", {})
    weeks = term.get("weeks")
    input_clo = input_data.get("outcomes", {}).get("clo", [])
    comp_by_type = {c.get("type"): c for c in input_data.get("assessment", {}).get("components", [])}
    amap = univ.get("assessment_map", {})
    cat_id_by_type = {t: v.get("category_id") for t, v in amap.items() if isinstance(v, dict)}

    # CourseSpec lint (오류는 오류, 경고는 경고로 승계)
    spec = csspec.from_data(data)
    for f in cslint.lint(spec):
        sev = "error" if f.is_error else "warning"
        issues.append(
            Issue(
                "D-DT-900" if f.is_error else "D-DT-901",
                f.where,
                f"CourseSpec {f.code} ({f.where}): {f.message}",
                sev,
            )
        )

    if weeks is not None and len(units) != weeks:
        issues.append(Issue("D-DT-001", "$.units", f"단원 수 {len(units)}가 term.weeks({weeks})와 다릅니다."))

    for i, u in enumerate(units):
        expected = f"w{i + 1:02d}"
        if u.get("id") != expected:
            issues.append(Issue("D-DT-002", f"$.units[{i}]", f"단원 id가 '{u.get('id')}'입니다. '{expected}'이어야 합니다."))
        if not u.get("items"):
            issues.append(Issue("D-DT-014", f"$.units[{i}]", f"주차 {i + 1} 단원에 활동이 없습니다(빈 주)."))

    if len(week_meta) != len(units):
        issues.append(Issue("D-DT-003", "$.extensions.univ.week_meta", f"week_meta 수({len(week_meta)})가 단원 수({len(units)})와 다릅니다."))
    else:
        for i, (wm, u) in enumerate(zip(week_meta, units)):
            if wm.get("unit_id") != u.get("id") or wm.get("week") != i + 1:
                issues.append(
                    Issue("D-DT-003", f"$.extensions.univ.week_meta[{i}]", f"week_meta[{i}]이 단원 '{u.get('id')}' / week {i + 1}과 대응하지 않습니다.")
                )

    clo_by_lower = {c["id"].lower(): c for c in input_clo}
    for o in outcomes:
        oid = o.get("id")
        src = clo_by_lower.get(oid) if oid else None
        if src is None:
            issues.append(Issue("D-DT-004", f"$.outcomes[{oid}]", f"outcome id '{oid}'가 입력 CLO(소문자 변환)와 일치하지 않습니다."))
            continue
        if o.get("statement") != src.get("text"):
            issues.append(Issue("D-DT-004", f"$.outcomes[{oid}]", f"'{oid}'의 statement가 입력 CLO와 다릅니다."))
        if o.get("level") != src.get("bloom"):
            issues.append(Issue("D-DT-004", f"$.outcomes[{oid}]", f"'{oid}'의 level이 입력 CLO의 bloom과 다릅니다."))

    outcome_map = univ.get("outcome_map", {})
    for c in input_clo:
        key = c["id"].lower()
        want = sorted(c.get("plo_ids", []))
        got = sorted(outcome_map.get(key) or [])
        if got != want:
            issues.append(Issue("D-DT-005", "$.extensions.univ.outcome_map", f"outcome_map['{key}']({got})가 입력 plo_ids({want})와 다릅니다."))

    cats = data.get("grading", {}).get("categories", [])
    for ctype, comp in comp_by_type.items():
        cid = cat_id_by_type.get(ctype)
        cat = next((c for c in cats if c.get("id") == cid), None)
        if cat is None:
            issues.append(Issue("D-DT-006", "$.grading.categories", f"평가 요소 '{ctype}'의 카테고리('{cid}')가 없습니다."))
        elif abs(cat.get("weight", 0) - comp.get("weight", 0)) > 1e-6:
            issues.append(
                Issue("D-DT-006", f"$.grading.categories[{cat['id']}]", f"카테고리 '{cat['id']}' 가중치 {cat.get('weight'):g}가 입력 비중 {comp.get('weight'):g}과 다릅니다.")
            )
    total_cat = sum(c.get("weight", 0) for c in cats)
    if cats and abs(total_cat - 100) > 1e-6:
        issues.append(Issue("D-DT-006", "$.grading.categories", f"카테고리 가중치 합계가 {total_cat:g}입니다 (100이어야 함)."))
    for ctype, entry in amap.items():
        if not isinstance(entry, dict):
            continue
        comp = comp_by_type.get(ctype)
        if comp is not None and abs(entry.get("weight", 0) - comp.get("weight", 0)) > 1e-6:
            issues.append(
                Issue("D-DT-006", f"$.extensions.univ.assessment_map.{ctype}", f"assessment_map['{ctype}'].weight {entry.get('weight'):g}가 입력 비중 {comp.get('weight'):g}과 다릅니다.")
            )

    for key in ("midterm_week", "final_week"):
        wk = term.get(key)
        if wk is None or not (1 <= wk <= len(units)):
            continue
        unit = units[wk - 1]
        if not any(it.get("type") in ("quiz", "assignment") and it.get("grading") for it in unit.get("items", [])):
            issues.append(Issue("D-DT-007", f"$.units[{wk - 1}]", f"{key} {wk}주차 단원에 grading 있는 시험 항목(quiz/assignment)이 없습니다."))

    team = univ.get("team", {})
    if team.get("enabled"):
        team_cat = cat_id_by_type.get("team_project")
        milestones = [
            it
            for u in units
            for it in u.get("items", [])
            if it.get("type") == "assignment" and it.get("grading", {}).get("category") == team_cat
        ]
        if len(milestones) < 2:
            issues.append(Issue("D-DT-008", "$.units", f"팀 프로젝트 마일스톤(assignment)이 {len(milestones)}개입니다 (2개 이상 필요)."))
        if team.get("peer_evaluation") and not any(it.get("type") == "peer_review" for u in units for it in u.get("items", [])):
            issues.append(Issue("D-DT-008", "$.units", "peer_evaluation이 켜져 있는데 peer_review 활동이 없습니다."))

    assessed: set[str] = set()
    for u in units:
        for it in u.get("items", []):
            if it.get("grading"):
                assessed |= set(it.get("outcomes", []))
    for o in outcomes:
        if o.get("id") not in assessed:
            issues.append(Issue("D-DT-009", f"$.outcomes[{o.get('id')}]", f"'{o.get('id')}'를 평가(grading)하는 활동이 없습니다."))

    if skeleton_data is not None:
        sk_weeks = skeleton_data.get("weeks", [])
        if len(sk_weeks) == len(units) == len(week_meta):
            for i, (sk, u, wm) in enumerate(zip(sk_weeks, units, week_meta)):
                if sk.get("kind") != wm.get("kind"):
                    issues.append(Issue("D-DT-010", f"$.units[{i}]", f"주차 {i + 1}의 kind가 뼈대({sk.get('kind')})와 week_meta({wm.get('kind')})가 다릅니다."))
                if sk.get("title") != u.get("title"):
                    issues.append(Issue("D-DT-010", f"$.units[{i}]", f"주차 {i + 1}의 제목이 뼈대와 다릅니다."))

    all_item_ids = {it.get("id") for u in units for it in u.get("items", [])}
    for ctype, entry in amap.items():
        if not isinstance(entry, dict):
            continue
        for iid in entry.get("item_ids", []):
            if iid not in all_item_ids:
                issues.append(Issue("D-DT-012", f"$.extensions.univ.assessment_map.{ctype}", f"item_ids의 '{iid}'가 활동에 없습니다."))

    sha = univ.get("source_input_sha256")
    if sha:
        actual = canonical_sha256(input_data)
        if sha != actual:
            issues.append(Issue("D-DT-011", "$.extensions.univ.source_input_sha256", f"source_input_sha256({sha[:8]}…)이 입력 해시({actual[:8]}…)와 다릅니다."))

    sk_weeks = (skeleton_data or {}).get("weeks", [])
    rows: list[tuple[int | None, str | None, list[str]]] = []
    for i, u in enumerate(units):
        if i < len(week_meta):
            kind = week_meta[i].get("kind")
        elif i < len(sk_weeks):
            kind = sk_weeks[i].get("kind")
        else:
            kind = None
        oids: set[str] = set()
        for it in u.get("items", []):
            oids |= set(it.get("outcomes", []))
            for q in it.get("questions", []):
                oids |= set(q.get("outcomes", []))
        rows.append((i + 1, kind, sorted(oids)))
    issues.extend(_clo_first_appearance_issues(rows, "D-DT-013", lambda wk: f"$.units[{(wk or 1) - 1}]"))

    return issues


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _print_issues(issues: list[Issue], target: str | None = None) -> None:
    for it in issues:
        line = f"{it.code} — {it.path} — {it.message}"
        if target:
            line = f"{target}: {line}"
        print(line)


def _print_json(issues: list[Issue], target: str | None = None) -> None:
    out = []
    for it in issues:
        d = it.to_dict()
        if target:
            d["target"] = target
        out.append(d)
    print(json.dumps(out, ensure_ascii=False, indent=2))


def _exit_code(issues: list[Issue]) -> int:
    return 1 if any(i.severity == "error" for i in issues) else 0


def _summarize(issues: list[Issue]) -> str:
    errors = sum(1 for i in issues if i.severity == "error")
    warnings = len(issues) - errors
    return f"오류 {errors}건, 경고 {warnings}건"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="validate_designer", description="designer 스키마·교차 규칙 검사기")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("input", help="입력 JSON 검사")
    p.add_argument("file")

    p = sub.add_parser("skeleton", help="뼈대 JSON 검사")
    p.add_argument("file")
    p.add_argument("--input", required=True)

    p = sub.add_parser("detail", help="상세 설계서 검사")
    p.add_argument("file")
    p.add_argument("--input", required=True)
    p.add_argument("--skeleton")

    p = sub.add_parser("all", help="샘플 디렉터리의 세 파일을 한 번에 검사")
    p.add_argument("dir")

    for parser in (sub.choices["input"], sub.choices["skeleton"], sub.choices["detail"], sub.choices["all"]):
        parser.add_argument("--json", action="store_true", help="JSON 출력")

    args = ap.parse_args(argv)

    results: dict[str, list[Issue]] = {}
    status = 0

    if args.cmd == "input":
        issues = validate_input(_load_json(args.file))
        results["input"] = issues
    elif args.cmd == "skeleton":
        input_data = _load_json(args.input)
        issues = validate_skeleton(_load_json(args.file), input_data)
        results["skeleton"] = issues
    elif args.cmd == "detail":
        input_data = _load_json(args.input)
        skeleton_data = _load_json(args.skeleton) if args.skeleton else None
        issues = validate_detail(_load_json(args.file), input_data, skeleton_data)
        results["detail"] = issues
    elif args.cmd == "all":
        d = Path(args.dir)
        input_data = _load_json(str(d / "input.json"))
        results["input"] = validate_input(input_data)
        sk_path = d / "skeleton.json"
        if sk_path.exists():
            results["skeleton"] = validate_skeleton(_load_json(str(sk_path)), input_data)
        results["detail"] = validate_detail(
            _load_json(str(d / "detail.coursespec.json")),
            input_data,
            _load_json(str(sk_path)) if sk_path.exists() else None,
        )

    if args.json:
        all_issues = [it for lst in results.values() for it in lst]
        _print_json(all_issues)
    else:
        for target, issues in results.items():
            print(f"# {target}")
            _print_issues(issues, None)
            print(_summarize(issues))
        total_errors = sum(1 for lst in results.values() for i in lst if i.severity == "error")
        print(f"전체 {_summarize([i for lst in results.values() for i in lst])}")

    status = _exit_code([i for lst in results.values() for i in lst])
    return status


if __name__ == "__main__":
    sys.exit(main())
