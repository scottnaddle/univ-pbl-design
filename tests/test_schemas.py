"""스키마 3종과 샘플 A의 스키마 검증을 확인한다."""

import copy

import pytest

from validate_designer import (
    _load_schema,
    _schema_issues,
    validate_detail,
    validate_input,
    validate_skeleton,
)


def test_schema_ids_and_version():
    for name, expected in (
        ("designer.input.v1.schema.json", "designer.input.v1"),
        ("designer.skeleton.v1.schema.json", "designer.skeleton.v1"),
        ("designer.detail.v1.schema.json", "designer.detail.v1"),
    ):
        schema = _load_schema(name)
        assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
        assert schema["$id"] == f"https://github.com/scottnaddle/univ-pbl-design/schemas/{name}"
        assert expected in schema["$id"] or schema.get("title") == expected


def test_input_schema_const_schema_version(input_data):
    data = copy.deepcopy(input_data)
    data["schema_version"] = "wrong"
    issues = validate_input(data)
    assert any(i.code == "D-IN-SCHEMA" for i in issues)


def test_input_schema_rejects_unknown_property(input_data):
    data = copy.deepcopy(input_data)
    data["course"]["typo_field"] = "x"
    issues = validate_input(data)
    assert any(i.code == "D-IN-SCHEMA" for i in issues)


def test_input_schema_clo_pattern(input_data):
    data = copy.deepcopy(input_data)
    data["outcomes"]["clo"][0]["id"] = "clo1"
    issues = validate_input(data)
    assert any(i.code == "D-IN-SCHEMA" for i in issues)


def test_input_schema_clo_max_8(input_data):
    data = copy.deepcopy(input_data)
    base = data["outcomes"]["clo"][0]
    data["outcomes"]["clo"] = [dict(base, id=f"CLO{i}") for i in range(9)]
    issues = validate_input(data)
    assert any(i.code == "D-IN-SCHEMA" for i in issues)


def test_input_schema_weight_bounds(input_data):
    data = copy.deepcopy(input_data)
    data["assessment"]["components"][0]["weight"] = 150
    issues = validate_input(data)
    assert any(i.code == "D-IN-SCHEMA" for i in issues)


def test_skeleton_schema_rejects_unknown_property(skeleton_data):
    data = copy.deepcopy(skeleton_data)
    data["weeks"][0]["bogus"] = True
    issues = validate_skeleton(data, {})
    assert any(i.code == "D-SK-SCHEMA" for i in issues)


def test_skeleton_schema_sub_questions_max_5(skeleton_data):
    data = copy.deepcopy(skeleton_data)
    data["sub_questions"] = ["q1", "q2", "q3", "q4", "q5", "q6"]
    issues = validate_skeleton(data, {})
    assert any(i.code == "D-SK-SCHEMA" for i in issues)


def test_detail_schema_resolves_coursespec_ref():
    schema = _load_schema("designer.detail.v1.schema.json")
    assert schema["allOf"][0]["$ref"] == "https://github.com/scottnaddle/coursespec/schema/coursespec.schema.json"


def test_detail_schema_requires_univ(input_data):
    data = {
        "coursespec": "0.2",
        "id": "x",
        "title": "t",
        "units": [{"id": "w01", "title": "t", "items": []}],
    }
    schema = _load_schema("designer.detail.v1.schema.json")
    issues = _schema_issues(schema, data, "D-DT-SCHEMA")
    assert any("extensions" in i.message or "extensions" in i.path for i in issues)


def test_detail_schema_univ_additional_properties(detail_data):
    data = copy.deepcopy(detail_data)
    data["extensions"]["univ"]["bogus"] = True
    issues = validate_detail(data, {})
    assert any(i.code == "D-DT-SCHEMA" for i in issues)
