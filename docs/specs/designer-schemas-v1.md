# designer-schemas-v1 — 스키마·규칙 문서

- 대상: `designer.input.v1`, `designer.skeleton.v1`, `designer.detail.v1`
- 스키마: JSON Schema 2020-12, `$id`는 `https://github.com/scottnaddle/univ-pbl-design/schemas/<name>.schema.json`
- 키는 영어, `description`은 한국어. 코드·키는 영어, 문서·문구는 한국어.

## 1. 스키마 3종 개요

| 스키마 | 역할 | 최상위 |
|---|---|---|
| `designer.input.v1` | 교수자 입력(1단계). 사양 §2.2(A)를 정식 스키마로 옮김 | `institution, course, term, outcomes, assessment, context, team, syllabus, instructor_notes` |
| `designer.skeleton.v1` | 뼈대(2단계). 핵심 탐구질문 + 주차 목차 | `driving_question, weeks` + `title, sub_questions, problem_situation, final_product, real_audience` |
| `designer.detail.v1` | 상세(3단계) = CourseSpec 0.2 본문 + `extensions.univ` | `allOf: [CourseSpec 스키마 $ref, univ 제약]` |
| (도구) `tools/validate_design_loop.py` | 주 단위 재생성·검증 루프(스키마 아님, 픽스처 기본) | §3 「주 단위 재생성·검증 루프」 |

- 세 스키마 모두 모든 객체에 `additionalProperties: false`(오타 방지). 단 `instructor_notes`는 string.
- `schema_version`(선택, 있으면 const): 각각 `designer.input.v1` / `designer.skeleton.v1` / `designer.detail.v1`.
- `detail.v1`은 별도 최상위 키를 만들지 않고 CourseSpec 본문을 그대로 쓴다. CourseSpec 최상위가
  `additionalProperties:false`라 대학 필드는 `extensions.univ` 안에만 둔다.

## 2. 핵심 필드표

### input.v1

| 필드 | 제약 |
|---|---|
| `institution` | 필수 `university, department`. `institution_type`: `4yr/college2_3yr/graduate` |
| `course` | 필수 `name, category, credits`. `credits > 0`, `enrollment ≥ 1`, `delivery`: `face_to_face/online/blended/flipped`, `language`: `ko/en/bilingual`(기본 ko) |
| `term` | 필수 `weeks`. `weeks ∈ {15,16}`, `midterm_week/final_week` 정수 |
| `outcomes.clo` | 1~8개, 필수 `id, text`. `id` 패턴 `^CLO[0-9]+$`, `bloom` enum, `plo_ids` 배열 |
| `outcomes.plo` | 필수 `id, text`. `id` 패턴 `^PLO[0-9]+$` |
| `outcomes.ncs_units` | 선택. `code` 문자열, `verified` boolean(기본 false). code는 지어내지 않음 |
| `assessment` | 필수 `components, grading_mode`. `grading_mode`: `relative/absolute/pass_fail`. `component.weight 0~100`, `component.type` enum |
| `team` | `enabled, team_size, formation(instructor/random/self), peer_evaluation` |

### skeleton.v1

| 필드 | 제약 |
|---|---|
| `weeks` | 배열. 항목 필수 `week, title, kind`. `kind` enum, `mode` enum, `clo_ids` 패턴 `^CLO[0-9]+$` |
| `sub_questions` | 최대 5개 |

### detail.v1 (`extensions.univ`)

| 필드 | 설명 |
|---|---|
| `schema_version` | `designer.detail.v1` |
| `institution` | 대학/단과대/학과/기관유형 |
| `course` | 학수번호·이수구분·대상학년·학점·시수·수강인원·수업방식·언어 |
| `term` | 연도·학기·주차수·중간/기말 주차 |
| `plo` | 학과 PLO 목록 |
| `outcome_map` | CourseSpec outcome id(소문자 CLO) → PLO id 배열 |
| `core_competencies` | 핵심역량 문자열 배열 |
| `ncs_units` | NCS 능력단위(선택) |
| `grading_mode` | 상대/절대/P/F |
| `relative_distribution` | 선택, 안내용 |
| `assessment_map` | 평가요소 type → `{weight, category_id, item_ids[]}` |
| `team` | 팀 사용·크기·편성·동료평가 |
| `week_meta` | `{week, unit_id, kind, mode}` |
| `context` | 산학·지역 연계 맥락 |
| `source_input_sha256` | 선택. 입력 JSON의 SHA-256(정규 직렬화) |

## 3. 교차 규칙 표 (스키마로 못 잡는 것, `tools/validate_designer.py`)

### 입력 D-IN-xxx

| 코드 | 내용 | 수준 |
|---|---|---|
| D-IN-001 | 평가 비중 합계 = 100 | 오류 |
| D-IN-002 | `midterm_week/final_week ∈ [1, weeks]` | 오류 |
| D-IN-003 | CLO id 중복 없음 | 오류 |
| D-IN-004 | `clo.plo_ids ⊂ plo id` | 오류 |
| D-IN-005 | `assessment.clo_ids ⊂ CLO id` | 오류 |
| D-IN-006 | 팀 사용 시 `team_size ≥ 2` | 오류 |
| D-IN-007 | 팀 사용 + `team_project` 요소 없음 | 경고 |
| D-IN-008 | midterm/final 컴포넌트 있는데 해당 week 미지정 | 오류 |
| D-IN-009 | relative 모드 아닌데 `relative_distribution` 있음 | 경고 |
| D-IN-010 | `ncs_units`에 `verified:false` 있음(환각 방지) | 경고 |

### 뼈대 D-SK-xxx (입력 필요)

| 코드 | 내용 | 수준 |
|---|---|---|
| D-SK-001 | 주차 수 = `term.weeks` | 오류 |
| D-SK-002 | 주차 번호 1..N 연속·중복 없음 | 오류 |
| D-SK-003 | 중간/기말 주차 kind가 midterm/final, 그 외 주차에 midterm/final 없음 | 오류 |
| D-SK-004 | 모든 CLO가 최소 한 주차에 연결 | 오류 |
| D-SK-005 | `clo_ids ⊂ 입력 CLO` | 오류 |
| D-SK-006 | `sub_questions ≤ 5` | 오류 |
| D-SK-007 | CLO가 본격 주차보다 앞선 복습·평가 주차에만 먼저 나오지 않음(아래 「CLO 등장 순서 규칙」) | 오류 |

`mode` 없는 주차는 `course.delivery`로 간주(정규화).

### 상세 D-DT-xxx (입력 필요, 뼈대 선택)

| 코드 | 내용 | 수준 |
|---|---|---|
| D-DT-900 | CourseSpec lint 오류(E-code) | 오류 |
| D-DT-901 | CourseSpec lint 경고(W-code) | 경고 |
| D-DT-001 | 단원 수 = `term.weeks` | 오류 |
| D-DT-002 | 단원 id = `w01..` 순서 | 오류 |
| D-DT-003 | `week_meta`와 단원 대응 | 오류 |
| D-DT-004 | outcomes id가 입력 CLO(소문자)와 일치하고 statement·level 동일 | 오류 |
| D-DT-005 | `outcome_map`이 입력 `clo.plo_ids`와 일치 | 오류 |
| D-DT-006 | `grading.categories`/`assessment_map` 가중치가 입력 assessment와 일치(합 100) | 오류 |
| D-DT-007 | 중간·기말 주차 단원에 grading 있는 시험 항목(quiz/assignment) 존재 | 오류 |
| D-DT-008 | 팀 사용 시 team_project 마일스톤(assignment) ≥2, peer_evaluation이면 peer_review 존재 | 오류 |
| D-DT-009 | 모든 CLO에 grading 있는 활동 ≥1 (lint W101/W102와 별개로 오류 승격) | 오류 |
| D-DT-010 | 뼈대가 있으면 뼈대 주차 title·kind와 단원 대응 | 오류 |
| D-DT-011 | `source_input_sha256`(있으면)이 입력 해시와 일치 | 오류 |
| D-DT-012 | `assessment_map.item_ids`가 실제 활동 id를 참조 | 오류 |
| D-DT-013 | CLO가 본격 주차보다 앞선 복습·평가 주차에만 먼저 나오지 않음(아래 「CLO 등장 순서 규칙」) | 오류 |
| D-DT-014 | 주차 단원에 활동이 없음(빈 주). 검사기와 주 단위 루프가 함께 쓴다 | 오류 |

### CLO 등장 순서 규칙 (D-SK-007 / D-DT-013)

한 CLO의 **첫 등장 주차**가 그 CLO를 본격적으로 다루는 주차보다 앞선 복습·평가 주차이면 오류다.

- 본격 주차(`kind`): `lecture`, `lab`, `team`, `presentation`.
- 복습·평가 주차(`kind`): `review`, `midterm`, `final`.
- `orientation`·`holiday`는 순서 판단에서 제외한다(어느 쪽으로도 세지 않음).
- 같은 주차에 본격 활동과 복습 활동이 섞여 있으면 그 주차의 `kind` 하나로 판단한다.
- 본격 주차가 아예 없는 CLO는 이 규칙의 대상이 아니다(연결 여부는 D-SK-004·D-DT-009의 몫).
- 뼈대는 `weeks[].clo_ids`로, 상세는 단원 활동(`items[].outcomes`, 문항 `questions[].outcomes`)의 합집합으로
  판단한다. 상세의 주차 `kind`는 `extensions.univ.week_meta[].kind`를 쓰고, 없으면 뼈대 `weeks[].kind`를 쓴다.
- 배경(핸드오프 지적): 7주 복습에 CLO4가 있는데 CLO4를 본격적으로 다루는 9주 윤리 강의보다 앞서는 유형.
  샘플 A는 7주 복습이 CLO1(1·3주에서 이미 다룸)만 쓰므로 9주 CLO4 첫 등장이 문제되지 않는다(오류 0 유지).

### 주 단위 재생성·검증 루프 (`tools/validate_design_loop.py`)

상세를 15주 한꺼번에 검사하지 않고 **주 단위로 검사 → 실패한 주만 교체 → 다시 검사**한다.
LLM 실호출은 인터페이스(`WeekRegenerator`)만 두고 기본 경로는 로컬 픽스처다(D6 확정 전 실호출 없음).

- 입력: `--input` / `--skeleton`(선택) / `--detail` / `--fixtures`(주차별 교체 조각, 선택) / `--max-rounds`(기본 3)
- 출력: 오류 코드, 재시도 대상 주차, 라운드별 교체 주차. `--json`이면 위 항목을 구조화해 낸다.
- 주 단위 규칙: 문서 전체에서만 판단하는 규칙은 주 단위에서 빼고 라운드마다 전체 문서로 한 번 본다.
  - 주 단위에서 빼는 교차 규칙: D-DT-001, 003, 008, 009, 011, 012, 013
  - 주 단위에서 빼는 lint: E001, E003, E004, E006, E014~E017, W101, W102, W104, W108, W111~W113, W115
- 빈 주: 1..`term.weeks` 중 단원이 없거나 id가 `wNN`과 어긋나면 D-DT-014(오류)로 잡아 그 주를 재시도 대상에 넣는다.
- 조각 하나는 `{week, unit, week_meta}`다. 교체는 그 주의 단원·week_meta만 바꾸고 다른 주는 건드리지 않는다.
- 로그에는 오류 코드·주차·건수만 남긴다. 응답 본문·활동 본문·비밀·프롬프트는 로그·예외 메시지에 넣지 않는다.
- 픽스처 증명: `tests/test_week_loop.py` — 15주 중 14주만 있는 상세를 빈 주 채우기로 오류 0,
  퀴즈 완료 조건 오류를 그 주 교체로 오류 0으로 만든다.

## 4. ID 규칙

| 개념 | 규칙 | 예 |
|---|---|---|
| 입력 CLO/PLO | 대문자 `^CLO[0-9]+$`, `^PLO[0-9]+$` | `CLO1`, `PLO2` |
| CourseSpec id(단원·활동·outcome·category·badge·material) | `^[a-z0-9][a-z0-9-]{0,62}$`(소문자) | `clo1`, `w01`, `team-project` |
| 단원 id | `w01..w16`(주차 번호 2자리) | `w03` |
| 활동 id | `w01-…` 형식. 설계서 전체에서 유일 | `w08-midterm` |
| outcome id(상세) | 입력 CLO id의 소문자 | `CLO1` → `clo1` |
| `outcome_map` 키 | 위 outcome id | `"clo1": ["PLO1"]` |
| `outcome_map` 값 | 입력 PLO id(대문자) | `["PLO2","PLO3"]` |

- 단원·활동·outcome·category·badge·material id는 한 이름공간이다. `w01`, `clo1`, `midterm` 등이
  겹치면 CourseSpec lint E001(중복 id)이 난다.
- 활동 id 길이: `cs:<설계서id>:<활동id>` ≤ 100자(CourseSpec lint E012)를 지킨다.
- `CLO1`(입력·뼈대) → `clo1`(상세) 변환은 사양 §2.2(C) 예시가 `CLO1` 대문자를 쓴 것과 다르다(§6 참고).

## 5. CourseSpec 매핑 (평가 요소 → category/아이템)

| 평가 요소(input) | CourseSpec category | 아이템 | 비고 |
|---|---|---|---|
| attendance | `attendance` | 없음(활동 생성 안 함) | 1주차 점검(0.7.4)에 출석 대응 함수가 없어 category만 둔다. 0.8.1에서 재확인 대상(아래 출석 처리) |
| midterm | `midterm` | `w08-midterm`(quiz) | 중간고사 주차 |
| final | `final` | `w15-final`(quiz) | 기말고사 주차 |
| team_project | `team-project` | 팀 과제(assignment) 여러 개 + peer_review | 팀 제출은 `item.extensions.univ.team_submission: true` |
| assignment | `assignment` | 개인 과제(assignment, 루브릭) | CLO4 |

- 평가 활동의 `grading.category`는 위 category id를 지정한다.
- 팀 프로젝트 마일스톤(assignment) 2개 이상, 동료평가는 `peer_review`(Moodle 워크숍)로 둔다.
- 루브릭: assignment에 `rubric`, 기준마다 레벨 ≥2, 레벨 점수 서로 다름(CourseSpec lint E010).

### 출석 처리

- 출석(10%)은 Moodle 코어에 출석 활동이 없다(사양 §4). 0.7.4 점검 시점에도 대응 함수가 없었고, 0.8.1에서 재확인한다.
- 그래서 출석은 성적 카테고리(`attendance`, weight 10)만 만들고 **활동은 만들지 않는다.**
- 이 근거는 샘플 `detail.coursespec.json`의 `assessment_map.attendance.item_ids: []`와
  `grading.categories`의 `attendance`로 남긴다.

## 6. 사양 §2.2와 달라진 점

1. **상세 outcome id가 소문자다.** 사양 §2.2(C) 예시는 `outcomes: ["CLO1"]`(대문자)와
   `outcome_map: {"CLO1": …}`를 썼지만, CourseSpec id 패턴이 소문자 전용이라
   상세 outcome id는 `clo1`, `outcome_map` 키도 `clo1`로 바꿨다. 값(PLO id)은 `PLO1` 대문자를 유지한다.
2. **`additionalProperties: false` 전면 적용.** 오타를 잡기 위해 모든 객체에 적용.
   `instructor_notes`는 string이라 예외.
3. **`schema_version` 필드 추가.** 선택이며 있으면 const로 고정.
4. **`ncs_units.verified` 기본 false + 경고(D-IN-010).** NCS 코드 환각 방지.
5. **`assessment.sum_must_equal` 제거.** 사양 §2.2(A) JSON에 있던 비중 합계 규칙은
   스키마 필드가 아니라 검사기 교차 규칙 D-IN-001로 옮겼다(JSON 스키마로는 합계를 표현 못 함).
6. **`detail.v1`은 `allOf` + `$ref`** 로 CourseSpec 스키마를 참조한다(코드 복사 없음).
   CourseSpec 최상위가 `additionalProperties:false`라 대학 필드는 `extensions.univ`에만 둔다.
7. **`week_meta`에 `unit_id` 추가.** 사양 §2.2(C)의 `week_meta`는 `week/kind/mode`만 있었는데,
   주차↔단원 대응을 명시하기 위해 `unit_id`를 넣었다.

## 7. 알려진 한계

- 출석은 Moodle 반영 시 활동 없이 성적 카테고리만 생성된다(수동 성적 항목은 P1).
- 상대평가 비율 배분은 Moodle이 계산하지 않는다. `relative_distribution`은 안내용일 뿐이다.
- 팀 제출 표시(`item.extensions.univ.team_submission`)는 검사기 교차 규칙이 아니라 관례다.
- `D-SK-006(sub_questions ≤ 5)`은 스키마 `maxItems:5`와 중복이다(방어용).
- CourseSpec lint 경고(D-DT-901)는 오류로 승격하지 않는다. 목표(오류 0·경고 0) 달성 시에만 0이다.
- `source_input_sha256`은 정규 직렬화(`sort_keys`, `ensure_ascii=False`, 콤팩트) 기준이므로,
  들여쓰기·공백이 달라도 값이 같다.
