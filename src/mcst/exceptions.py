"""mcst 예외 계층입니다."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


class McstError(Exception):
    """모든 mcst 오류의 기본 예외입니다."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        result_code: str | None = None,
        endpoint: str | None = None,
        failure_kind: str | None = None,
        response: Any | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.result_code = result_code
        self.endpoint = endpoint
        self.failure_kind = failure_kind
        self.response = response


class McstAuthError(McstError):
    """인증 또는 활용 신청 실패입니다."""


class McstRequestError(McstError):
    """잘못된 요청 또는 클라이언트 쪽 HTTP 오류입니다."""


class McstNetworkError(McstError):
    """DNS, 연결 실패, 타임아웃 같은 네트워크 계층 오류입니다."""


class McstNoDataError(McstError):
    """상위 서비스가 데이터 없음 응답을 반환했습니다."""


class McstRateLimitError(McstError):
    """할당량 또는 호출 제한 오류입니다."""


class McstServerError(McstError):
    """상위 서버 오류입니다."""


class McstParseError(McstError):
    """응답 파싱 오류입니다."""


class McstSchemaDriftError(McstParseError):
    """원천 형식이 바뀌어 선언한 필드의 열(키)이 응답 전체에서 사라졌습니다.

    값은 담지 않습니다. ``missing_fields``는 "필드 → 찾았던 원천 열 이름 alias",
    ``unknown_keys``는 응답에서 처음 보는 열 이름(최대 몇 개)입니다. ``unverified_fields``는
    ``missing_fields`` 중 실응답으로 확인하지 못한 필드입니다(메시지에 ``[미검증]``). 미검증
    필드만 사라졌으면 이 예외 대신 :class:`McstSchemaDriftWarning` 경고만 냅니다. 같은 응답을
    다시 받아도 같으므로 재시도 근거가 아닙니다(``retryable``은 늘 ``False``).
    """

    retryable = False

    def __init__(
        self,
        *,
        slug: str,
        missing_fields: Mapping[str, tuple[str, ...]],
        unknown_keys: tuple[str, ...] = (),
        unknown_key_count: int | None = None,
        endpoint: str | None = None,
        result_code: str = "SCHEMA_DRIFT",
        row_count: int | None = None,
        unverified_fields: tuple[str, ...] = (),
        detail: str | None = None,
    ) -> None:
        missing_text = ", ".join(
            f"{field}({'|'.join(aliases)})" + ("[미검증]" if field in unverified_fields else "")
            for field, aliases in missing_fields.items()
        )
        if unknown_key_count is not None:
            # 선언한 필드가 하나도 없으면 헤더 없는 파일일 수 있다 — 첫 데이터 행이 열 이름
            # 자리에 들어오므로 이름(=값)을 싣지 않고 개수만 싣는다.
            unknown_text = (
                f"{unknown_key_count}개(모든 필드가 없어 이름 생략 — 헤더 없는 파일일 수 있음)"
            )
        else:
            unknown_text = ", ".join(unknown_keys) if unknown_keys else "없음"
        scope = f"{row_count}개 행 모두에" if row_count is not None else "헤더에"
        body = (
            f"{detail}; 기대 필드: {missing_text}"
            if detail is not None
            else f"{scope} 없는 필드: {missing_text}; 처음 보는 열: {unknown_text}"
        )
        super().__init__(
            f"{slug}: 원천 형식 변경 감지 — {body}",
            result_code=result_code,
            endpoint=endpoint or slug,
            failure_kind="parse",
        )
        self.slug = slug
        self.missing_fields = dict(missing_fields)
        self.unknown_keys = tuple(unknown_keys)
        self.unknown_key_count = (
            unknown_key_count if unknown_key_count is not None else len(self.unknown_keys)
        )
        self.row_count = row_count
        self.unverified_fields = tuple(unverified_fields)


class McstSchemaDriftWarning(UserWarning):
    """형식 변경을 예외 대신 알릴 때의 경고(``schema_drift="warn"`` 또는 미검증 필드만 사라짐)."""
