"""적대적 리뷰에서 발견된 보안·계약·엣지케이스 회귀 테스트입니다."""

from __future__ import annotations

import io
import json
import logging
import zipfile
from dataclasses import dataclass
from typing import Any
from zoneinfo import ZoneInfoNotFoundError

import pytest

from mcst import (
    CultureOpenApiClient,
    DataGoFileApiClient,
    FileDataClient,
    McstClient,
    save_fixture,
)
from mcst._convert import first_value, parse_coordinates, to_float_or_none, to_int_or_none
from mcst.debug import REDACTED, DebugRun, fixture_from_debug_run, redact_sensitive
from mcst.exceptions import (
    McstAuthError,
    McstParseError,
    McstRateLimitError,
    McstRequestError,
)
from mcst.file_data import _extract_csv_bytes
from mcst.models import CultureRecord


@dataclass
class FakeResponse:
    text: str
    status_code: int = 200
    headers: dict[str, str] | None = None

    def __post_init__(self) -> None:
        if self.headers is None:
            self.headers = {}

    @property
    def content(self) -> bytes:
        return self.text.encode("utf-8")

    def json(self) -> Any:
        return json.loads(self.text)


class FakeSession:
    def __init__(self, responses: FakeResponse | list[FakeResponse]) -> None:
        self._responses = responses if isinstance(responses, list) else [responses]
        self.calls: list[tuple[str, dict[str, Any], float]] = []

    async def get(
        self,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        timeout: float,
    ) -> FakeResponse:
        idx = min(len(self.calls), len(self._responses) - 1)
        self.calls.append((url, dict(params or {}), timeout))
        return self._responses[idx]


@pytest.mark.parametrize(
    "bad_function",
    [
        "culture.x/../../escape",
        "..",
        ".",
        "",
        "   ",
        "/abs/path",
        r"culture\..\escape",
        "C:drive",
    ],
)
def test_save_fixture_rejects_path_traversal_function(tmp_path, bad_function):
    run = DebugRun(
        function=bad_function,
        input={},
        request={},
        response={},
        parsed=None,
        processed=None,
    )
    with pytest.raises(ValueError):
        save_fixture(run, base_dir=tmp_path, case_name="case1")
    assert list(tmp_path.iterdir()) == []


def test_fixture_from_debug_run_falls_back_when_tzdata_missing(monkeypatch):
    import mcst.debug as debug_mod

    def _raise_zoneinfo(_key: str) -> Any:
        raise ZoneInfoNotFoundError("Asia/Seoul")

    monkeypatch.setattr(debug_mod, "ZoneInfo", _raise_zoneinfo)
    run = DebugRun(
        function="culture.test",
        input={},
        request={},
        response={},
        parsed=None,
        processed=None,
    )
    fixture = fixture_from_debug_run(run, case_name="tz_fallback")
    assert fixture["meta"]["created_at"].endswith("+09:00")


async def test_xml_error_with_empty_body_raises_auth_error_instead_of_parse_error():
    xml = (
        "<response>"
        "<header><resultCode>30</resultCode>"
        "<resultMsg>SERVICE KEY IS NOT REGISTERED ERROR.</resultMsg></header>"
        "<body/>"
        "</response>"
    )
    session = FakeSession(FakeResponse(xml, headers={"Content-Type": "application/xml"}))
    client = CultureOpenApiClient("secret-key", session=session)

    with pytest.raises(McstAuthError) as exc_info:
        await client.leisure_activity_facilities(num_of_rows=1)
    assert exc_info.value.result_code == "30"

    run = await client.debug_request("leisure_activity_facilities", num_of_rows=1)
    assert run.error is not None
    assert run.error["type"] == "McstAuthError"


async def test_xml_nodata_with_empty_body_returns_empty_page():
    xml = (
        "<response>"
        "<header><resultCode>03</resultCode><resultMsg>NODATA_ERROR</resultMsg></header>"
        "<body/>"
        "</response>"
    )
    session = FakeSession(FakeResponse(xml, headers={"Content-Type": "application/xml"}))
    client = CultureOpenApiClient("secret-key", session=session)

    page = await client.leisure_activity_facilities(num_of_rows=1)
    assert page.items == ()


@pytest.mark.parametrize(
    ("code", "auth_msg", "expected"),
    [
        ("30", "SERVICE_KEY_IS_NOT_REGISTERED_ERROR", McstAuthError),
        ("22", "LIMITED_NUMBER_OF_SERVICE_REQUESTS_EXCEEDS_ERROR", McstRateLimitError),
        ("99", "UNKNOWN_GATEWAY_ERROR", McstRequestError),
    ],
)
async def test_openapi_service_response_cmm_msg_header_raises(code, auth_msg, expected):
    xml = (
        "<OpenAPI_ServiceResponse>"
        "<cmmMsgHeader>"
        "<errMsg>SERVICE ERROR</errMsg>"
        f"<returnAuthMsg>{auth_msg}</returnAuthMsg>"
        f"<returnReasonCode>{code}</returnReasonCode>"
        "</cmmMsgHeader>"
        "</OpenAPI_ServiceResponse>"
    )
    session = FakeSession(FakeResponse(xml, headers={"Content-Type": "application/xml"}))
    client = CultureOpenApiClient("secret-key", session=session)

    with pytest.raises(expected) as exc_info:
        await client.leisure_activity_facilities(num_of_rows=1)
    assert exc_info.value.result_code == code


async def test_utf8_bom_xml_and_json_responses_parse():
    bom_xml = (
        "\ufeff<response>"
        "<header><resultCode>00</resultCode><resultMsg>OK</resultMsg></header>"
        "<body><totalCount>1</totalCount>"
        "<items><item><title>BOM 시설</title><address>서울</address></item></items>"
        "</body></response>"
    )
    xml_client = CultureOpenApiClient(
        "secret-key",
        session=FakeSession(FakeResponse(bom_xml, headers={"Content-Type": "text/plain"})),
    )
    xml_page = await xml_client.leisure_activity_facilities(num_of_rows=1)
    assert xml_page.items[0].name == "BOM 시설"

    bom_json = (
        '\ufeff{"page":1,"perPage":1,"totalCount":1,'
        '"data":[{"도서관명":"BOM 도서관","도서관코드":"1","행정구역":"서울","시군구":"중구"}]}'
    )
    json_client = DataGoFileApiClient(
        "secret-key",
        session=FakeSession(FakeResponse(bom_json, headers={"Content-Type": "text/plain"})),
    )
    json_page = await json_client.public_libraries(per_page=1)
    assert json_page.items[0]["도서관명"] == "BOM 도서관"


def test_convert_first_value_skips_none_and_blank_but_keeps_zero():
    assert first_value({"address": None, "roadAddress": "서울시"}, "address", "roadAddress") == (
        "서울시"
    )
    assert first_value({"address": "  ", "roadAddress": "서울시"}, "address", "roadAddress") == (
        "서울시"
    )
    assert first_value({"count": 0, "fallback": 9}, "count", "fallback") == 0
    assert first_value({"flag": False, "fallback": True}, "flag", "fallback") is False

    record = CultureRecord.from_row(
        {
            "title": "테스트",
            "address": None,
            "roadAddress": "서울시 중구",
            "longitude": None,
            "FCLTY_LO": "127.0",
            "latitude": "",
            "FCLTY_LA": "37.5",
        }
    )
    assert record.address == "서울시 중구"
    assert record.longitude == 127.0
    assert record.latitude == 37.5


def test_convert_non_finite_numbers_and_spaced_cardinal_coordinates():
    for raw in ("inf", "-inf", "Infinity", "nan", "NaN"):
        assert to_int_or_none(raw) is None
        assert to_float_or_none(raw) is None

    assert parse_coordinates("N 37.5, E 126.9") == (126.9, 37.5)
    assert parse_coordinates("N 37.5 E 126.9") == (126.9, 37.5)
    assert parse_coordinates("n 37.545904, e 126.92094") == (126.92094, 37.545904)


async def test_iter_items_zero_limits_and_page_no_gt_1_and_duplicate_guard():
    # max_items=0 / max_pages=0 은 HTTP 요청을 보내지 않는다.
    empty_session = FakeSession(FakeResponse("{}"))
    culture = CultureOpenApiClient("secret-key", session=empty_session)
    data_go = DataGoFileApiClient("secret-key", session=empty_session)

    assert [x async for x in culture.iter_items("leisure_classes", max_items=0)] == []
    assert [x async for x in culture.iter_items("leisure_classes", max_pages=0)] == []
    assert [x async for x in data_go.iter_items("public_libraries", max_items=0)] == []
    assert [x async for x in data_go.iter_items("public_libraries", max_pages=0)] == []
    assert empty_session.calls == []

    # page_no=2 시작 시 total_count=3 이면 2페이지에서 정상 종료한다.
    page2_json = (
        '{"page":2,"perPage":2,"totalCount":3,'
        '"data":[{"도서관명":"3번","도서관코드":"3","행정구역":"서울","시군구":"중구"}]}'
    )
    od_session = FakeSession(
        [
            FakeResponse(page2_json, headers={"Content-Type": "application/json"}),
            FakeResponse(page2_json, headers={"Content-Type": "application/json"}),
        ]
    )
    od_client = DataGoFileApiClient("secret-key", session=od_session)
    items = [item async for item in od_client.iter_items("public_libraries", page_no=2, per_page=2)]
    assert len(items) == 1
    assert len(od_session.calls) == 1

    # 동일 페이지를 반복 반환하는 엔드포인트에서 중복 페이지 가드가 무한 루프를 막는다.
    dup_json = (
        '{"page":1,"perPage":1,"totalCount":100,'
        '"data":[{"도서관명":"반복","도서관코드":"1","행정구역":"서울","시군구":"중구"}]}'
    )
    dup_session = FakeSession(FakeResponse(dup_json, headers={"Content-Type": "application/json"}))
    dup_client = DataGoFileApiClient("secret-key", session=dup_session)
    dup_items = [item async for item in dup_client.iter_items("public_libraries", per_page=1)]
    assert len(dup_items) == 1
    assert len(dup_session.calls) == 2


async def test_data_go_and_debug_fetch_forward_timeout():
    response = FakeResponse(
        '{"page":1,"perPage":1,"totalCount":1,'
        '"data":[{"호텔명":"시립호텔","주소":"서울","지역":"서울","결정 등급":"5성"}]}',
        headers={"Content-Type": "application/json"},
    )
    session = FakeSession(response)
    client = McstClient("secret-key", session=session)

    await client.data_go.request("hotels_status", per_page=1, timeout=12.5)
    assert session.calls[-1][2] == 12.5

    run = await client.debug_fetch("hotels_status", num_of_rows=1, timeout=14.5)
    assert run.error is None
    assert session.calls[-1][2] == 14.5


async def test_mcst_client_aclose_closes_all_children_on_partial_failure():
    client = McstClient("secret-key")
    closed: list[str] = []

    async def fail_culture() -> None:
        closed.append("culture")
        raise RuntimeError("culture close failed")

    async def ok_data_go() -> None:
        closed.append("data_go")

    async def ok_file_data() -> None:
        closed.append("file_data")

    client.culture.aclose = fail_culture  # type: ignore[method-assign]
    client.data_go.aclose = ok_data_go  # type: ignore[method-assign]
    client.file_data.aclose = ok_file_data  # type: ignore[method-assign]

    with pytest.raises(RuntimeError, match="culture close failed"):
        await client.aclose()

    assert closed == ["culture", "data_go", "file_data"]
    assert client.closed is True


async def test_rustfs_rejects_dot_and_slash_buckets(tmp_path):
    client = FileDataClient()
    for bad_bucket in ("..", ".", "a/b", r"a\b", "   "):
        with pytest.raises(ValueError, match="bucket"):
            await client.save_rustfs(
                "leisure_classes_csv",
                tmp_path / "out.csv",
                bucket=bad_bucket,
                endpoint_url="http://127.0.0.1:9000",
                access_key_id="ak",
                secret_access_key="sk",
            )


def test_extract_csv_bytes_rejects_oversized_zip_member(monkeypatch):
    import mcst.file_data as file_data_mod

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("big.csv", "a,b\n1,2\n")

    monkeypatch.setattr(file_data_mod, "_MAX_CSV_EXTRACTED_BYTES", 4)
    with pytest.raises(McstParseError) as exc_info:
        _extract_csv_bytes(buf.getvalue(), "test_slug")
    assert exc_info.value.result_code == "ZIP_MEMBER_TOO_LARGE"


def test_auth_key_redacted_in_logs_and_debug_dict():
    assert redact_sensitive({"authKey": "top-secret", "auth_key": "top-secret-2"}) == {
        "authKey": REDACTED,
        "auth_key": REDACTED,
    }
    httpcore_logger = logging.getLogger("httpcore")
    assert any(type(f).__name__ == "_KeyLogFilter" for f in httpcore_logger.filters)
    record = logging.LogRecord(
        name="httpcore",
        level=logging.DEBUG,
        pathname=__file__,
        lineno=1,
        msg="GET /api?authKey=my-secret-key&page=1",
        args=(),
        exc_info=None,
    )
    for log_filter in httpcore_logger.filters:
        log_filter.filter(record)
    assert "my-secret-key" not in record.getMessage()
    assert "authKey=[redacted]" in record.getMessage()
