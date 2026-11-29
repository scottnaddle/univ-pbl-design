# Third-Party Notices

이 저장소는 아래 타사 소프트웨어를 사용합니다.

## CourseSpec

- 이름: CourseSpec
- 버전/기준: 스펙 0.2 @ 커밋 `54e57c08b5ad4900c4911871df6ec31e34b41b44` (패키지 0.3.0)
- 라이선스: MIT
- 저작권: Copyright (c) 2026 Scott Yoo
- 출처: https://github.com/scottnaddle/coursespec
- 사용 방식: 이 저장소는 CourseSpec 코드를 복사하지 않고, `pip`로 설치한 패키지를 `import`해서
  스키마(`coursespec.spec.schema()`)와 린트(`coursespec.lint.lint`)를 사용한다.
  `schemas/designer.detail.v1.schema.json`은 CourseSpec 스키마를 `$ref`로 참조하며,
  검사기(`tools/validate_designer.py`)가 `referencing.Registry`에 CourseSpec 스키마를 등록해 해석한다.

### MIT License

MIT License

Copyright (c) 2026 Scott Yoo

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
