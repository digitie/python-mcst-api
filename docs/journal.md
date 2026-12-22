## 2026-12-22 — Python 3.12 통일

- 소유자 결정으로 모든 저장소의 Python 기준을 3.12로 맞췄다. `requires-python`, ruff·mypy 기준, CI를 바꾸고 여러 버전 반복을 없앴다.
- 새 ruff 기준이 요구한 제네릭 표기만 고쳤다. 공개 API와 동작은 그대로다. 다음 단계는 3.14 이전이다.

## 2026-11-04 (T-007 — 공식 골프장 원천 live·제품 최종 리뷰 완료)

제품 159e2a3의 두 독립 전문 적대적 리뷰 모두 P0/P1/P2 없음이다.
동일 HEAD의 Python 3.11/3.12/3.13·lint·타입 CI를 모두 통과했다.
API 키를 제거하고 MCST_RUN_LIVE=1로 공식 공개 원천만 검증해 1개 통과/23개 제외,
SDK read_csv가 골프장 541행·14열을 반환했다. 실제 행 수를 계약으로 고정하지 않는다.
안전한 증거는 docs/reviews/mcst-golf-download-live.json이며 실제 CSV 원문은 커밋하지 않았다.

명시적 인코딩/BOM·추가 열 외에도 따옴표 내부 줄바꿈 보존 대조를 추가한다.
이 후속은 테스트/증거 문서이며 제품 소스를 바꾸지 않는다.
최종 metadata HEAD의 두 확인과 CI 뒤 PR #20을 병합하고 Map의 핀·데이터셋 결과를 연계한다.
운영 접속·배포·검증은 하지 않았다.

## 2026-11-04 (T-007 — 현재 승인 경로와 ZIP CSV 검증 구현)

초안 #20 뒤 실패 우선 회귀에서 15개 실패/정상 대조 1개를 확인했다.
추가 승인 전 리디렉션 3개와 제어 불가 주입 세션 2개의 실패를 재현하고,
기존 GET·승인 후 리디렉션·동일 쿠키/TPS·송신 전 close/cancel 경계를 보존했다.

form POST는 단일 시도이며 승인 전 페이지/POST 리디렉션을 거부한다.
제어할 수 없는 세션은 DataGo 경로의 첫 요청 전에 거부하고 문화 GET 전용 세션은 유지한다.
HTTPX 실제 읽기 전용 응답 속성에 Protocol을 맞춰 타입 검증을 강화했다.
ZIP 최단 깊이의 유일 CSV와 골프장 필수 7열을 검증하며 추가 열·BOM·CSV 내부 줄바꿈은 보존한다.
HTML을 빈 결과 성공으로 처리하지 않는다. 실제 파일명/날짜/행 수는 고정하지 않는다.

오프라인 112개/14 subtest와 compile/Ruff/mypy 17파일을 통과했다.
명시적 live 24개는 일반 실행에서 skip했다. 두 예비 적대적 리뷰의 승인 전 송신 지적을
반영했으며 최종 exact HEAD 리뷰·공식 공개 원천 live·CI를 이어간다. 운영 접근은 없다.

## 2026-11-04 (T-007 — data.go.kr 파일 다운로드·ZIP 본 CSV 복구 착수)

Map #1441의 최신 본문과 Pinvi #643/#1444 연결을 확인했다. 최신 origin/master
0f5a8fe를 별도 WSL 체크아웃으로 가져왔고 기존 Windows 체크아웃의 변경은 보존했다.
기준선은 오프라인 80개·14 subtest 통과/명시적 live guard 24개 skip,
compile/Ruff/mypy 17파일 통과다.

공식 공개 페이지/스크립트 조사에서 metadata POST → 다운로드 한도 확인 → 실제 첨부
다운로드 경로를 확인했다. CAPTCHA가 필요하거나 판정이 불명확하면 중단한다.
현재 ZIP에는 데이터사전 CSV와 본 골프장 CSV가 함께 있어 첫 CSV를 고르면 오적재할 수 있다.
날짜/파일명/실제 행 수를 고정하지 않고 유일한 본 CSV와 필수 열을 검증한다.
이 단계는 조사/기준선이며 수정된 SDK runtime 검증 완료가 아니다.

초안 PR을 먼저 만들고 실패 우선 fixture·네이티브 HTTPX/TPS·기존 GET 호환성을 검증한다.
공식 공개 원천의 명시적 live 검증과 독립 전문 적대적 리뷰 두 명, CI 뒤 병합한다.
Map #1442의 데이터셋별 완료 상태는 소비자 저장소에서 별도 연계한다.
운영 접속·배포·검증은 수행하지 않는다.

# JOURNAL — 작업 일지

새 항목은 항상 파일 맨 위에 추가(역시간순). 기존 항목은 절대 수정하지 않는다 — 잘못된 결정조차 기록으로 남는 것이 가치다.

---

## 2026-09-14 (T-006 검증 — 새 HTTP403으로 머지 보류)

두 독립 리뷰의 모든 지적을 수정하고 승인받았다. 오프라인80+14subtests와
mypy17/ruff/compile을 통과했다. 리뷰 후 첫live11pass11fail2skip에서
ODCloud debug 호출 경로와 XLSX/HWPX 검사 방식을 교정하고 두 리뷰어가 재확인했다.
최종live21pass1fail2skip. KCISA 클래스/액티비티는 HTTP403,
어린이 서점 CSV는 다운로드 링크 없음으로 실패했다. 사용자에게 보고하고 머지보류.
최초 DNS7건은 최종 재실행에서 해소됐다. [검증 기록](verification-async-tps.md) 참조.

## 2026-09-14 (T-006 — 비동기 전용 및 공통 TPS)

origin/master 99bcb26에서 canonical 비동기 클라이언트로 통합했다. GET 재시도와
리디렉션, culture/ODCloud/파일 다운로드/RustFS PUT이 공유 토큰 버킷을 사용한다.
파일 쓰기·CSV 파싱은 취소 시 완료를 기다리는 작업 스레드로 분리하고,
RustFS는 boto3 네트워크 호출 대신 HTTPX SigV4 PUT으로 구현했다.
공개 예외/디버그 인증값 마스킹과 비동기 UI/문서 예제를 함께 정리했다.
카탈로그 항목과 기존 데이터 원천은 변경하지 않았다.
독립 리뷰 2인과 리뷰 이후 live 결과는 후속 검증 항목에 기록한다.

## 2026-06-12 (#9 — 빈 params가 URL query를 박탈: 파일 다운로드 live 전수 실패 수정)

**작업**: #7 머지 직후 live 검증에서 culture.go.kr 상세페이지 13종 전부
`could not find a CSV download link`로 실패. 격리 실험으로
`session.get(url, params={})` — **httpx는 params를 명시하면(빈 dict 포함) URL
자체의 query를 통째로 대체**함을 확인(`request.url`에 query 부재).
`get_response`가 항상 `params=query`를 전달해 `fileDataNo` 등이 박탈된 빈 셸
페이지를 받고 있었다. 기존 fixture 테스트는 fake가 httpx의 이 의미론을 흉내
내지 않아 잡지 못했다.

**구현**: 동기/비동기 `get_response` 모두 query가 비면 params를 전달하지 않음.
httpx 의미론 모사 fake(`HttpxSemanticsFakeSession`) 회귀 테스트 추가. 수정 후
**파일 카탈로그 15종 전수 live 다운로드 성공**(tourism_attractions 64,194행,
media_famous_places 15,034행, pet_friendly 23,929행, public_libraries 1,296행 등).
게이트: pytest 34 passed / ruff / mypy green.


**작업**: KCISA OpenAPI(`api.kcisa.kr`)가 공인 DNS로 해석되지 않고 data.go.kr
발급 키가 아닌 KCISA 전용 키를 요구(#6 — krtour-map T-212e live full reload에서
HTTP 403/401 실측)하여, culture/도서관 데이터셋의 주요 수급 경로를 **서비스키가
필요 없는 CSV 파일 다운로드**로 전환(#7)했다.

**구현 상세**:
- **카탈로그 재편** (`catalog.py`): `CULTURE_FILE_DATASETS` 14종
  (`*_csv` + `golf_courses_status`) + `LIBRARY_FILE_DATASETS`(`public_libraries`)
  신설. `CULTURE_OPEN_APIS`(11종)는 명세 참고용으로 강등. `update_cycle`은
  각 명세서/fileData 페이지 실측값(2026-06-11).
- **다운로드 시점 링크 해석** (`file_data.py`): CSV 파일명에 업로드 일시가
  박혀 있어(`API_CIA_089_20260530182204.csv`) URL 하드코딩 불가 →
  `extract_download_url`이 culture.go.kr `filedatDtl.do`의 `fnFileDwld(...)`
  또는 data.go.kr `fileData.do`의 `fileDownload.do` 링크를 스크레이핑하고
  한글/공백 query를 percent-encoding 정규화. `resolve_file_url`(동기/비동기)이
  FILE_DOWNLOAD 항목을 해석하며, 미발견 시 고정 `file_url` 폴백, 둘 다 없으면
  `McstParseError`. `iter_csv`/`read_csv`는 utf-8-sig/utf-8/cp949/euc-kr
  인코딩 폴백.
- **클라이언트 정리**: `CultureOpenApiClient`에서 파일 전용으로 이동한 3종
  (multilingual_guide/small_theaters/meeting_seminar) 헬퍼 제거.
  `DataGoFileApiClient`는 ODCloud 식별자(`public_data_pk`) 보유 항목 전용
  (`public_libraries`)으로 정리.
- **품질 보증**: 실 다운로드 페이지 HTML fixture 2종(culture/filedatDtl,
  data.go.kr/fileData) 기반 `tests/test_file_download.py` 신설(추출/정규화/
  폴백/에러/카탈로그 노출 7케이스) + 기존 클라이언트 테스트를 2-hop
  (상세페이지→CSV) 라우팅 fake로 재정렬 + cp949 폴백 검증. 게이트:
  pytest 33 passed / ruff / mypy 전부 green.

## 2026-06-07 (T-005 — S3 호환 RustFS 로컬 병행 저장 API 추가 및 동적 임포트 적용)

**작업**: 다운스트림에서 문체부 파일데이터를 다운로드할 때 로컬 파일과 동시에 S3 호환 객체 저장소인 RustFS에 저장할 수 있도록 기능을 고도화하였다.

**구현 상세**:
- **클라이언트 API 확장**:
  - `mcst.file_data.FileDataClient`에 `save_rustfs` 동기 메서드 추가.
  - `mcst.file_data.AsyncFileDataClient`에 `save_rustfs` 비동기 메서드 추가.
  - 기존의 `save`는 그대로 유지하여 완벽한 하위 호환성 확보.
- **의존성 경량성 및 동적 임포트 (Lazy Load)**:
  - `boto3`와 `botocore` 패키지를 필수 의존성에 추가하지 않고, `save_rustfs` 호출 시점에만 `importlib`를 활용하여 동적으로 로딩하도록 처리. 
  - 미설치 환경에서는 오류 안내 메시지와 함께 `ImportError`를 전파하도록 가드 처리.
- **접속 자격증명 상속 체인 구현**:
  - `_resolve_rustfs_credentials` 헬퍼를 추가하여 explicit 매개변수가 없을 시 환경 변수(`MCST_RUSTFS_*`, `RUSTFS_*`, `KRTOUR_MAP_OBJECT_STORE_*`, `AWS_*` 순)에서 자격증명과 엔드포인트를 상속하여 세팅되도록 구현.
  - 비동기 클라이언트 호출 시 `asyncio.to_thread`로 감싸 스레드 풀에서 I/O를 비차단으로 구동.
- **품질 보증**:
  - `tests/test_clients.py`에 `unittest.mock`을 활용한 S3 `put_object` 동작 및 로컬 기록 무결성 검증용 Mock 유닛 테스트 케이스 2종 추가.
  - 4대 품질 게이트(`compileall`, `pytest`, `ruff`, `mypy`) 검증을 완벽 통과.
  - ADR-3 추가 및 `CHANGELOG.md` 갱신.

**다음 작업**: 변경사항 풀 리퀘스트 및 메인 브랜치 반영 준비.

---

## 2026-05-31 (T-003 & T-004 — 신규 API 2종 추가 및 HTTP 엔진 튜닝 완료)

**작업**: 관광/여가 테마 신규 API 2종을 카탈로그에 보완하고(`T-003`), 일시적 서버 혼잡에 유연하게 대처할 수 있도록 HTTP 엔진의 동적 타임아웃과 Full Jitter 백오프 튜닝(`T-004`)을 완수하였다.

**구현 상세**:
- **신규 카탈로그 통합 (`T-003`)**:
  - `leisure_classes` (전국 문화 여가 활동 시설 - 클래스 OpenAPI, ID: 586) 및 `recommended_travel_destinations` (문화체육관광부 추천여행지 OpenAPI, ID: 581)를 `src/mcst/catalog.py` 및 `docs/catalog.md`에 추가.
  - 동기/비동기 `CultureOpenApiClient`에 편리한 단축 헬퍼 메서드 추가 및 Pydantic `CultureRecord` 자동 매핑 적용.
- **HTTP 전송 레이어 고도화 (`T-004`)**:
  - `HttpClient`/`AsyncHttpClient` 및 `KcisaHttp`, `OdcloudHttp` 등의 호출 파이프라인 전반에 동적 `timeout: float | None = None` 파라미터를 추가하여 개별 요청별 타임아웃 튜닝 지원.
  - `_sleep_before_retry` 및 `_async_sleep_before_retry`에 랜덤 지터(Full Jitter, 0~10%)를 적용하여 서버 혼잡 시 폭주 현상(Thundering Herd)을 완벽히 방지함.
- **오프라인 테스트 강화**:
  - `tests/fixtures/culture.leisure_classes/normal.xml_response.json` 및 `tests/fixtures/culture.recommended_travel_destinations/normal.xml_response.json` replay mock fixture 2종 생성.
  - `tests/test_clients.py`에 신규 단축 메서드 동작 및 dynamic timeout 전송 무결성을 검증하는 동기/비동기 유닛 테스트 추가.
  - 4대 로컬 품질 게이트(`compileall`, `pytest`, `ruff`, `mypy`)를 완벽히 통과 완료.

**다음 작업**: 생성된 `feature/T002-T003` 브랜치의 원격 저장소 풀 리퀘스트 및 master 머지 준비.

---

## 2026-05-31 (T-002 — 워크트리 Prefix 변경 및 물리적 에이전트 독립 환경 구축 완료)

**작업**: 각 에이전트의 작업 환경(worktree) prefix 규격을 기존 `mcst-*`에서 `python-mcst-api-*`로 전면 교체 및 고도화하였으며, 실제로 로컬 환경에 3개의 독립 worktree를 생성하고 `@colbymchenry/codegraph` 정적 코드 인덱스 초기화(`init -i`)까지 완벽하게 수행해 냄.

**구현 상세**:
- **설정 파일 경로 전면 치환**: 
  - `antigravity.json`, `claude.json`, `codex.json`, `.gemini/mcp.json`, `.codex/config.toml` 내의 `cwd` 경로를 `"F:\\dev\\python-mcst-api-antigravity"` 등 새로운 prefix 규격으로 100% 교체 완료.
  - `.claude/settings.local.json` 에도 새로운 prefix 경로에서의 PowerShell 명령어 실행에 대한 자동 승인(allow) 권한을 정밀하게 매핑 및 보정함.
- **에이전트 가이드 문서 최신화**:
  - `CLAUDE.md`, `SKILL.md`, `docs/resume.md` 에 기술된 `mcst-*` 고정 worktree 명세를 모두 새로운 `python-mcst-api-*` 형태로 일관성 있게 업데이트하여 문서 정합성을 맞춤.
- **물리적 Git Worktree 생성**:
  - `git worktree add -d F:\dev\python-mcst-api-claude master` 등 3개의 에이전트별 worktree를 detached HEAD 상태로 물리 생성함.
- **각 워크트리별 CodeGraph 인덱싱 수행**:
  - `npx -y @colbymchenry/codegraph init -i` 명령을 각 worktree 디렉토리 하위에서 구동하여 21개 소스 파일에 대한 코어 그래프 노드/엣지 인덱스(`.codegraph/`) 빌드를 완료함 (각각 437개 노드, 416개 엣지 생성 성공).
- **PR 및 머지 완수**:
  - `chore/change-worktree-prefix` 브랜치 상에서 설정 수정을 커밋한 뒤 `master` 브랜치로 fast-forward 병합 및 원격 저장소(`origin/master`) 푸시를 완수함.

**검증**:
- **로컬 4대 게이트 통과**: `pytest`, `ruff check`, `mypy` strict 타입 검사가 모두 Success 상태를 완벽히 통과함을 검증.
- **물리적 워크트리 목록 점검**: `git worktree list`를 가동하여 3개의 worktree 매핑을 정상 수동 검증.

**다음 작업**: 대기 중인 작업 없음. 추가 카탈로그 보완을 기획할 예정.

---

## 2026-05-31 (T-001 — maplibre-vworld-js 고도화된 에이전트 협업 스타일 및 MCP 설정 적용)

**작업**: Claude, GPT, Antigravity 에이전트의 개발 정합성과 세션 연속성 확보를 위해, `maplibre-vworld-js` 프로젝트에서 검증된 고도화된 협업 양식(저널, 테스크, ADR 표준화)과 에이전트별 독립 고정 worktree 환경(MCP 설정)을 이 프로젝트(`python-mcst-api`)에 완벽히 이식하였다.

**구현 상세**:
- **MCP 설정 개편**: 
  - `antigravity.json`, `claude.json`, `codex.json` 각 설정 파일의 `codegraph` MCP `cwd` 경로를 이 프로젝트의 고유 worktree 경로(`F:\dev\mcst-antigravity`, `F:\dev\mcst-claude`, `F:\dev\mcst-codex`)로 갱신하여 인덱스 충돌을 원천 차단함.
  - `.gemini/mcp.json`, `.codex/config.toml` 프로젝트 로컬 설정 파일 역시 같은 worktree 주소로 갱신 적용.
  - `.claude/settings.local.json`에 파이썬 검증 명령들(`python -m pytest`, `python -m ruff`, `python -m mypy` 등)의 로컬 자동 승인 권한을 상세하게 추가.
- **에이전트 가이드 문서 생성**:
  - `CLAUDE.md`: 세션 연속성과 빠른 검증 가이드를 위한 루트 진입점 문서 신설.
  - `SKILL.md`: 이 프로젝트가 다루는 데이터셋의 경계, 엄격한 DO NOT 8개 규칙, 자주 묻는 작업 시작 파일 모음과 도메인 어휘를 규정한 가이드 신설.
- **docs 디렉토리 고도화**:
  - `docs/architecture.md`: 단방향 패키지 종속성, Pydantic v2 스키마 설계 및 Coercion 규칙, HTTP 200 속 에러 핸들링, 비밀값 redaction, 오프라인 Replay 테스트 아키텍처를 상세 정리한 아키텍처 문서 신설.
  - `docs/dev-environment.md`: venv 가상환경 구축, 한글 인코딩 깨짐을 우회하는 PowerShell 환경 변수 셋업 명령, 로컬 4대 게이트 검증법을 기록한 개발자 문서 신설.
  - `docs/resume.md`: 프로젝트 현재 진척도와 알려진 함정(PowerShell UTF-8, API 키 유출, DNS 미해석 등)을 명시한 상태 요약 문서 신설.
- **기존 문서 리팩토링**:
  - `docs/journal.md`: maplibre-vworld-js 프로젝트 표준 역시간순 상세 양식으로 리모델링 완료.
  - `docs/tasks.md`: `T-NNN` 테스크 상태를 정리하고 이번 통합 작업을 Done으로 갱신.
  - `docs/decisions.md`: ADR-1을 컨텍스트, 결정, 근거, 결과+, 결과-, 후속의 표준 의사결정 포맷으로 전면 개편.

**검증**:
- **로컬 품질 게이트 통과**: `compileall`, `pytest`, `ruff`, `mypy` 모두 Success.
- **Git Flow 제어 검증**: 피처 브랜치 커밋 및 master 병합 완료.

**다음 작업**: 해당 변경 내용을 `master` 브랜치에 merge 및 통합 완료.

---

## 2026-05-30 (프로젝트 초기 스타일 및 MCP 통합 정리 - T-001 기안)

**작업**: 에이전트 간 맥락 단절을 줄이기 위해 `maplibre-vworld-js` 프로젝트의 스타일 양식을 프로젝트에 기안 및 신규 도입함.

**구현 상세**:
- `docs/tasks.md`, `docs/journal.md`, `docs/decisions.md`를 신규 도입하고, 의사결정 ADR-1을 등록함.

**다음 작업**: 설정 도입 상세 이식 및 에이전트 가이드 문서 작성.
