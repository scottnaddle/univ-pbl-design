"""교차 규칙마다 실패 사례를 샘플 A를 deepcopy해 변조해 확인한다."""

import copy

import pytest

import validate_designer as vd


def codes(issues):
    return [i.code for i in issues]


# ---------------------------------------------------------------------------
# 입력(input)
# ---------------------------------------------------------------------------


def test_D_IN_001_weight_sum(input_data):
    data = copy.deepcopy(input_data)
    data["assessment"]["components"][0]["weight"] = 11
    assert "D-IN-001" in codes(vd.validate_input(data))


def test_D_IN_002_midterm_out_of_range(input_data):
    data = copy.deepcopy(input_data)
    data["term"]["midterm_week"] = 99
    assert "D-IN-002" in codes(vd.validate_input(data))


def test_D_IN_003_duplicate_clo(input_data):
    data = copy.deepcopy(input_data)
    data["outcomes"]["clo"].append(copy.deepcopy(data["outcomes"]["clo"][0]))
    assert "D-IN-003" in codes(vd.validate_input(data))


def test_D_IN_004_unknown_plo(input_data):
    data = copy.deepcopy(input_data)
    data["outcomes"]["clo"][0]["plo_ids"] = ["PLO99"]
    assert "D-IN-004" in codes(vd.validate_input(data))


def test_D_IN_005_unknown_clo_in_assessment(input_data):
    data = copy.deepcopy(input_data)
    data["assessment"]["components"][1]["clo_ids"] = ["CLO99"]
    assert "D-IN-005" in codes(vd.validate_input(data))


def test_D_IN_006_team_size_too_small(input_data):
    data = copy.deepcopy(input_data)
    data["team"]["team_size"] = 1
    assert "D-IN-006" in codes(vd.validate_input(data))


def test_D_IN_007_team_without_team_project_warning(input_data):
    data = copy.deepcopy(input_data)
    data["assessment"]["components"] = [c for c in data["assessment"]["components"] if c["type"] != "team_project"]
    issues = vd.validate_input(data)
    assert any(i.code == "D-IN-007" and i.severity == "warning" for i in issues)


def test_D_IN_008_midterm_component_no_week(input_data):
    data = copy.deepcopy(input_data)
    data["term"].pop("midterm_week")
    assert "D-IN-008" in codes(vd.validate_input(data))


def test_D_IN_009_relative_distribution_non_relative_warning(input_data):
    data = copy.deepcopy(input_data)
    data["assessment"]["grading_mode"] = "absolute"
    data["assessment"]["relative_distribution"] = {"A": 30, "B": 40}
    issues = vd.validate_input(data)
    assert any(i.code == "D-IN-009" and i.severity == "warning" for i in issues)


def test_D_IN_010_ncs_unverified_warning(input_data):
    data = copy.deepcopy(input_data)
    data["outcomes"]["ncs_units"] = [{"code": "020101", "name": "가상", "level": 4, "verified": False}]
    issues = vd.validate_input(data)
    assert any(i.code == "D-IN-010" and i.severity == "warning" for i in issues)


# ---------------------------------------------------------------------------
# 뼈대(skeleton)
# ---------------------------------------------------------------------------


def test_D_SK_001_week_count(skeleton_data, input_data):
    data = copy.deepcopy(skeleton_data)
    data["weeks"] = data["weeks"][:-1]
    assert "D-SK-001" in codes(vd.validate_skeleton(data, input_data))


def test_D_SK_002_duplicate_week_number(skeleton_data, input_data):
    data = copy.deepcopy(skeleton_data)
    data["weeks"][1]["week"] = 1
    assert "D-SK-002" in codes(vd.validate_skeleton(data, input_data))


def test_D_SK_003_midterm_kind(skeleton_data, input_data):
    data = copy.deepcopy(skeleton_data)
    data["weeks"][7]["kind"] = "lecture"
    assert "D-SK-003" in codes(vd.validate_skeleton(data, input_data))


def test_D_SK_004_clo_unconnected(skeleton_data, input_data):
    data = copy.deepcopy(skeleton_data)
    for w in data["weeks"]:
        w["clo_ids"] = [c for c in w["clo_ids"] if c != "CLO4"]
    assert "D-SK-004" in codes(vd.validate_skeleton(data, input_data))


def test_D_SK_005_unknown_clo(skeleton_data, input_data):
    data = copy.deepcopy(skeleton_data)
    data["weeks"][0]["clo_ids"] = ["CLO99"]
    assert "D-SK-005" in codes(vd.validate_skeleton(data, input_data))


def test_D_SK_006_sub_questions_over_5(skeleton_data, input_data):
    data = copy.deepcopy(skeleton_data)
    data["sub_questions"] = ["a", "b", "c", "d", "e", "f"]
    assert "D-SK-006" in codes(vd._skeleton_cross_rules(data, input_data))


def test_D_SK_007_clo_appears_first_in_review_week(skeleton_data, input_data):
    # 7주(복습)에 CLO4를 넣고, CLO4를 본격적으로 다루는 9주(강의)·14주(팀)는 그대로 둔다.
    data = copy.deepcopy(skeleton_data)
    data["weeks"][6]["clo_ids"] = ["CLO4"]
    issues = vd.validate_skeleton(data, input_data)
    assert "D-SK-007" in codes(issues)
    assert any(i.path == "$.weeks[week=7]" for i in issues if i.code == "D-SK-007")


def test_D_SK_007_review_week_after_substantive_week_passes(skeleton_data, input_data):
    # 10주(복습)에 CLO2·CLO4를 넣어도 각각 2~6주, 9주에서 이미 본격적으로 다뤘으므로 순서 오류가 아니다.
    data = copy.deepcopy(skeleton_data)
    data["weeks"][9]["kind"] = "review"
    data["weeks"][9]["clo_ids"] = ["CLO2", "CLO4"]
    issues = vd.validate_skeleton(data, input_data)
    assert "D-SK-007" not in codes(issues)


def test_D_SK_007_clo_only_in_review_weeks_passes(skeleton_data, input_data):
    # 본격 주차가 아예 없는 CLO는 순서 비교 대상이 아니다(연결 여부는 D-SK-004의 몫).
    data = copy.deepcopy(skeleton_data)
    for w in data["weeks"]:
        if w["week"] in (9, 14, 15):
            w["clo_ids"] = [c for c in w["clo_ids"] if c != "CLO4"]
    data["weeks"][6]["clo_ids"] = ["CLO1", "CLO4"]
    data["weeks"][7]["clo_ids"] = ["CLO1", "CLO4"]
    issues = vd.validate_skeleton(data, input_data)
    assert "D-SK-007" not in codes(issues)


def test_D_SK_007_sample_a_unchanged_passes(skeleton_data, input_data):
    assert "D-SK-007" not in codes(vd.validate_skeleton(skeleton_data, input_data))


# ---------------------------------------------------------------------------
# 상세(detail)
# ---------------------------------------------------------------------------


def test_D_DT_001_unit_count(detail_data, input_data):
    data = copy.deepcopy(detail_data)
    data["units"] = data["units"][:-1]
    assert "D-DT-001" in codes(vd.validate_detail(data, input_data))


def test_D_DT_002_unit_id_order(detail_data, input_data):
    data = copy.deepcopy(detail_data)
    data["units"][2]["id"] = "w03x"
    assert "D-DT-002" in codes(vd.validate_detail(data, input_data))


def test_D_DT_003_week_meta_mismatch(detail_data, input_data):
    data = copy.deepcopy(detail_data)
    data["extensions"]["univ"]["week_meta"][0]["unit_id"] = "w02"
    assert "D-DT-003" in codes(vd.validate_detail(data, input_data))


def test_D_DT_004_outcome_statement_mismatch(detail_data, input_data):
    data = copy.deepcopy(detail_data)
    data["outcomes"][0]["statement"] = "다른 문구"
    assert "D-DT-004" in codes(vd.validate_detail(data, input_data))


def test_D_DT_005_outcome_map_mismatch(detail_data, input_data):
    data = copy.deepcopy(detail_data)
    data["extensions"]["univ"]["outcome_map"]["clo1"] = ["PLO2"]
    assert "D-DT-005" in codes(vd.validate_detail(data, input_data))


def test_D_DT_006_category_weight_mismatch(detail_data, input_data):
    data = copy.deepcopy(detail_data)
    data["grading"]["categories"][1]["weight"] = 30
    assert "D-DT-006" in codes(vd.validate_detail(data, input_data))


def test_D_DT_007_midterm_missing_exam(detail_data, input_data):
    data = copy.deepcopy(detail_data)
    data["units"][7]["items"][0].pop("grading")
    assert "D-DT-007" in codes(vd.validate_detail(data, input_data))


def test_D_DT_008_peer_evaluation_missing_peer_review(detail_data, input_data):
    data = copy.deepcopy(detail_data)
    data["units"][13]["items"] = [i for i in data["units"][13]["items"] if i["type"] != "peer_review"]
    assert "D-DT-008" in codes(vd.validate_detail(data, input_data))


def test_D_DT_008_team_milestones_under_2(detail_data, input_data):
    data = copy.deepcopy(detail_data)
    data["extensions"]["univ"]["assessment_map"].pop("team_project")
    assert "D-DT-008" in codes(vd.validate_detail(data, input_data))


def test_D_DT_009_clo_not_assessed(detail_data, input_data):
    data = copy.deepcopy(detail_data)
    for u in data["units"]:
        for it in u["items"]:
            it["outcomes"] = [o for o in it.get("outcomes", []) if o != "clo4"]
    assert "D-DT-009" in codes(vd.validate_detail(data, input_data))


def test_D_DT_010_skeleton_title_mismatch(detail_data, input_data, skeleton_data):
    sk = copy.deepcopy(skeleton_data)
    sk["weeks"][0]["title"] = "다른 제목"
    assert "D-DT-010" in codes(vd.validate_detail(detail_data, input_data, sk))


def test_D_DT_011_source_hash_mismatch(detail_data, input_data):
    data = copy.deepcopy(detail_data)
    data["extensions"]["univ"]["source_input_sha256"] = "0" * 64
    assert "D-DT-011" in codes(vd.validate_detail(data, input_data))


def test_D_DT_012_assessment_map_item_missing(detail_data, input_data):
    data = copy.deepcopy(detail_data)
    data["extensions"]["univ"]["assessment_map"]["midterm"]["item_ids"] = ["w08-nonexistent"]
    assert "D-DT-012" in codes(vd.validate_detail(data, input_data))


def test_D_DT_013_clo_appears_first_in_review_week(detail_data, input_data, skeleton_data):
    # 7주 복습 활동에 CLO4만 먼저 넣는다. 본격 주차(9주 윤리 강의 등)는 그대로.
    data = copy.deepcopy(detail_data)
    data["units"][6]["items"][0]["outcomes"] = ["clo4"]
    issues = vd.validate_detail(data, input_data, skeleton_data)
    assert "D-DT-013" in codes(issues)
    assert any(i.path == "$.units[6]" for i in issues if i.code == "D-DT-013")


def test_D_DT_013_sample_a_unchanged_passes(detail_data, input_data, skeleton_data):
    assert "D-DT-013" not in codes(vd.validate_detail(detail_data, input_data, skeleton_data))


# ---------------------------------------------------------------------------
# CourseSpec lint 연동
# ---------------------------------------------------------------------------


def test_lint_e002_unknown_outcome_reference(detail_data, input_data):
    data = copy.deepcopy(detail_data)
    data["units"][0]["items"][0]["outcomes"] = ["clo9"]
    issues = vd.validate_detail(data, input_data)
    assert any(i.code == "D-DT-900" and "E002" in i.message and i.severity == "error" for i in issues)
