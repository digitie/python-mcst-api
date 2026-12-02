"""클라이언트가 공유하는 작은 변환 도우미입니다."""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any


def strip_or_none(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def to_int_or_none(value: Any) -> int | None:
    text = strip_or_none(value)
    if text is None:
        return None
    try:
        return int(float(text.replace(",", "")))
    except ValueError:
        return None


def to_float_or_none(value: Any) -> float | None:
    text = strip_or_none(value)
    if text is None:
        return None
    try:
        return float(text.replace(",", ""))
    except ValueError:
        return None


def without_none(params: Mapping[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in params.items() if value is not None}


def first_value(row: Mapping[str, Any], *names: str) -> Any:
    folded = {str(key).casefold(): value for key, value in row.items()}
    for name in names:
        if name in row:
            return row[name]
        value = folded.get(name.casefold())
        if value is not None:
            return value
    return None


_COORD_TOKEN_RE = re.compile(
    r"^(?:(?P<label>위도|경도)\s*:\s*|(?P<axis>[NSEW]))?(?P<value>-?\d+(?:\.\d+)?)$",
    re.IGNORECASE,
)
_KOREAN_AXIS = {"위도": "N", "경도": "E"}


def _in_korea(lon: float, lat: float) -> bool:
    return 124.0 <= lon <= 132.0 and 33.0 <= lat <= 43.0


def parse_coordinates(text: Any) -> tuple[float, float] | None:
    """KCISA ``COORDINATES`` 텍스트를 ``(경도, 위도)``로 바꿉니다.

    2026-12-02 실측 형식(파일데이터 10종 전 행):

    - ``"N37.545904, E126.92094"`` — N/E 접두, 위도·경도 순(KCISA 공통 7종).
    - ``"35.86561079 , 128.6083915"``·``"37.54497283 126.9676467"`` — 평문 위도·경도 순(서점).
    - ``"위도:37.39860599, 경도:126.6432039"`` — 한글 축 라벨(아동서점 재등록본).

    축 표시가 없으면 위도·경도 순으로 읽되, 한국 범위를 벗어나고 뒤집으면 맞을 때만 뒤집습니다.
    형식이 다르거나 한국 범위(경도 124~132, 위도 33~43) 밖이면 ``None``입니다.
    """

    raw = strip_or_none(text)
    if raw is None:
        return None
    tokens = [token for token in re.split(r"[,\s]+", re.sub(r"(위도|경도)\s*:\s*", r"\1:", raw))]
    tokens = [token for token in tokens if token]
    if len(tokens) != 2:
        return None
    parsed: list[tuple[str | None, float]] = []
    for token in tokens:
        match = _COORD_TOKEN_RE.match(token)
        if match is None:
            return None
        label = match.group("label")
        axis = _KOREAN_AXIS[label] if label else (match.group("axis") or "").upper() or None
        value = float(match.group("value"))
        if axis == "S":
            axis, value = "N", -value
        elif axis == "W":
            axis, value = "E", -value
        parsed.append((axis, value))
    axes = [axis for axis, _ in parsed]
    if all(axis is not None for axis in axes):
        if set(axes) != {"N", "E"}:
            return None
        by_axis = dict(parsed)
        lon, lat = by_axis["E"], by_axis["N"]
    elif any(axis is not None for axis in axes):
        return None
    else:
        lat, lon = parsed[0][1], parsed[1][1]
        if not _in_korea(lon, lat) and _in_korea(lat, lon):
            lon, lat = lat, lon
    return (lon, lat) if _in_korea(lon, lat) else None
