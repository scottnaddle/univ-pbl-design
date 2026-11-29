# Week1 — 사양 §5(0.5.0) vs local_ubionai 0.7.4(30f3f89) 차이 점검표

> **과거 점검 기준:** 이 표는 2026-11-29 1주차에 0.7.4(`30f3f89`)로 작성한 것이다. 현재 기준 플러그인은 **0.8.1 (`spike/phase0-oauth` @ `ced2d80`)** 이므로, 함수·권한·언어팩 수치는 0.8.1에서 다시 대조해야 한다. plan-v2 §8 참고.

- 목적: 사양 §4(매핑)·§5.1(이미 가진 것)·§5.2(P-1~P-9) 주장을 0.7.4 코드와 대조.
- 기준: 사양 0.5.0 = 사양 문서 §4·§5. 0.7.4 = moodle-local_ubionai @ 30f3f89.
- 표기: ✅ 재사용 / 🔄 변경 / ⚠️ 부분 / ❌ 없음(신규필요). 추측은 ⚠️로 별도 표기.
- 인용 경로: 플러그인 저장소(moodle-local_ubionai) 기준 상대 경로. 파일·함수/클래스·상수명으로 근거.

---

## 1) 요약

- 재사용(그대로): 13 (사양 §4 매핑 중 코스 생성·섹션·활동·퀴즈·루브릭·성적 카테고리·배지 등) + §5.1 연결/CLI/이벤트/privacy.
- 변경(0.5.0과 달라짐): 6 — 버전·호환, DB 테이블, 함수 수(11→13), capability(1→2), lang/ko(부분), 서비스 구성.
- 없음/신규필요: 10 내외 — designer 페이지·capability·플래그·프록시 함수(P-1~P-4), 그룹·역량·출석·서브섹션(P-6), ko 화면(P-7), Behat(P-9).
- 핵심 결론: 0.7.4는 "활동·섹션·평가를 만드는 쓰기 함수"는 이미 충분히 갖췄다. **교수자용 designer UI·프록시·apply 오케스트레이션과 팀(그룹)·출석·역량 연결은 전부 신규**다.

가장 큰 위험 5개:
1. **DB 테이블이 있다**(`local_ubionai_codes`). 사양 §5.1 "테이블 없음"과 plan-v2 롤백 R3 전제가 틀림 → 롤백·privacy 재점검.
2. **apply는 교수자 토큰(ubionai_user)으론 불가.** 코스 생성·루브릭·성적 카테고리·섹션 가용성·배지가 그 서비스에 없음 → svc_ubionai(사이트 토큰) 경로가 사실상 유일, 권한 확대 주의.
3. **그룹(core_group_*)·역량(core_competency_*)·수동 성적 항목(출석)·서브섹션이 어느 서비스에도 없음** → 팀 프로젝트·출석·PLO 연결은 함수 추가 없이는 불가.
4. **delete_modules/delete_sections는 교수자 서비스엔 있고 svc_ubionai 서비스엔 없음**(비대칭) → 서버측 apply의 삭제 경로가 막힘. 의도 확인 필요.
5. **ko 언어팩 88/194·designer UI 전무·Behat 전무** → 교수자 화면(P-1~P-4, P-7, P-9)은 거의 전부 신규 개발.

---

## 2) 버전·호환

| 항목 | 사양(0.5.0) | 0.7.4 실제 | 판정 |
|---|---|---|---|
| component | local_ubionai | local_ubionai | ✅ |
| version | 2026103105 | 2026110501 | 🔄 |
| requires | 2026100500 (Moodle 5.3 전용) | 2024100700 (Moodle 4.5 LTS) | 🔄 |
| supported | (언급 없음) | [405, 503] | 🔄 |
| release | 0.5.0 | 0.7.4 | 🔄 |
| maturity | (언급 없음) | MATURITY_ALPHA | 🔄 |

근거: version.php. 사양의 "requires Moodle 5.3, 버전 2026103105"는 0.5.0 기준이고, 0.7.4는 4.5 LTS~5.3 호환(계획 plan-v2 §8의 주장과 일치).

---

## 3) 외부 함수 전수표 (0.7.4 = 13개)

0.5.0의 11개 + `delete_modules`·`delete_sections` 2개 = 13개. 모든 함수는 파라미터·context·capability 검증. JSON은 문자열로 받아 내부에서 decode.

| 함수 | class | 파라미터 | 반환 | capability | type | ajax | 0.5.0 대비 |
|---|---|---|---|---|---|---|---|
| create_module | classes/external/create_module.php | courseid, section(번호), modname(12종), name, intro, visible, settings(JSON) | {cmid, instance, modname} | moodle/course:manageactivities + mod/`<x>`:addinstance (+ activityvisibility, visible=0시) | write | - | ✅ 동일 |
| update_module | classes/external/update_module.php | cmid, name, intro, visible(-1=불변), settings | {cmid, updated} | moodle/course:manageactivities | write | - | ✅ 동일 |
| delete_modules | classes/external/delete_modules.php | courseid, cmids[] | {deleted[], failed[]} | moodle/course:manageactivities | write | ajax | 🔄 신규 |
| add_quiz_questions | classes/external/add_quiz_questions.php | quizid(instance id), questions(JSON) | {questionids[], sumgrades} | mod/quiz:manage + moodle/question:add | write | - | ✅ 동일 |
| update_section | classes/external/update_section.php | courseid, section(번호), name(null=불변), summary(null=불변) | {sectionid, updated} | moodle/course:update | write | - | ✅ 동일 |
| add_sections | classes/external/add_sections.php | courseid, names[], summaries[] | {sections[{id, section}]} | moodle/course:update | write | - | ✅ 동일 |
| delete_sections | classes/external/delete_sections.php | courseid, sectionnums[] | {deleted[], failed[]} | moodle/course:update + manageactivities | write | ajax | 🔄 신규 |
| set_section_availability | classes/external/set_section_availability.php | courseid, section(번호), availability(JSON) | {sectionid, availability} | moodle/course:update | write | - | ✅ 동일 |
| set_rubric | classes/external/set_rubric.php | cmid, name, criteria(JSON), description, areaname | {definitionid, method, criteria, maxscore} | moodle/grade:managegradingforms 또는 mod/workshop:editdimensions | write | - | ✅ 동일 |
| set_grade_categories | classes/external/set_grade_categories.php | courseid, categories(JSON), aggregation | {coursecategoryid, aggregation, categories[], uncategorised} | moodle/grade:manage | write | - | ✅ 동일 |
| create_badge | classes/external/create_badge.php | courseid, name, description, criteria(JSON), enable | {badgeid, status, awards, warnings} | moodle/badges:createbadge + configurecriteria | write | - | ✅ 동일 |
| get_course_assignments | classes/external/get_course_assignments.php | courseid | {courses[], warnings} | moodle/course:view + mod/assign:view | read | - | ✅ 동일 |
| list_course_assignments | classes/external/list_course_assignments.php | offset, limit | {courses[], total(null 가능), offset, limit, warnings} | (시스템 context 검증 후) moodle/course:view + mod/assign:view | read | - | ✅ 동일 |

### create_module — settings 키 (idnumber 지원 여부 포함)

- modname 12종: assign, quiz, forum, page, resource, url, workshop, wiki, glossary, feedback, h5pactivity, openmaic (helper::SUPPORTED_MODULES).
- **ID number는 `settings.cmidnumber`로 지원됨.** `cmidnumber`는 PROTECTED_KEYS에 없고, module_defaults가 `'cmidnumber' => ''` 기본값을 둔 뒤 apply_settings가 덮어쓴다(helper.php:108, helper.php:429~440). 즉 `settings: {"cmidnumber": "cs:<id>"}`로 코스 모듈 ID number를 심을 수 있다.
- PROTECTED_KEYS(설정으로 못 바꿈): id, course, module, modulename, coursemodule, instance, section, add, update, introeditor, intro, introformat, name, visible, return, sr, availabilityconditionsjson, completionunlocked, page.
- 공통 키: completion(0/1/2), completion* 룰, availability(JSON 트리).
- 모듈별 필수/주요 키(요약): resource는 `files`(draft item id) 필수, url은 `externalurl` 필수, h5pactivity는 `packagefile`(.h5p) 필수, page는 `content`, quiz는 `timeopen/timeclose/grade/attempts`, assign은 `duedate/grade/teamsubmission`, workshop은 `strategy/grade/gradinggrade`, forum은 `type/scale/grade_forum`. 상세는 helper::module_defaults / README "create_module".

### set_rubric 제약

- 기준 최대 30, 기준당 레벨 2~10, 레벨 점수 서로 달라야 함(parse_criteria).
- assign/forum 등 advanced grading: 채점에 이미 쓰인 루브릭이면 거부("has_active_instances").
- workshop: `strategy`가 `rubric`이어야 하고(아니면 거부), 평가가 이미 매겨졌으면 거부. 점수는 0~100 정수.

### set_grade_categories 파라미터 형식

- categories = `[{"name", "weight", "cmids": [12, {"cmid": 13, "itemnumber": 1}]}]`. cmids는 int(모든 grade item) 또는 {cmid, itemnumber}(workshop: 0=제출, 1=평가).
- aggregation = weighted_mean | natural | mean. weighted_mean에선 weight 필수.

### add_quiz_questions 지원 문항 유형·JSON·반환

- 유형 4종: multichoice, truefalse, shortanswer, essay (QTYPES). Coursespec question 유형과 동일(§8).
- quizid는 **instance id**(cmid 아님). 이미 시도(attempt)가 있으면 거부.
- 반환 {questionids[], sumgrades}. 카테고리 'ubionai' 아래 저장.

---

## 4) 서비스(토큰) 소속 매트릭스

두 서비스는 별개다.
- (a) `ubionai_user` — 교수자 OAuth 개인 토큰용. db/services.php $services(restrictedusers=1, downloadfiles=0, uploadfiles=0).
- (b) `ubionai` (사용자 `svc_ubionai`, 역할 `ubionai_service`) — MCP 서버/사이트 토큰용. classes/local/provisioner.php의 FUNCTIONS 상수로 노출(restrictedusers=1, downloadfiles=1, uploadfiles=1).

| 함수 | (a) ubionai_user | (b) svc_ubionai(FUNCTIONS) |
|---|---|---|
| local create_module | ✅ | ✅ |
| local update_module | ✅ | ✅ |
| local delete_modules | ✅ | ❌ (비대칭) |
| local add_quiz_questions | ✅ | ✅ |
| local update_section | ❌ | ✅ |
| local add_sections | ✅ | ✅ |
| local delete_sections | ✅ | ❌ (비대칭) |
| local set_section_availability | ❌ | ✅ |
| local set_rubric | ❌ | ✅ |
| local set_grade_categories | ❌ | ✅ |
| local create_badge | ❌ | ✅ |
| local get_course_assignments | ✅ | ✅ |
| local list_course_assignments | ✅ | ✅ |
| core_course_create_courses | ❌ (0.6.1-spike4에서 제거, upgrade.php 2026110203) | ✅ |
| core_course_update_courses | ❌ | ✅ |
| core_course_get_courses_by_field | ✅ | ❌ (b는 core_course_get_courses) |
| core_enrol_get_enrolled_users | ✅ | ✅ |
| core_group_create_groups / core_group_add_group_members | ❌ | ❌ |
| core_competency_* (프레임워크/역량/연결) | ❌ | ❌ |
| mod_attendance_* (타사, 선택) | ❌ | ✅ (부재 시 skip) |
| core_files_upload | ❌ | ✅ |
| core_grades_update_grades | ❌ | ✅ |
| enrol_manual_enrol_users | ❌ | ✅ |
| mod_assign_save_grade | ✅ | ✅ |

근거: db/services.php($functions, $services), classes/local/provisioner.php:83~102(FUNCTIONS), db/upgrade.php:113~118.

### apply 토큰 선택에 미치는 영향 (판단 근거만)

- P-4/P-5는 "Moodle 서버가 허브를 프록시"하고 apply는 기존 함수 순서대로 실행한다. **apply에 필요한 함수(코스 생성·update_section·set_section_availability·set_rubric·set_grade_categories·create_badge)는 모두 (b) svc_ubionai에만 있고 (a) 교수자 토큰엔 없다.**
- 따라서 apply는 **svc_ubionai(site token)로 서버측에서 실행**해야 완성된다. 교수자 ubionai_user 토큰으로는 코스 생성·루브릭·성적 카테고리·섹션 가용성·배지를 만들 수 없다.
- 반대로 delete_modules/delete_sections는 (b)에 없으므로, 서버측 apply가 "삭제"를 쓰려면 (b) 서비스에 이 둘을 추가해야 한다(CourseSpec 규칙은 삭제 대신 숨김이므로 P0에선 미사용 가능).
- svc_ubionai는 manager 아키타입 기반 역할 + 시스템 context(provisioner::ensure_role)이므로 apply가 사이트 레벨 권한으로 돈다 → 권한 경계·감사가 필요(결정은 PM).

---

## 5) 사양 §4 매핑 표 행별 판정

| 설계 개념 | 사양 주장(0.5.0) | 0.7.4 실제 | 판정 | 근거·비고 |
|---|---|---|---|---|
| 코스 생성 | core_course_create_courses 확인 필요 ⚠️ | svc_ubionai(FUNCTIONS)에 있음. ubionai_user엔 없음 | ✅ (svc 토큰) | provisioner.php:85 |
| 강의개요 섹션0 | update_section + create_module(page) | 있음 | ✅ | update_section.php, create_module.php |
| 주차=섹션 | add_sections/update_section/set_section_availability | 있음. add_sections는 최대 50개/회 | ✅ | add_sections.php:36 |
| 비대면/블렌디드/플립드 | create_module(url/h5p/forum/page/quiz) | 있음 | ✅ | create_module.php |
| 중간·기말 Quiz | create_module(quiz)+add_quiz_questions | 있음 | ✅ | 〃 + add_quiz_questions.php |
| 퀴즈 문항 | add_quiz_questions | 있음(4유형) | ✅ | add_quiz_questions.php:37 |
| 개인 과제 | create_module(assign) | 있음 | ✅ | create_module.php |
| 팀 프로젝트 | assign teamsubmission + 그룹 | assign teamsubmission 지원. **그룹 생성·배정 함수 없음** | ⚠️ 부분 | helper.php:136(teamsubmission), core_group_* 부재 |
| 팀 마일스톤 | create_module(assign/forum) | 있음 | ✅ | create_module.php |
| 동료평가 | create_module(workshop)+set_rubric | 있음(strategy=rubric 설정 가능) | ✅ | create_module.php, set_rubric.php |
| 루브릭 | set_rubric | 있음(제약 §3) | ✅ | set_rubric.php |
| 성적 카테고리 가중치 | set_grade_categories(weighted_mean) | 있음 | ✅ | set_grade_categories.php |
| 출석(10~15%) | 수동 성적 항목(현재 함수 없음) | 수동 성적 항목 생성 함수 없음. mod_attendance_*(타사, svc)만 | ❌ 신규 | provisioner.php:95 |
| 상대/절대평가 | Moodle 미지원 → 안내만 | 그대로 미지원 | ❌ 한계 | (코드 없음) |
| CLO 표시 | 루브릭 설명·활동 설명에 태그 | set_rubric description/intro로 가능 | ✅ | set_rubric.php, create_module.php(intro) |
| 역량 연결 | core_competency_* (P1) | 어느 서비스에도 없음 | ❌ 신규 | (FUNCTIONS/services 부재) |
| 배지 | create_badge | 있음 | ✅ | create_badge.php |
| 설계 버전·되돌리기 | 허브 DB(신규) | 플러그인에 없음 → 허브 몫 | ❌ 신규(허브) | (플러그인 무관) |
| 재배포·ID number(cs:…) | ID number 매칭 | create_module `settings.cmidnumber`로 모듈 ID 지원. 코스는 core_course_create_courses(idnumber). **섹션은 Moodle에 idnumber 없음** | ⚠️ 부분 | helper.php:108, helper.php:429 |

---

## 6) 사양 §5.1 "0.5.0이 이미 가진 것" 항목별

| 항목 | 사양(0.5.0) | 0.7.4 실제 | 판정 |
|---|---|---|---|
| DB 테이블 없음 | 없음 | **local_ubionai_codes 테이블 존재**(일회용 코드) | 🔄 |
| 함수 11개 | 11 | 13 (+delete_modules, +delete_sections) | 🔄 |
| connect.php | 있음 | 있음(상태·Connect/Disconnect·허브 등록 상태) | ✅ |
| 허브 URL https만 | 있음 | 있음(hub_client::endpoint가 https 강제) | ✅ |
| 일회용 등록 코드 POST /register | 있음 | 있음(hub_client::register, 코드는 저장·로그 안 함) | ✅ |
| svc_ubionai + ubionai_service 역할 + 토큰 | 있음 | 있음(provisioner) + **ubionai_wsuser 최소 역할 신설**(setup::ROLE_SHORTNAME) | 🔄 |
| CLI | cli/connection.php | 있음 + cli/register.php(self-registration) 추가 | 🔄 |
| 이벤트 site_connected/disconnected | 있음 | 있음 | ✅ |
| privacy provider | 있음 | 있음(외부 위치 ubionai_hub 선언) | ✅ |
| 교수자용 UI 페이지 없음 | 없음 | 여전히 없음. 교수자 프로필 connections.php는 신설 | ✅ |
| capability manageconnection만 | 1개 | 2개: manageconnection(system, archetypes 없음) + connect(course, editingteacher/teacher 허용) | 🔄 |
| 언어 파일 lang/en만 | en만 | **lang/ko 존재하나 부분**(ko 88키 / en 194키) | 🔄 |

근거: db/install.xml, db/access.php, settings.php, classes/local/setup.php, lang/en·ko.

### 사양에 없는 새 사실 (0.5.0 이후 추가)

- OAuth 교수자 연결: oauth/authorize.php, oauth/exchange.php, oauth/revoke.php, classes/local/oauth.php (토큰은 ubionai_user 전용, 30일, 사이트 관리자 거부).
- 허브 자기등록: classes/registration/*(state, secrets, registrar 등), register_callback.php, retry_registration adhoc task.
- 교수자 프로필 "Claude connections"(connections.php + lib.php의 myprofile 노드).
- hub_client.php(등록 클라이언트, `hub_mcp_bearer` 암호화 저장).
- 호환 4.5~5.3(supported), consent·self_registration 설정(setup::ensure_defaults).

---

## 7) 사양 §5.2 P-1~P-9 항목별

| # | 항목 | 0.7.4 실제 | 판정 |
|---|---|---|---|
| P-1 | /local/ubionai/designer/ 페이지 + extend_navigation_course | 없음(designer 관련 grep 0건, lib.php에 navigation hook 없음) | ❌ 신규 |
| P-2 | local/ubionai:designcourse capability | 없음(access.php는 manageconnection+connect만) | ❌ 신규 |
| P-3 | designer_enabled 설정 | 없음(settings.php는 consent/hub_url/self_registration/hub_site_id/oauth_secret만) | ❌ 신규 |
| P-4 | local_ubionai_designer_* 외부 함수(허브 프록시) | 없음. hub_client는 register() 전용이라 설계용 호출 불가 | ❌ 신규 |
| P-5 | apply 서비스(기존 함수 순서) | 함수는 갖췄으나 순서·ID number·재적용·dry-run 오케스트레이션은 없음. delete는 svc에 없음(§4) | ⚠️ 부분 |
| P-6 | 부족한 함수(그룹/수동 성적/서브섹션/역량) | 전부 없음(core_group_*, core_competency_*, 수동 성적 항목·서브섹션 생성 함수 부재) | ❌ 신규 |
| P-7 | lang/en + lang/ko | en 완비, **ko는 88/194 부분**(self-registration·hub URL 위주) | ⚠️ 부분 |
| P-8 | privacy 갱신(강의계획서 항목) | provider 있으나 강의계획서 전송 항목 없음 | ⚠️ 부분 |
| P-9 | PHPUnit + Behat | PHPUnit 13개 파일(tests/external·local·registration) 존재, **Behat 없음** | ⚠️ 부분 |

근거: settings.php, db/access.php, classes/local/hub_client.php, lang/ko/local_ubionai.php, tests/ 디렉터리.

---

## 8) 재사용 후보 함수 목록 (1주차 Moodle 반영 계획용)

### apply 단계 → 함수 → 입력 ← CourseSpec 필드 (초안)

| apply 단계 | 사용 함수(0.7.4) | 입력 필드 | ← CourseSpec 필드 | 비고 |
|---|---|---|---|---|
| 코스 생성 | core_course_create_courses (svc_ubionai) | fullname, shortname, categoryid, **idnumber** | title, shortname, id | idnumber로 재매칭 |
| 섹션(주차) 추가 | add_sections | names, summaries | unit.title, unit.summary | 반환 section 번호로 활동 배치 |
| 섹션명·요약 | update_section | section(번호), name, summary | unit.title, unit.summary | 섹션 번호(not id) |
| 섹션 공개일 | set_section_availability | availability(JSON) | unit.opens_day → 날짜 변환 | day=상대 일수 → 절대일 변환 필요 |
| 활동 생성 | create_module | modname, name, intro, settings(**cmidnumber**) | item.type→modname, title, intro | cmidnumber=cs:<item.id> |
| 퀴즈 문항 | add_quiz_questions | quizid(instance), questions | item.questions | 4유형 일치 |
| 루브릭 | set_rubric | cmid, name, criteria | item.rubric | 제약 §3 |
| 성적 카테고리 | set_grade_categories | categories, aggregation | grading.aggregation, grading.categories | weight·cmids 매핑 |
| 배지 | create_badge | courseid, name, criteria | badges[].name, criteria(items→activities) | 활동=완료 추적 필요 |

### CourseSpec item 유형 → create_module modname 매핑 (변환 가능성)

| CourseSpec item.type | 0.7.4 modname | 판정 | 비고(손실/주의) |
|---|---|---|---|
| page | page | ✅ | content·display |
| file | resource | ⚠️ 부분 | `files`=draft item id → core_files_upload 선행(2단계). material 참조도 가능 |
| assignment | assign | ✅ | duedate, grade, submission types |
| quiz | quiz (+ add_quiz_questions) | ✅ | questions 4유형 일치 |
| discussion | forum | ✅ | discussion.style→forum type(general/qanda) |
| peer_review | workshop (+ set_rubric) | ✅ | strategy=rubric, assessment_max→gradinggrade |
| wiki | wiki | ✅ | wikimode |
| glossary | glossary | ✅ | displayformat |
| survey | feedback | ⚠️ 부분 | feedback 문항은 자동 추가 함수 없음(Moodle에서 수동) → 손실 |
| h5p | h5pactivity | ⚠️ 부분 | packagefile(.h5p) 선업로드 필요 |
| interactive_lecture | openmaic | ⚠️ 부분 | 생성(LLM) 필요. exports(html/video/pptx)→page/url/resource 대체 가능 |

추가: item.video_url → create_module url(externalurl). §3 참고.

---

## 9) 없거나 바뀐 것 → 필요한 신규 작업 (우선순위)

P0
- designer 페이지(P-1), `local/ubionai:designcourse`(P-2), `designer_enabled` 플래그(P-3).
- `local_ubionai_designer_*` 프록시 외부 함수 + 허브 호출 HTTP 클라이언트(P-4, hub_client 확장 또는 신설).
- apply 오케스트레이션(P-5): svc_ubionai 토큰으로 §8 순서 실행, cmidnumber로 ID number, 재적용 안전(숨김/매칭).
- ko 언어팩 확충(P-7), privacy에 강의계획서 전송 항목 추가(P-8), PHPUnit 확장(P-9).

P1
- 팀 그룹: core_group_create_groups / core_group_add_group_members 를 svc_ubionai 서비스에 추가(또는 플러그인 함수).
- 출석: 수동 성적 항목 생성(함수 신설 또는 core_grades 경로), 서브섹션.
- PLO→역량: core_competency_* 를 서비스에 추가(권한 확대 검토 후).

참고: delete_modules/delete_sections 를 svc_ubionai 서비스에 추가할지는 apply가 "삭제"를 쓸 때만(§4, CourseSpec은 숨김 우선).

---

## 10) 열린 질문 (코드로 확인 불가, ⚠️)

- delete_modules/delete_sections가 svc_ubionai(FUNCTIONS)에 빠진 것은 의도인가(교수자 전용 삭제 제한)? ⚠️
- apply를 svc_ubionai(site manager 역할)로 돌릴 때 권한 경계·감사는 어떻게 둘지(PM 결정) ⚠️.
- hub_client를 설계용 프록시로 재사용할지, 별도 클라이언트를 둘지(P-4) ⚠️.
- `settings.cmidnumber`를 실제 modlib create_module이 관철하는지는 코드 경로상 확인되나 런타임 미검증(php 미실행) ⚠️.
- 서브섹션·수동 성적 항목을 만드는 코어 WS 존재 여부(0.7.4가 호출하지 않음, Moodle 코어 확인 필요) ⚠️.

---

## 검증 방법

- `grep -rn "designer\|designcourse\|designer_enabled\|extend_navigation_course"` → 0건(P-1~P-3 없음 확인).
- `grep -n "core_course_create_courses\|core_group_\|core_competency_\|mod_attendance" classes/local/provisioner.php db/services.php` → 서비스별 소속 확인.
- `find tests` → external/local/registration PHPUnit 확인, behat 없음.
- lang/ko·en의 `$string[` 키 수를 세어 ko 부분 확인(88/194).
- db/services.php·install.xml·version.php·upgrade.php를 직접 읽어 함수 13개·테이블·버전·제거 이력 확인.

---

## 출처

- 근거 코드: moodle-local_ubionai 커밋 30f3f89dabcb9751b1af01f06bf4c140f1d2372f (release 0.7.4).
- CourseSpec 스키마 참조: coursespec (MIT, Copyright (c) 2026 Scott Yoo, 커밋 54e57c08b5ad4900c4911871df6ec31e34b41b44).
