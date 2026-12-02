"""원천 파일·응답 형식 변경(schema drift) 감지입니다.

문체부 파일데이터는 재등록·개편 때 열 이름이 통째로 바뀌곤 합니다(예: 아동서점
2026-08-15 재등록에서 ``FCLTY_*`` 열이 ``TITLE``/``ADDRESS``/``COORDINATES``로 교체).
행을 ``dict``로만 돌려주면 소비자의 ``row.get("옛이름")``이 오류 없이 ``None``이 되어
모든 행이 조용히 버려집니다. 이 모듈은 데이터셋별로 "원천이 보내는 필드 → 열 이름
alias" 표를 두고, 응답(CSV 헤더 또는 한 페이지의 모든 행)에서 어떤 필드의 alias가
**하나도 없으면** 형식 변경으로 봅니다. 값이 빈 것은 정상이고, 일부 행에만 키가 없는
것도 정상(희소 필드)입니다. 새 열은 실패 사유가 아니고 메시지에만 싣습니다.

## 검증된 필드와 미검증 필드

- 검증: 실응답으로 열이 온다는 것을 확인한 필드. ``SOURCE_FIELDS``의 파일 다운로드 표는
  2026-12-02 실측 헤더(파일 19종)로 만들었고, ODCloud는 그날 실제로 받은 4종
  (``ODCLOUD_VERIFIED``)만 검증입니다. 사라지면 ``schema_drift`` 모드(기본 ``"raise"``)를 따릅니다.
- 미검증: 라이브로 받지 못한 경로. ODCloud에서 ``ODCLOUD_VERIFIED`` 밖의 데이터셋(골프장 401,
  공공체육시설·등록체육시설업 404)과 KCISA OpenAPI(DNS·전용 키 문제로 미접속, 표는
  ``CultureRecord`` alias 기준)입니다. 표가 틀렸을 수 있으므로 사라져도 모드와 무관하게
  :class:`McstSchemaDriftWarning` 경고만 냅니다. 검증 필드와 함께 사라지면 예외 메시지에
  ``[미검증]``으로 실리고 ``unverified_fields``에 듭니다.

미검증을 검증으로 올리는 법:

1. 그 경로에 읽기 전용 호출을 한두 번 해 실제 응답을 뜹니다(키는 출력하지 않습니다).
2. 열 이름(값 없이)을 ``tests/fixtures/source_columns_<날짜>.json``의 해당 표면(``file_download``/
   ``odcloud``/``kcisa``)에 남깁니다.
3. ODCloud면 ``ODCLOUD_VERIFIED``에 slug를 넣고, 표가 없으면 ``SOURCE_FIELDS``에 실측 열로 표를
   만듭니다. KCISA면 ``KCISA_VERIFIED``에 slug를 넣고 필요하면 alias를 실측에 맞춥니다.
4. ``tests/test_schema_drift.py``의 실측 대조 시험이 새 표본을 읽는지 확인합니다.

모든 형식 변경은 ``warnings``(기본 필터는 같은 위치의 반복 경고를 한 번만 보입니다)와 별도로
logger ``mcst``에 매번 WARNING으로 남깁니다(열 이름만, 값 없음). 장기 수집기는 이 logger를 봅니다.
"""

from __future__ import annotations

import logging
import warnings
from collections.abc import Iterable, Mapping
from typing import Any, Literal

from .exceptions import McstSchemaDriftError, McstSchemaDriftWarning
from .models import ADDRESS_ALIASES, NAME_ALIASES

SchemaDriftMode = Literal["raise", "warn"]
"""형식 변경을 감지했을 때의 동작입니다. 기본은 ``"raise"``입니다."""

_MAX_UNKNOWN_KEYS = 10
_MAX_KEY_LENGTH = 64

logger = logging.getLogger("mcst")

_KCISA_COMMON: dict[str, tuple[str, ...]] = {
    "name": ("TITLE",),
    "address": ("ADDRESS",),
    "coordinates": ("COORDINATES",),
    "category": ("CATEGORY1",),
}
_CNTC_RESRCE: dict[str, tuple[str, ...]] = {
    "name": ("TITLE",),
    "address": ("ADDRESS",),
    "coordinates": ("COORDINATES",),
    "contact": ("CONTACT_POINT",),
    # 아동서점 재등록본(484)은 CNTC_RESRCE_ID 대신 LOCAL_ID를 쓴다.
    "resource_id": ("CNTC_RESRCE_ID", "LOCAL_ID"),
}

SOURCE_FIELDS: dict[str, dict[str, tuple[str, ...]]] = {
    "world_restaurants_csv": _KCISA_COMMON,
    "pet_friendly_culture_facilities_csv": _KCISA_COMMON,
    "barrier_free_places_csv": _KCISA_COMMON,
    "leisure_activity_facilities_csv": _KCISA_COMMON,
    "family_infant_culture_facilities_csv": _KCISA_COMMON,
    "leisure_camping_facilities_csv": _KCISA_COMMON,
    # 레저 클래스 파일에는 좌표 열이 원래 없다(실측 5,075행).
    "leisure_classes_csv": {
        key: value for key, value in _KCISA_COMMON.items() if key != "coordinates"
    },
    "media_famous_places_csv": {
        "name": ("PLACENAME", "TITLE"),
        "media_title": ("MEDIATITLE",),
        "address": ("ADDRESS",),
        "coordinates": ("COORDINATES",),
    },
    "recommended_travel_destinations_csv": {"name": ("TITLE",)},
    "tourism_attractions_csv": {"name": ("TITLE",)},
    "independent_bookstores_csv": _CNTC_RESRCE,
    "cafe_bookstores_csv": _CNTC_RESRCE,
    "children_bookstores_csv": _CNTC_RESRCE,
    "used_bookstores_csv": {
        "name": ("FCLTY_NM",),
        "address": ("FCLTY_ROAD_NM_ADDR",),
        "latitude": ("FCLTY_LA",),
        "longitude": ("FCLTY_LO",),
    },
    "golf_courses_status": {
        "region": ("지역",),
        "name": ("이름",),
        "operator": ("사업자",),
        "location": ("소재지",),
        "area": ("면적(제곱미터)",),
        "holes": ("홀",),
        "category": ("구분",),
    },
    "public_libraries": {
        "name": ("도서관명",),
        "library_code": ("도서관코드",),
        "region": ("행정구역",),
        "district": ("시군구",),
    },
    "tourism_lodging_status": {
        "category": ("구분",),
        "grade": ("등급",),
        "classification": ("분류",),
    },
    "hotels_status": {
        "name": ("호텔명",),
        "address": ("주소",),
        "region": ("지역",),
        "grade": ("결정 등급",),
    },
    "marathon_events": {
        "name": ("대회명",),
        "date": ("대회일시",),
        "venue": ("대회장소",),
    },
}
"""데이터셋 slug → {필드: 원천 열 이름 alias}. 모든 alias가 응답에 없으면 형식 변경입니다."""


ODCLOUD_VERIFIED: frozenset[str] = frozenset(
    {"public_libraries", "tourism_lodging_status", "hotels_status", "marathon_events"}
)
"""2026-12-02 ODCloud 응답을 실제로 받아 열 이름이 파일 헤더와 같음을 확인한 데이터셋입니다."""

KCISA_RECORD_FIELDS: dict[str, tuple[str, ...]] = {
    "name": NAME_ALIASES,
    "address": ADDRESS_ALIASES,
    # 좌표는 검사하지 않는다 — 레저 클래스처럼 좌표 열이 원래 없는 데이터셋이 있다(파일 실측).
}
"""KCISA OpenAPI 행의 ``CultureRecord`` 필드 표입니다. 라이브 응답이 없어 미검증입니다."""

KCISA_VERIFIED: frozenset[str] = frozenset()
"""실응답으로 확인한 KCISA OpenAPI 데이터셋(아직 없음)."""


def validate_schema_drift_mode(value: str) -> SchemaDriftMode:
    """``schema_drift`` 인자를 검증합니다."""

    if value not in ("raise", "warn"):
        raise ValueError("schema_drift must be 'raise' or 'warn'")
    return value  # type: ignore[return-value]


def check_columns(
    slug: str,
    columns: Iterable[str],
    *,
    endpoint: str | None = None,
    mode: SchemaDriftMode = "raise",
    result_code: str = "SCHEMA_DRIFT",
    row_count: int | None = None,
    fields: Mapping[str, tuple[str, ...]] | None = None,
    verified: bool = True,
    reported: set[str] | None = None,
) -> None:
    """응답의 열(키) 집합에서 선언한 필드가 통째로 사라졌는지 검사합니다.

    ``fields``를 주지 않으면 ``SOURCE_FIELDS[slug]``를 씁니다(없으면 검사하지 않습니다).
    ``verified=False``면 표 전체가 미검증이라 경고만 냅니다. ``reported``를 주면 같은
    (slug, 사라진 필드) 조합의 미검증 경고는 그 집합의 수명(예: 클라이언트 하나) 동안 한 번만
    logger·warnings에 남깁니다(페이지마다 되풀이하지 않게). 선언한 필드가 **하나도** 없으면
    헤더 없는 파일일 수 있어 처음 보는 열의 이름(=첫 행 값일 수 있음) 대신 개수만 싣습니다.
    """

    table = fields if fields is not None else SOURCE_FIELDS.get(slug)
    if not table:
        return
    present = {str(column).strip().removeprefix("\ufeff") for column in columns}
    if not present:
        return
    missing = {
        field: aliases
        for field, aliases in table.items()
        if not any(alias in present for alias in aliases)
    }
    if not missing:
        return
    known = {alias for aliases in table.values() for alias in aliases}
    unknown = tuple(sorted(_clip(key) for key in present if key not in known))
    unverified = tuple(missing) if not verified else ()
    all_missing = len(missing) == len(table)
    error = McstSchemaDriftError(
        slug=slug,
        missing_fields=missing,
        unknown_keys=() if all_missing else unknown[:_MAX_UNKNOWN_KEYS],
        unknown_key_count=len(unknown) if all_missing else None,
        endpoint=endpoint,
        result_code=result_code,
        row_count=row_count,
        unverified_fields=unverified,
    )
    only_unverified = len(unverified) == len(missing)
    if reported is not None and only_unverified:
        key = f"{slug}:{','.join(sorted(missing))}"
        if key in reported:
            return
        reported.add(key)
    message = str(error)
    # 열 이름만 담긴 같은 메시지를 매번 남긴다(warnings 기본 필터는 반복을 한 번만 보인다).
    logger.warning("%s", message)
    # 미검증 필드만 사라졌으면 표가 틀렸을 수 있으므로 모드와 무관하게 경고만 낸다.
    if mode == "warn" or only_unverified:
        warnings.warn(message, McstSchemaDriftWarning, stacklevel=3)
        return
    raise error


def check_rows(
    slug: str,
    rows: Iterable[Mapping[str, Any]],
    *,
    endpoint: str | None = None,
    mode: SchemaDriftMode = "raise",
    surface: Literal["odcloud", "kcisa"] = "odcloud",
    reported: set[str] | None = None,
) -> None:
    """한 페이지의 모든 행을 합친 키 집합으로 :func:`check_columns`를 부릅니다.

    행이 없으면 검사하지 않습니다. ``surface="odcloud"``는 ``SOURCE_FIELDS`` 표를 쓰고
    ``ODCLOUD_VERIFIED`` 밖이면 미검증입니다. ``surface="kcisa"``는 ``KCISA_RECORD_FIELDS``를
    쓰고 ``KCISA_VERIFIED`` 밖이면 미검증입니다.
    """

    present: set[str] = set()
    count = 0
    for row in rows:
        count += 1
        present.update(str(key) for key in row)
    if count == 0:
        return
    if surface == "kcisa":
        check_columns(
            slug,
            present,
            endpoint=endpoint,
            mode=mode,
            row_count=count,
            fields=KCISA_RECORD_FIELDS,
            verified=slug in KCISA_VERIFIED,
            reported=reported,
        )
        return
    check_columns(
        slug,
        present,
        endpoint=endpoint,
        mode=mode,
        row_count=count,
        verified=slug in ODCLOUD_VERIFIED,
        reported=reported,
    )


def require_header(slug: str, fieldnames: Iterable[str] | None) -> None:
    """형식 표가 있는 데이터셋인데 헤더(열 이름)가 없으면 실패합니다.

    빈 본문·공백뿐인 본문은 행이 0개라 열 검사가 건너뛰어지므로 따로 막습니다(골프장은
    예전부터 이 경우 실패했습니다). 표가 없는 데이터셋은 검사하지 않습니다.
    """

    if slug not in SOURCE_FIELDS:
        return
    if any(str(name).strip().removeprefix("﻿") for name in fieldnames or ()):
        return
    error = McstSchemaDriftError(
        slug=slug,
        missing_fields=SOURCE_FIELDS[slug],
        endpoint=slug,
        result_code="CSV_SCHEMA_MISMATCH",
        detail="CSV 헤더가 없습니다(빈 본문 또는 공백뿐인 본문)",
    )
    logger.warning("%s", error)
    raise error


def _clip(key: str) -> str:
    return key if len(key) <= _MAX_KEY_LENGTH else key[: _MAX_KEY_LENGTH - 1] + "…"
