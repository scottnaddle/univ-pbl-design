"""단위 B — 주 단위 재생성·검증 루프(픽스처 전용).

증명하는 것:
    1. 15주 중 14주만 있는 상세 → 주 단위 검사 실패 → 빈 주를 채우면 오류 0
    2. 퀴즈 완료 조건 오류 → 실패 → 그 주만 교체하면 오류 0
    3. 실패한 주만 재시도·교체되고 다른 주는 건드리지 않는다
    4. LLM 실호출은 기본 경로가 아니고, 로그에 응답 본문·비밀이 남지 않는다
"""

import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest

import validate_designer as vd
import validate_design_loop as vl

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "week-loop"


def codes(issues):
    return [i.code for i in issues]


def _load_fixture(name):
    return json.loads((FIXTURES / name).read_text("utf-8"))


# ---------------------------------------------------------------------------
# 시나리오 1: 15주 중 14주만 → 빈 주 채우기
# ---------------------------------------------------------------------------


def _detail_without_week_15(detail_data):
    data = copy.deepcopy(detail_data)
    data["units"] = data["units"][:14]
    data["extensions"]["univ"]["week_meta"] = data["extensions"]["univ"]["week_meta"][:14]
    return data


def test_missing_week_is_reported_before_retry(detail_data, input_data, skeleton_data):
    data = _detail_without_week_15(detail_data)
    result = vl.run_loop(data, input_data, skeleton_data)
    assert not result.converged
    assert "D-DT-014" in result.error_codes
    assert result.retry_weeks == [15]


def test_week_loop_fills_bare_week_and_converges(detail_data, input_data, skeleton_data):
    data = _detail_without_week_15(detail_data)
    regen = vl.FixtureRegenerator.from_data(_load_fixture("fill-week-15.json"))
    result = vl.run_loop(data, input_data, skeleton_data, regen)

    assert result.converged
    assert result.error_codes == []
    assert regen.calls == [15]
    assert len(result.detail["units"]) == 15
    assert vd.validate_detail(result.detail, input_data, skeleton_data) == []


def test_week_loop_only_replaces_failed_week(detail_data, input_data, skeleton_data):
    data = _detail_without_week_15(detail_data)
    before = copy.deepcopy(data["units"][:14])
    regen = vl.FixtureRegenerator.from_data(_load_fixture("fill-week-15.json"))
    result = vl.run_loop(data, input_data, skeleton_data, regen)

    assert result.detail["units"][:14] == before
    assert result.detail["units"][14]["id"] == "w15"


def test_bare_week_fails_before_fill(detail_data, input_data, skeleton_data):
    # 빈 단원을 자리만 채워 넣어도 활동이 없으면 그 주는 실패한다(빈 주 검사 D-DT-014).
    data = copy.deepcopy(detail_data)
    data["units"][14] = {"id": "w15", "title": "기말고사 및 최종 발표", "items": []}
    week = vl.check_week(data, input_data, skeleton_data, 15)
    assert "D-DT-900" not in codes(week)
    result = vl.run_loop(data, input_data, skeleton_data)
    assert not result.converged
    assert result.retry_weeks == [15]


# ---------------------------------------------------------------------------
# 시나리오 2: 퀴즈 완료 조건 오류 → 그 주만 교체
# ---------------------------------------------------------------------------


def _detail_with_bad_quiz_completion(detail_data):
    # 3주 확인 퀴즈(무성적)에 'pass' 완료 조건을 넣어 CourseSpec E008을 만든다.
    data = copy.deepcopy(detail_data)
    data["units"][2]["items"][1]["completion"] = {"mode": "pass"}
    return data


def test_bad_quiz_completion_fails_week(detail_data, input_data, skeleton_data):
    data = _detail_with_bad_quiz_completion(detail_data)
    week3 = vl.check_week(data, input_data, skeleton_data, 3)
    assert "D-DT-900" in codes(week3)
    assert all(i.week == 3 for i in week3)

    result = vl.run_loop(data, input_data, skeleton_data)
    assert not result.converged
    assert result.retry_weeks == [3]
    assert "D-DT-900" in result.error_codes


def test_week_loop_fixes_quiz_completion_and_converges(detail_data, input_data, skeleton_data):
    data = _detail_with_bad_quiz_completion(detail_data)
    regen = vl.FixtureRegenerator.from_data(_load_fixture("fix-week-03.json"))
    result = vl.run_loop(data, input_data, skeleton_data, regen)

    assert result.converged
    assert result.error_codes == []
    assert regen.calls == [3]
    assert result.detail["units"][2]["items"][1]["completion"] == {"mode": "view"}
    assert vd.validate_detail(result.detail, input_data, skeleton_data) == []


def test_other_weeks_untouched_when_fixing_one(detail_data, input_data, skeleton_data):
    data = _detail_with_bad_quiz_completion(detail_data)
    regen = vl.FixtureRegenerator.from_data(_load_fixture("fix-week-03.json"))
    result = vl.run_loop(data, input_data, skeleton_data, regen)
    assert [u for i, u in enumerate(result.detail["units"]) if i != 2] == [
        u for i, u in enumerate(data["units"]) if i != 2
    ]


# ---------------------------------------------------------------------------
# 루프 고정: 실패 → 재시도 → 통과 라운드 기록
# ---------------------------------------------------------------------------


def test_rounds_record_failure_then_success(detail_data, input_data, skeleton_data):
    data = _detail_with_bad_quiz_completion(detail_data)
    regen = vl.FixtureRegenerator.from_data(_load_fixture("fix-week-03.json"))
    result = vl.run_loop(data, input_data, skeleton_data, regen)

    assert [r.number for r in result.rounds] == [1, 2]
    assert result.rounds[0].retry_weeks == [3]
    assert result.rounds[0].replaced_weeks == [3]
    assert result.rounds[1].error_codes == []


def test_loop_stops_at_max_rounds_when_regenerator_keeps_failing(detail_data, input_data, skeleton_data):
    data = _detail_with_bad_quiz_completion(detail_data)
    broken = copy.deepcopy(data["units"][2])
    # 고치지 않는 재생성기: 매번 같은 잘못된 3주를 돌려준다.
    regen = vl.FixtureRegenerator.from_data(
        {"weeks": {"3": {"week": 3, "unit": broken, "week_meta": detail_data["extensions"]["univ"]["week_meta"][2]}}}
    )
    result = vl.run_loop(data, input_data, skeleton_data, regen, max_rounds=2)

    assert not result.converged
    assert regen.calls == [3, 3]
    assert [r.number for r in result.rounds] == [1, 2]
    assert result.retry_weeks == [3]


def test_global_only_error_stops_without_week_retry(detail_data, input_data, skeleton_data):
    # outcome 문구 불일치는 문서 전역 문제라 주 단위 교체로 풀 수 없다. 재시도 주차 없이 멈춘다.
    data = copy.deepcopy(detail_data)
    data["outcomes"][0]["statement"] = "다른 문구"
    regen = vl.FixtureRegenerator.from_data(_load_fixture("fix-week-03.json"))
    result = vl.run_loop(data, input_data, skeleton_data, regen)

    assert not result.converged
    assert result.error_codes == ["D-DT-004"]
    assert result.retry_weeks == []
    assert regen.calls == []


# ---------------------------------------------------------------------------
# 단위 A 규칙(CLO 등장 순서)도 재시도 대상 주차로 이어진다
# ---------------------------------------------------------------------------


def test_clo_order_rule_targets_week_for_retry(detail_data, input_data, skeleton_data):
    # 7주 복습 활동에 CLO4만 먼저 넣는다 → D-DT-013(주 간 규칙) 위반 → 7주만 재시도.
    data = copy.deepcopy(detail_data)
    data["units"][6]["items"][0]["outcomes"] = ["clo4"]
    result = vl.run_loop(data, input_data, skeleton_data)

    assert not result.converged
    assert "D-DT-013" in result.error_codes
    assert result.retry_weeks == [7]

    regen = vl.FixtureRegenerator.from_data(
        {"weeks": {"7": {"week": 7, "unit": detail_data["units"][6], "week_meta": detail_data["extensions"]["univ"]["week_meta"][6]}}}
    )
    fixed = vl.run_loop(data, input_data, skeleton_data, regen)
    assert fixed.converged
    assert regen.calls == [7]


# ---------------------------------------------------------------------------
# LLM은 인터페이스만, 기본 경로 아님 / 로그에 본문·비밀 없음
# ---------------------------------------------------------------------------


def test_llm_regenerator_is_not_active_by_default():
    with pytest.raises(NotImplementedError):
        vl.LlmRegenerator()


def test_cli_default_path_is_fixture_and_converges(tmp_path, detail_data, input_data, skeleton_data):
    detail = _detail_with_bad_quiz_completion(detail_data)
    detail_path = tmp_path / "detail.json"
    detail_path.write_text(json.dumps(detail, ensure_ascii=False), "utf-8")
    input_path = tmp_path / "input.json"
    input_path.write_text(json.dumps(input_data, ensure_ascii=False), "utf-8")
    sk_path = tmp_path / "skeleton.json"
    sk_path.write_text(json.dumps(skeleton_data, ensure_ascii=False), "utf-8")

    proc = subprocess.run(
        [
            sys.executable,
            str(ROOT / "tools" / "validate_design_loop.py"),
            "--input", str(input_path),
            "--skeleton", str(sk_path),
            "--detail", str(detail_path),
            "--fixtures", str(FIXTURES / "fix-week-03.json"),
            "--json",
        ],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    payload = json.loads(proc.stdout)
    assert payload["converged"] is True
    assert payload["error_codes"] == []
    assert payload["retry_weeks"] == []


def test_cli_without_fixtures_reports_retry_week(tmp_path, detail_data, input_data, skeleton_data):
    detail = _detail_with_bad_quiz_completion(detail_data)
    detail_path = tmp_path / "detail.json"
    detail_path.write_text(json.dumps(detail, ensure_ascii=False), "utf-8")
    input_path = tmp_path / "input.json"
    input_path.write_text(json.dumps(input_data, ensure_ascii=False), "utf-8")

    proc = subprocess.run(
        [
            sys.executable,
            str(ROOT / "tools" / "validate_design_loop.py"),
            "--input", str(input_path),
            "--detail", str(detail_path),
            "--json",
        ],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 1
    payload = json.loads(proc.stdout)
    assert payload["converged"] is False
    assert payload["retry_weeks"] == [3]


def test_cli_log_has_no_activity_body_or_secret(tmp_path, detail_data, input_data, skeleton_data):
    data = copy.deepcopy(detail_data)
    secret = "CANARY-7f3d9b-DO-NOT-LEAK"
    data["units"][2]["items"][1]["content"] = f"본문 비밀 {secret}"
    data["units"][2]["items"][1]["completion"] = {"mode": "pass"}
    detail_path = tmp_path / "detail.json"
    detail_path.write_text(json.dumps(data, ensure_ascii=False), "utf-8")
    input_path = tmp_path / "input.json"
    input_path.write_text(json.dumps(input_data, ensure_ascii=False), "utf-8")

    proc = subprocess.run(
        [
            sys.executable,
            str(ROOT / "tools" / "validate_design_loop.py"),
            "--input", str(input_path),
            "--detail", str(detail_path),
            "--fixtures", str(FIXTURES / "fix-week-03.json"),
        ],
        capture_output=True,
        text=True,
    )
    combined = proc.stdout + proc.stderr
    assert secret not in combined
    assert "본문 비밀" not in combined
    assert proc.returncode == 0


def test_log_line_reports_codes_and_weeks_only(detail_data, input_data, skeleton_data):
    data = _detail_with_bad_quiz_completion(detail_data)
    result = vl.run_loop(data, input_data, skeleton_data)
    line = vl.log_line(result)
    assert "D-DT-900" in line
    assert "재시도 대상 주차 [3]" in line
    assert "3주차 확인 퀴즈" not in line  # 활동 제목(본문)은 남기지 않는다


# ---------------------------------------------------------------------------
# 샘플 A 회귀
# ---------------------------------------------------------------------------


def test_sample_a_passes_week_loop(detail_data, input_data, skeleton_data):
    result = vl.run_loop(detail_data, input_data, skeleton_data)
    assert result.converged
    assert result.error_codes == []
    assert result.retry_weeks == []
