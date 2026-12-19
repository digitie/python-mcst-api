"""클라이언트가 공유하는 작은 변환 도우미입니다."""

from __future__ import annotations

import math
import re
from collections.abc import Mapping
from typing import Any


def strip_or_none(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def to_int_or_none(value: Any) -> int | None:
    parsed = to_float_or_none(value)
    if parsed is None:
        return None
    return int(parsed)


def to_float_or_none(value: Any) -> float | None:
    text = strip_or_none(value)
    if text is None:
        return None
    try:
        parsed = float(text.replace(",", ""))
    except ValueError:
        return None
    return parsed if math.isfinite(parsed) else None


def without_none(params: Mapping[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in params.items() if value is not None}


def _has_value(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    return True


def first_value(row: Mapping[str, Any], *names: str) -> Any:
    folded: dict[str, Any] = {}
    for key, value in row.items():
        folded_key = str(key).casefold()
        if folded_key not in folded or not _has_value(folded[folded_key]):
            folded[folded_key] = value
    for name in names:
        if name in row and _has_value(row[name]):
            return row[name]
        value = folded.get(name.casefold())
        if _has_value(value):
            return value
    return None


_COORD_TOKEN_RE = re.compile(
    r"^(?:(?P<label>위도|경도)\s*[:：]\s*|(?P<axis>[NSEW])\s*)?(?P<value>[+-]?\d+(?:\.\d+)?)$",
    re.IGNORECASE,
)
_KOREAN_AXIS_SPACING_RE = re.compile(r"(위도|경도)\s*[:：]\s*")
_CARDINAL_AXIS_SPACING_RE = re.compile(r"(?<![A-Za-z])([NSEW])\s+(?=[+-]?\d)", re.IGNORECASE)
_KOREAN_AXIS = {"위도": "N", "경도": "E"}


def _in_korea(lon: float, lat: float) -> bool:
    return 124.0 <= lon <= 132.0 and 33.0 <= lat <= 43.0


def _validated(lon: float, lat: float) -> tuple[float, float] | None:
    """한국 범위 검증. 경도·위도가 뒤바뀐 것이면 바로잡고, 둘 다 아니면 ``None``."""

    if _in_korea(lon, lat):
        return (lon, lat)
    if _in_korea(lat, lon):
        return (lat, lon)
    return None


def parse_coordinates(text: Any) -> tuple[float, float] | None:
    """KCISA ``COORDINATES`` 텍스트를 ``(경도, 위도)``로 바꿉니다.

    2026-12-02 실측 형식(파일데이터 10종 전 행):

    - ``"N37.545904, E126.92094"`` — N/E 접두, 위도·경도 순(KCISA 공통 7종).
    - ``"35.86561079 , 128.6083915"``·``"37.54497283 126.9676467"`` — 평문 위도·경도 순(서점).
    - ``"위도:37.39860599, 경도:126.6432039"`` — 한글 축 라벨(아동서점 재등록본).

    Map ``parse_kcisa_coordinates``와 같은 변형도 받습니다: 전각 콜론(``위도：``), ``+`` 부호,
    한쪽만 축 표시. 축 표시가 있든 없든 결과는 한국 범위(경도 124~132, 위도 33~43)로 검증하고,
    경도·위도가 뒤바뀐 것(``N126.9, E37.5`` 같은 잘못된 축 표시 포함)은 범위로 감지해
    바로잡습니다. 형식이 다르거나 어느 쪽으로도 범위 밖이면 ``None``입니다.
    """

    raw = strip_or_none(text)
    if raw is None:
        return None
    normalized = _KOREAN_AXIS_SPACING_RE.sub(r"\1:", raw)
    normalized = _CARDINAL_AXIS_SPACING_RE.sub(r"\1", normalized)
    tokens = [token for token in re.split(r"[,\s]+", normalized) if token]
    if len(tokens) != 2:
        return None
    parsed: list[tuple[str | None, float]] = []
    for token in tokens:
        match = _COORD_TOKEN_RE.match(token)
        if match is None:
            return None
        label = match.group("label")
        raw_axis = match.group("axis")
        axis = _KOREAN_AXIS[label] if label else (raw_axis.upper() if raw_axis else None)
        value = float(match.group("value"))
        if axis == "S":
            axis, value = "N", -value
        elif axis == "W":
            axis, value = "E", -value
        parsed.append((axis, value))
    axes = [axis for axis, _ in parsed]
    if axes[0] is not None and axes[1] is not None:
        if set(axes) != {"N", "E"}:
            return None
        by_axis = dict(parsed)
        return _validated(by_axis["E"], by_axis["N"])
    # 평문(축 표시 없음 또는 한쪽만) — 실측 순서는 위도, 경도.
    return _validated(parsed[1][1], parsed[0][1])
