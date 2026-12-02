"""원천 파일·응답 형식 변경(schema drift) 감지입니다.

문체부 파일데이터는 재등록·개편 때 열 이름이 통째로 바뀌곤 합니다(예: 아동서점
2026-08-15 재등록에서 ``FCLTY_*`` 열이 ``TITLE``/``ADDRESS``/``COORDINATES``로 교체).
행을 ``dict``로만 돌려주면 소비자의 ``row.get("옛이름")``이 오류 없이 ``None``이 되어
모든 행이 조용히 버려집니다. 이 모듈은 데이터셋별로 "원천이 보내는 필드 → 열 이름
alias" 표를 두고, 응답(CSV 헤더 또는 한 페이지의 모든 행)에서 어떤 필드의 alias가
**하나도 없으면** 형식 변경으로 봅니다. 값이 빈 것은 정상이고, 일부 행에만 키가 없는
것도 정상(희소 필드)입니다.

표는 2026-12-02 실측 헤더(파일 다운로드 18종, ODCloud 응답 4종) 기준입니다.
데이터셋을 이 표에 없게 두면 검사하지 않습니다.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable, Mapping
from typing import Any, Literal

from .exceptions import McstSchemaDriftError

SchemaDriftMode = Literal["raise", "warn"]
"""형식 변경을 감지했을 때의 동작입니다. 기본은 ``"raise"``입니다."""

_MAX_UNKNOWN_KEYS = 10
_MAX_KEY_LENGTH = 64

_logger = logging.getLogger("mcst.schema")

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
) -> None:
    """응답의 열(키) 집합에서 선언한 필드가 통째로 사라졌는지 검사합니다."""

    fields = SOURCE_FIELDS.get(slug)
    if not fields:
        return
    present = {str(column).strip().removeprefix("﻿") for column in columns}
    if not present:
        return
    missing = {
        field: aliases
        for field, aliases in fields.items()
        if not any(alias in present for alias in aliases)
    }
    if not missing:
        return
    known = {alias for aliases in fields.values() for alias in aliases}
    unknown = tuple(sorted(_clip(key) for key in present if key not in known))
    error = McstSchemaDriftError(
        slug=slug,
        missing_fields=missing,
        unknown_keys=unknown[:_MAX_UNKNOWN_KEYS],
        endpoint=endpoint,
        result_code=result_code,
        row_count=row_count,
    )
    if mode == "warn":
        _logger.warning("%s", error)
        return
    raise error


def check_rows(
    slug: str,
    rows: Iterable[Mapping[str, Any]],
    *,
    endpoint: str | None = None,
    mode: SchemaDriftMode = "raise",
) -> None:
    """한 페이지의 모든 행을 합친 키 집합으로 :func:`check_columns`를 부릅니다.

    행이 없으면 검사하지 않습니다.
    """

    present: set[str] = set()
    count = 0
    for row in rows:
        count += 1
        present.update(str(key) for key in row)
    if count == 0:
        return
    check_columns(slug, present, endpoint=endpoint, mode=mode, row_count=count)


def _clip(key: str) -> str:
    return key if len(key) <= _MAX_KEY_LENGTH else key[: _MAX_KEY_LENGTH - 1] + "…"
