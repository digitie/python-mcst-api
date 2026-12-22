# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

- Python 기준을 3.12로 올렸다(`requires-python >=3.12`). 쓰는 앱이 모두 3.12다. CI도 3.12 하나로 돌린다. 공개 API와 해석 결과는 그대로다.

### httpx transport 주입 (2026-12-12)

- `FileDataClient`·`CultureOpenApiClient`·`DataGoFileApiClient`·`McstClient`(와 내부 `HttpClient`)에
  keyword-only `http_transport: httpx.AsyncBaseTransport | None = None`을 추가했다. 라이브러리가 만드는
  httpx client가 그 transport를 거친다(예: 운영 콘솔 호출 로그 transport 래퍼) — 상세 페이지 스크레이핑·
  파일 승인 POST·CSV 다운로드와 redirect 후속 요청 모두. timeout·redirect·User-Agent는 그대로이고 연결
  한도·TLS 같은 transport 수준 설정은 호출자 몫이다. **빌려 쓴다** — `aclose()`가 닫지 않는다.
  `session`과 함께 주면 `ValueError`. 생략하면 종전과 같다.

### 원천 형식 변경 감지 (2026-12-02)

- 데이터셋별 "필드 → 원천 열 이름 alias" 표(`SOURCE_FIELDS`, 실측 헤더 기준)를 두고
  CSV 헤더와 ODCloud 페이지 키에서 필드가 통째로 사라지면 `McstSchemaDriftError`
  (`McstParseError` 하위)로 실패한다. 값이 빈 것·일부 행만 빠진 것·새 열 추가는 실패가 아니다.
- 골프장 7열 검증을 이 표로 옮겼다(`result_code="CSV_SCHEMA_MISMATCH"` 유지).
- `FileDataClient`/`DataGoFileApiClient`/`McstClient`에 `schema_drift="raise"|"warn"` 인자를
  추가했다. 기본은 `"raise"`.
- 검증/미검증 구분: 라이브로 받지 못한 경로(ODCloud 골프장·공공체육시설·등록체육시설업, KCISA OpenAPI)는
  미검증이라 필드가 사라져도 `McstSchemaDriftWarning` 경고만 낸다(메시지 `[미검증]`,
  `unverified_fields`, `retryable=False`). 승격 절차는 `src/mcst/_schema.py` 머리말.
- 모든 형식 변경을 logger `mcst`에 매번 WARNING으로 남긴다(열 이름만).
- 표가 있는 데이터셋의 빈 본문·공백뿐인 본문을 빈 성공으로 넘기지 않고 `CSV_SCHEMA_MISMATCH`로 실패한다
  (골프장의 예전 동작을 모든 표 데이터셋으로).
- 선언한 필드가 하나도 없으면(헤더 없는 파일일 수 있음) 처음 보는 열의 이름 대신 개수만 싣는다
  (`unknown_key_count`) — 첫 행 값이 오류·로그로 새지 않게 한다.
- KCISA OpenAPI 미검증 경고는 클라이언트 하나당 (데이터셋, 사라진 필드)마다 한 번만 남긴다.
- `parse_coordinates`가 전각 콜론·`+` 부호·한쪽만 축 표시·뒤바뀐 축 표시를 Map과 같게 받는다.
- `CultureRecord`가 KCISA `COORDINATES` 열(실측 4형식)을 경도·위도로 읽는다. 지금까지는 좌표 alias에
  `COORDINATES`가 없어 늘 `None`이었다. 이름·주소·분류 alias에 `PLACENAME`·`FCLTY_*`·`CATEGORY1` 등 실측 열을 더했다.

### 파일 승인·ZIP 골프장 자료 복구 (2026-11-04)

- 현재 data.go.kr 파일 버튼의 metadata POST와 다운로드 직전 승인 확인을 지원한다.
- 승인 전 리디렉션·불명확한 CAPTCHA 판정·제어 불가 주입 세션을 송신 전에 거부한다.
  승인 경로는 HTTPX 세션을 사용하며 일반 문화 CSV의 GET 전용 주입은 유지한다.
- ZIP의 최단 깊이 유일 후보를 선택하고 골프장 7열을 검증해 데이터사전 오적재를 막는다.
  모호한 ZIP·HTML 응답은 오류로 표시하며 추가 열·BOM·CSV 내부 줄바꿈은 보존한다.


### 변경 (2026-09-14)

- 모든 공개 클라이언트를 canonical 이름의 비동기 전용 API로 통합했다.
  `Async*`, `.aio()`, `adebug_fetch()`, 동기 close/컨텍스트는 제거했다.
- 동일 `AsyncTokenBucket`을 기본 5 TPS로 적용하고 하위 클라이언트와
  재시도·리디렉션·파일 상세/다운로드 GET·RustFS PUT이 예산을 공유한다.
- RustFS를 네이티브 HTTPX SigV4 PUT으로 전환했다. boto3와 암묵적
  AWS profile/IMDS 탐색을 제거하고 명시적/환경 변수 자격증명을 사용한다.
- 파일 쓰기·CSV 파싱을 이벤트 루프 밖에서 실행하고 반복 취소 시 작업 완료를
  기다린다. overwrite=False는 파일 생성 경쟁에서도 덮어쓰지 않는다.
- 실제 요청 키를 공개 오류·DebugRun의 모든 필드에서 마스킹한다.
- UI 및 문서 예제를 await/async with/async for로 변경하고 live 실행을
  `MCST_RUN_LIVE=1`로 명시적으로 제한했다.

아래 항목은 이 통합 이전 변경 이력이며 현재 사용법은 README와 ADR-5를 따른다.
### Fixed
- asyncio 전환 재검증을 위한 2인 적대적 리뷰어 서브에이전트(동시성/자원관리 관점, 보안/데이터
  무결성 관점) 감사에서 발견·검증된 버그 2건 수정:
  - `AsyncFileDataClient.save()`/`save_rustfs()`가 다운로드 후 로컬 파일 저장(`Path.mkdir()`/
    `Path.write_bytes()`)과 `save_rustfs()`의 `boto3.client()` 생성을 `asyncio.to_thread`로
    감싸지 않고 코루틴 안에서 직접 호출해 이벤트 루프를 블로킹하던 문제. `save_rustfs()`의
    S3 업로드(`s3_client.put_object`)는 이미 `asyncio.to_thread`로 감싸져 있었는데 바로 위
    로컬 저장 호출만 누락되어 있었다. 공용 `_write_file()` 헬퍼로 추출하고 모든 블로킹 호출을
    `asyncio.to_thread`로 감쌌다(동기 `FileDataClient`도 동일 헬퍼 사용으로 통일).
  - `DataGoFileApiClient`(동기)가 생성자에서 `max_rps`를 받아 저장만 하고 실제로는 어디서도
    쓰지 않아 요청 속도를 전혀 제한하지 않던 문제 — 비동기 `AsyncDataGoFileApiClient`는
    `TokenBucket`으로 제한되는데 동기 쪽만 완전히 무방비였다(`CultureOpenApiClient`가 이미
    쓰는 수동 `_throttle()` 패턴이 `data_go.py`에는 빠져 있었음). 같은 패턴으로
    `_throttle()`을 추가해 `request()` 호출 전에 적용.
  - 두 리뷰어 모두 다른 관점(자격증명 마스킹, result-code 처리, pagination 대칭성, 레이트리미터
    lock 안전성)에서는 실제 버그를 찾지 못함(credential-fallback chain은 파일별 단일 모듈 상수를
    공유해 sync/async 클래스 간 복붙 오류가 날 구조 자체가 아님을 확인; `TokenBucket`은
    `asyncio.Lock`으로 read-modify-write가 원자적임을 확인; 이 저장소에는 공용 pagination
    헬퍼도 `PaginationLimitWarning` 개념도 없어 sibling 저장소(kma)의 절단-경고 누락 버그
    유형이 애초에 적용되지 않음을 확인).
- 4인 전문 리뷰어 서브에이전트의 적대적 코드 리뷰로 발견·검증된 버그 수정: `resolve_file_url()`/
  `download()`/`save()`가 `DatasetKind.LINK` 카탈로그 항목(관광단지·관광특구·추천여행지·전통사찰·
  문화기반시설·등록공연장 등 6종)을 가드하지 않아 실제 CSV 대신 HTML 안내 페이지를 그대로 저장하던
  문제(`iter_csv()`/`read_csv()`는 이미 가드하고 있어 불일치였음), 다운로드된 바이트가 zip 컨테이너인
  경우를 전혀 감지하지 않아 `UnicodeDecodeError`로 크래시하거나 더 나쁘게는 손상된 CSV를 조용히
  파싱하던 문제(zip 매직바이트 감지 후 CSV 멤버 추출 추가) 등. GitHub Actions CI(`lint`/`typecheck`/
  `test`) 추가.
- `HttpClient`/`AsyncHttpClient.get_response`가 빈 `params`(빈 dict)도 httpx에 명시 전달해 **URL 자체의 query string이 통째로 대체(박탈)**되던 결함 수정 (#9). 파일 다운로드 상세페이지처럼 query가 URL에 박힌 호출이 빈 셸 페이지를 받아 `extract_download_url`이 전부 실패했다 — 빈 params는 전달하지 않는다. httpx 의미론 모사 fake 회귀 테스트 추가. 수정 후 파일 카탈로그 15종 전수 live 다운로드 검증(2026-06-12).

### Added
- CSV 파일 다운로드 카탈로그 신설 (#6, #7): `CULTURE_FILE_DATASETS` 14종 + `LIBRARY_FILE_DATASETS`. 파일명에 업로드 일시가 박힌 최신 CSV 링크를 다운로드 시점에 해석하는 `extract_download_url`/`resolve_file_url`(동기/비동기) 추가 — culture.go.kr `filedatDtl.do`(`fnFileDwld`)와 data.go.kr `fileData.do`(`fileDownload.do`) 스크레이핑, 한글/공백 query percent-encoding 정규화, 고정 `file_url` 폴백, 미해석 시 `McstParseError`. 실 다운로드 페이지 HTML fixture 기반 `tests/test_file_download.py` 신설.
- S3 호환 객체 저장소인 RustFS에 로컬 저장과 함께 데이터를 적재하는 `save_rustfs` API를 `FileDataClient` 및 `AsyncFileDataClient`에 추가.
- `boto3` 라이브러리의 런타임 동적 임포트(Dynamic Import)를 지원하여 패키지 경량성 및 하위 호환성 유지.
- `maplibre-vworld-js` 프로젝트의 MCP 에이전트 설정 파일(`antigravity.json`, `claude.json`, `codex.json`, `.gemini/`, `.claude/`, `.codex/`) 도입.
- 작업 연속성 보장을 위한 `journal.md`, `tasks.md`, `decisions.md` 도입 및 `AGENTS.md` 갱신.
- `leisure_classes` (전국 문화 여가 활동 시설(클래스)) OpenAPI 및 `recommended_travel_destinations` (추천여행지) OpenAPI 추가 (T-002).
- 동기/비동기 `CultureOpenApiClient`에 위의 신규 API 단축 헬퍼 메서드 추가.

### Changed
- KCISA OpenAPI(`api.kcisa.kr`)는 공인 DNS 미해석 + KCISA 전용 발급 키 요구(#6)로 culture/도서관 데이터의 주요 수급 경로를 서비스키가 필요 없는 CSV 파일 다운로드로 전환 (#7). `CULTURE_OPEN_APIS`는 명세 참고용으로 강등, `CultureOpenApiClient`에서 파일 전용 이동 3종(multilingual_guide/small_theaters/meeting_seminar) 헬퍼 제거, `DataGoFileApiClient`는 ODCloud 식별자 보유 항목(`public_libraries`) 전용으로 정리.
- HTTP 전송 레이어 및 공개 클라이언트에 개별 요청별 동적 `timeout` 파라미터 전달 체인 구축 (T-003).
- 일시적 공공 서버 과부하 상황에 대비해 `_sleep_before_retry`에 Full Jitter(0%~10%) 백오프 적용 (T-003).
