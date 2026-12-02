"""원천 형식 변경(schema drift) 감지 시험."""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest

from mcst import (
    CultureOpenApiClient,
    DataGoFileApiClient,
    McstParseError,
    McstSchemaDriftError,
    McstSchemaDriftWarning,
)
from mcst._convert import parse_coordinates
from mcst._schema import ODCLOUD_VERIFIED, SOURCE_FIELDS, check_columns, check_rows
from mcst.catalog import ALL_DATASETS
from mcst.file_data import _parse_csv_rows
from mcst.models import CultureRecord

from .test_clients import FakeResponse, FakeSession


def test_every_declared_slug_is_in_the_catalog():
    assert set(SOURCE_FIELDS) <= set(ALL_DATASETS)


def test_renamed_csv_columns_raise_drift_with_unknown_columns():
    # 아동서점 2026-08-15 재등록 같은 열 교체를 되짚는다(옛 FCLTY_* → 새 TITLE/ADDRESS).
    raw = "FCLTY_NM,FCLTY_ROAD_NM_ADDR\n어린이책방,서울 종로구\n".encode()

    with pytest.raises(McstSchemaDriftError) as captured:
        _parse_csv_rows(raw, "children_bookstores_csv", None)

    error = captured.value
    assert isinstance(error, McstParseError)
    assert error.result_code == "CSV_SCHEMA_MISMATCH"
    assert error.failure_kind == "parse"
    assert set(error.missing_fields) == {
        "name",
        "address",
        "coordinates",
        "contact",
        "resource_id",
    }
    assert error.unknown_keys == ("FCLTY_NM", "FCLTY_ROAD_NM_ADDR")
    # 값은 메시지에 싣지 않는다.
    assert "어린이책방" not in str(error)


def test_alias_and_blank_values_are_accepted():
    raw = (
        "TITLE,LOCAL_ID,COORDINATES,CONTACT_POINT,ADDRESS\n"
        "어린이책방,ID1,,,서울\n"
    ).encode()

    rows = _parse_csv_rows(raw, "children_bookstores_csv", None)

    assert rows[0]["COORDINATES"] == ""


def test_leisure_classes_do_not_require_coordinates():
    raw = "TITLE,ADDRESS,CATEGORY1\n강습,서울,레저\n".encode()

    assert _parse_csv_rows(raw, "leisure_classes_csv", None)[0]["TITLE"] == "강습"


def test_header_only_csv_is_checked_by_header():
    with pytest.raises(McstSchemaDriftError):
        _parse_csv_rows("이름,소재지\n".encode(), "golf_courses_status", None)


def test_unknown_slug_is_not_checked():
    assert _parse_csv_rows(b"a,b\n1,2\n", "fixture", None) == [{"a": "1", "b": "2"}]


def test_warn_mode_warns_logs_and_returns_rows(caplog):
    raw = "PLACE,ADDR\n공원,서울\n".encode()

    with caplog.at_level(logging.WARNING, logger="mcst"):
        with pytest.warns(McstSchemaDriftWarning):
            rows = _parse_csv_rows(raw, "world_restaurants_csv", None, "warn")

    assert rows == [{"PLACE": "공원", "ADDR": "서울"}]
    assert "world_restaurants_csv" in caplog.text


def test_raise_mode_also_logs_every_time(caplog):
    raw = "PLACE\n공원\n".encode()

    with caplog.at_level(logging.WARNING, logger="mcst"):
        for _ in range(2):
            with pytest.raises(McstSchemaDriftError) as captured:
                _parse_csv_rows(raw, "hotels_status", None)

    assert captured.value.retryable is False
    assert captured.value.unverified_fields == ()
    assert caplog.text.count("hotels_status") == 2
    assert "공원" not in caplog.text


def test_bom_prefixed_header_is_normalized():
    check_columns("marathon_events", ["﻿대회명", "대회일시", "대회장소"])


def test_sparse_rows_are_not_drift_but_missing_everywhere_is():
    rows = [
        {"대회명": "a", "대회일시": "b"},
        {"대회명": "c", "대회장소": "d"},
    ]
    check_rows("marathon_events", rows)

    with pytest.raises(McstSchemaDriftError) as captured:
        check_rows("marathon_events", [{"대회명": "a", "대회일시": "b"}])
    assert captured.value.missing_fields == {"venue": ("대회장소",)}
    assert captured.value.row_count == 1


def test_empty_page_is_not_checked():
    check_rows("marathon_events", [])


def test_unknown_keys_are_bounded():
    columns = [f"열{index:02d}" for index in range(30)] + ["X" * 200]
    with pytest.raises(McstSchemaDriftError) as captured:
        check_columns("hotels_status", columns)
    assert len(captured.value.unknown_keys) == 10
    assert all(len(key) <= 64 for key in captured.value.unknown_keys)


async def test_odcloud_page_with_renamed_columns_raises_drift():
    response = FakeResponse(
        '{"page":1,"perPage":1,"totalCount":1,"data":[{"library_name":"시립"}]}',
        headers={"Content-Type": "application/json"},
    )
    client = DataGoFileApiClient("secret-key", session=FakeSession(response))

    with pytest.raises(McstSchemaDriftError) as captured:
        await client.public_libraries(per_page=1)

    assert captured.value.unknown_keys == ("library_name",)
    assert "secret-key" not in str(captured.value)


async def test_unverified_odcloud_dataset_only_warns():
    # 골프장 ODCloud는 2026-12-02 401이라 응답을 받지 못했다 — 파일 표를 쓰되 미검증이다.
    assert "golf_courses_status" not in ODCLOUD_VERIFIED
    with pytest.warns(McstSchemaDriftWarning, match=r"\[미검증\]"):
        check_rows("golf_courses_status", [{"name": "x"}])


async def test_kcisa_page_is_unverified_and_only_warns(caplog):
    xml = (
        "<response><header><resultCode>00</resultCode></header><body><items>"
        "<item><facility_title>시설</facility_title></item>"
        "</items><totalCount>1</totalCount></body></response>"
    )
    client = CultureOpenApiClient(
        "secret-key",
        session=FakeSession(FakeResponse(xml, headers={"Content-Type": "application/xml"})),
    )

    with caplog.at_level(logging.WARNING, logger="mcst"):
        with pytest.warns(McstSchemaDriftWarning, match=r"name\(.*\)\[미검증\]"):
            page = await client.leisure_classes()

    assert page.items[0].name is None
    assert "facility_title" in caplog.text


async def test_odcloud_warn_mode_returns_page():
    response = FakeResponse(
        '{"page":1,"perPage":1,"totalCount":1,"data":[{"library_name":"시립"}]}',
        headers={"Content-Type": "application/json"},
    )
    client = DataGoFileApiClient("secret-key", session=FakeSession(response), schema_drift="warn")

    with pytest.warns(McstSchemaDriftWarning):
        page = await client.public_libraries(per_page=1)

    assert page.items == ({"library_name": "시립"},)


def test_invalid_mode_is_rejected():
    with pytest.raises(ValueError, match="schema_drift"):
        DataGoFileApiClient("k", schema_drift="ignore")  # type: ignore[arg-type]


def _observed_columns():
    path = Path(__file__).parent / "fixtures" / "source_columns_20261202.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    for surface in ("file_download", "odcloud"):
        for slug, columns in data[surface].items():
            yield pytest.param(slug, columns, id=f"{surface}:{slug}")


@pytest.mark.parametrize(("slug", "columns"), list(_observed_columns()))
def test_declared_fields_match_observed_source_columns(slug, columns):
    """실측 원천 열 이름으로 표가 지금 원천과 맞는지(이미 어긋난 곳이 없는지) 확인한다."""

    check_columns(slug, columns)



def _recorded_coordinates():
    path = Path(__file__).parent / "fixtures" / "kcisa_coordinates_20261202.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    for slug, entry in data["examples"].items():
        for value in entry["values"]:
            yield pytest.param(value, id=slug)


@pytest.mark.parametrize("value", list(_recorded_coordinates()))
def test_recorded_kcisa_coordinates_parse_inside_korea(value):
    pair = parse_coordinates(value)

    assert pair is not None
    lon, lat = pair
    assert 124 <= lon <= 132 and 33 <= lat <= 43


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("N37.545904, E126.92094", (126.92094, 37.545904)),
        ("35.86561079 , 128.6083915", (128.6083915, 35.86561079)),
        ("37.54497283 126.9676467", (126.9676467, 37.54497283)),
        ("위도:37.39860599, 경도:126.6432039", (126.6432039, 37.39860599)),
        ("위도 : 37.39860599, 경도 : 126.6432039", (126.6432039, 37.39860599)),
        ("126.9676467 37.54497283", (126.9676467, 37.54497283)),
        ("E126.92094, N37.545904", (126.92094, 37.545904)),
        ("", None),
        ("N37.5", None),
        ("N37.5, N126.9", None),
        ("0, 0", None),
        ("abc, def", None),
    ],
)
def test_parse_coordinates_formats(text, expected):
    assert parse_coordinates(text) == expected


def test_culture_record_reads_coordinates_column():
    # 실측 행 모양(값은 공개 시설 좌표 예시): 반려동물 동반 문화시설 CSV.
    record = CultureRecord.from_row(
        {
            "TITLE": "시설",
            "ADDRESS": "서울 관악구",
            "COORDINATES": "N37.4711305, E126.937598",
            "CATEGORY1": "문화",
        }
    )

    assert (record.longitude, record.latitude) == (126.937598, 37.4711305)
    assert record.category == "문화"


def test_culture_record_prefers_explicit_columns():
    record = CultureRecord.from_row(
        {"FCLTY_NM": "서점", "FCLTY_LA": "37.5", "FCLTY_LO": "127.0", "COORDINATES": "N35, E129"}
    )

    assert (record.name, record.longitude, record.latitude) == ("서점", 127.0, 37.5)
