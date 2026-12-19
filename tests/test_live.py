from __future__ import annotations

import io
import os
import zipfile

import pytest

from mcst import CultureOpenApiClient, FileDataClient, McstClient
from mcst._convert import parse_coordinates
from mcst._schema import ODCLOUD_VERIFIED
from mcst.catalog import ALL_DATASETS, DatasetKind
from mcst.debug import REDACTED
from mcst.exceptions import McstAuthError, McstNetworkError
from mcst.models import CultureRecord

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(os.getenv("MCST_RUN_LIVE") != "1", reason="MCST_RUN_LIVE=1 필요"),
]


def _service_key() -> str:
    for name in ("KCISA_SERVICE_KEY", "DATA_GO_KR_SERVICE_KEY"):
        value = os.getenv(name)
        if value:
            return value.strip().strip('"').strip("'")
    pytest.skip("KCISA_SERVICE_KEY 또는 DATA_GO_KR_SERVICE_KEY 미설정")


@pytest.mark.parametrize("slug", ["leisure_classes", "leisure_activity_facilities"])
async def test_live_kcisa(slug):
    key = _service_key()
    async with CultureOpenApiClient(key, timeout=20, retries=0) as client:
        try:
            page = await client.request(slug, num_of_rows=1)
        except (McstAuthError, McstNetworkError) as exc:
            pytest.skip(f"{slug}: {exc}")
    assert page.page_no == 1
    assert page.num_of_rows == 1
    assert page.items
    assert key not in repr(page.raw)


@pytest.mark.parametrize("slug", sorted(ODCLOUD_VERIFIED))
async def test_live_odcloud_verified_datasets(slug):
    key = os.getenv("DATA_GO_KR_SERVICE_KEY")
    if not key:
        pytest.skip("DATA_GO_KR_SERVICE_KEY 미설정")
    async with McstClient(key, timeout=20, retries=0) as client:
        page = await client.data_go.request(slug, per_page=1)
        assert page.items, f"{slug}: 빈 ODCloud 응답"
        assert key not in repr(page.raw)


async def test_live_odcloud_debug_fetch_and_iter_items():
    key = os.getenv("DATA_GO_KR_SERVICE_KEY")
    if not key:
        pytest.skip("DATA_GO_KR_SERVICE_KEY 미설정")
    async with McstClient(key, timeout=20, retries=0) as client:
        run = await client.debug_fetch("hotels_status", num_of_rows=1)
        assert run.error is None, run.error
        assert run.parsed.items
        assert run.request["query"]["serviceKey"] == REDACTED
        assert key not in repr(run)

        items = [
            item
            async for item in client.data_go.iter_items(
                "public_libraries", per_page=2, max_pages=2, max_items=3
            )
        ]
        assert len(items) == 3


@pytest.mark.parametrize(
    "slug",
    [
        entry.slug
        for entry in ALL_DATASETS.values()
        if entry.kind in {DatasetKind.FILE_DOWNLOAD, DatasetKind.DATA_GO_FILE_API}
        and entry.slug not in {"public_sports_facilities", "registered_sports_businesses"}
    ],
)
async def test_live_file_csv(slug, record_property):
    async with FileDataClient(timeout=30, retries=0) as client:
        rows = await client.read_csv(slug)
    assert rows, f"{slug}: 빈 파일"
    if slug == "golf_courses_status":
        assert {"지역", "이름", "사업자", "소재지", "면적(제곱미터)", "홀", "구분"} <= set(rows[0])
        record_property("csv_row_count", len(rows))
        record_property("csv_headers", list(rows[0]))

    assert len(rows[0]) >= 2, f"{slug}: 복수 CSV 컬럼 없음"
    assert all(
        isinstance(key, str) and not key.lstrip().startswith(("<", "{", "[")) for key in rows[0]
    ), f"{slug}: CSV 대신 HTML/XML/JSON 오류 본문 또는 잘못된 컬럼 수 수신"

    # 좌표 열이 있는 파일데이터는 실응답 행의 좌표 파싱과 CultureRecord 변환도 검증한다.
    if "COORDINATES" in rows[0]:
        coord_row = next((r for r in rows[:200] if r.get("COORDINATES", "").strip()), None)
        if coord_row is not None:
            parsed_coords = parse_coordinates(coord_row["COORDINATES"])
            assert parsed_coords is not None, (
                f"{slug}: 좌표 파싱 실패: {coord_row['COORDINATES']!r}"
            )
            record = CultureRecord.from_row(coord_row)
            assert record.longitude == parsed_coords[0]
            assert record.latitude == parsed_coords[1]


@pytest.mark.parametrize(
    "slug,zip_marker",
    [
        ("public_sports_facilities", "xl/workbook.xml"),
        ("registered_sports_businesses", "Contents/header.xml"),
    ],
)
async def test_live_file_document_download(slug, zip_marker):
    # 실제 원본은 XLSX/HWPX/PDF 문서이므로 다운로드 계약과 컨테이너 무결성을 확인한다.
    async with FileDataClient(timeout=30, retries=0) as client:
        data = await client.download(slug)
    assert data, f"{slug}: 빈 문서 응답"
    if data.startswith(b"%PDF-"):
        assert b"%%EOF" in data[-1024:], f"{slug}: PDF 종료 마커 없음"
        return
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        assert zip_marker in archive.namelist()
        assert archive.read(zip_marker)
        assert archive.testzip() is None
