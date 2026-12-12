"""``http_transport`` 주입: 요청 경로·빌림(닫지 않음)·기본 경로·충돌."""

from __future__ import annotations

import httpx
import pytest

from mcst import CultureOpenApiClient, DataGoFileApiClient, FileDataClient, McstClient
from mcst._http import HttpClient

from .test_clients import FakeResponse, RoutedFakeSession
from .test_file_download import _file_download_entry

_CSV_URL = "https://big.kcisa.kr/common/bbsAtchFileDownload.do?downFileName=x.csv"
_REDIRECTED_CSV_URL = "https://big.kcisa.kr/files/x.csv"


class RecordingTransport(httpx.AsyncBaseTransport):
    def __init__(self, detail_url: str) -> None:
        self.detail_url = detail_url
        self.urls: list[str] = []
        self.user_agents: list[str | None] = []
        self.closed = False

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        self.urls.append(url)
        self.user_agents.append(request.headers.get("user-agent"))
        if url == self.detail_url:
            return httpx.Response(200, text=f"<a onclick=\"fnFileDwld('{_CSV_URL}')\">다운로드</a>")
        if url == _CSV_URL:
            return httpx.Response(302, headers={"location": _REDIRECTED_CSV_URL})
        if url == _REDIRECTED_CSV_URL:
            return httpx.Response(200, content=b"h1,h2\nv1,v2\n")
        return httpx.Response(404)

    async def aclose(self) -> None:
        self.closed = True


async def test_file_client_download_goes_through_injected_transport() -> None:
    entry = _file_download_entry(file_url=None)
    injected = RecordingTransport(entry.detail_url)
    async with FileDataClient(http_transport=injected, max_rps=1000) as client:
        rows = await client.read_csv(entry)

    assert rows == [{"h1": "v1", "h2": "v2"}]
    assert injected.urls == [entry.detail_url, _CSV_URL, _REDIRECTED_CSV_URL]
    assert all(ua and "mcst/" in ua for ua in injected.user_agents)
    assert injected.closed is False


async def test_mcst_client_threads_http_transport_to_all_subclients() -> None:
    entry = _file_download_entry(file_url=None)
    injected = RecordingTransport(entry.detail_url)
    client = McstClient("fake-key", http_transport=injected)
    for http in (client.culture._http, client.data_go._http, client.file_data._http):
        assert http._http_transport is injected
    await client.aclose()
    assert injected.closed is False


async def test_default_session_unchanged() -> None:
    http = HttpClient()
    session = http._ready()
    try:
        assert isinstance(session, httpx.AsyncClient)
        assert isinstance(session._transport, httpx.AsyncHTTPTransport)
        assert session.follow_redirects is True
    finally:
        await http.aclose()


@pytest.mark.parametrize(
    "factory", [FileDataClient, CultureOpenApiClient, DataGoFileApiClient, McstClient]
)
def test_session_and_http_transport_conflict(factory: type) -> None:
    session = RoutedFakeSession({"https://example.invalid/": FakeResponse("")})
    with pytest.raises(ValueError, match="only one of"):
        factory(session=session, http_transport=RecordingTransport("https://example.invalid/"))


def test_http_transport_type_checked() -> None:
    with pytest.raises(TypeError, match="http_transport"):
        HttpClient(http_transport=object())  # type: ignore[arg-type]
