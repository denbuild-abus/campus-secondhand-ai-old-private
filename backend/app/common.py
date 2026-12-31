"""统一响应格式、错误码与异常。"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi.responses import JSONResponse

# 错误码（与规格书一致）
PARAM_ERROR = 40001
UNAUTHORIZED = 40101
FORBIDDEN = 40301
NOT_FOUND = 40401
INTERNAL_ERROR = 50001


class ApiError(Exception):
    """业务异常：统一返回 HTTP 200 + {code, message, data: null}。"""

    def __init__(self, code: int = PARAM_ERROR, message: str = "请求失败"):
        super().__init__(message)
        self.code = code
        self.message = message


def ok(data: Any = None, message: str = "ok") -> dict[str, Any]:
    return {"code": 0, "message": message, "data": data}


def fail(code: int, message: str, data: Any = None) -> dict[str, Any]:
    return {"code": code, "message": message, "data": data}


def api_response(data: Any) -> JSONResponse:
    return JSONResponse(content=ok(data))


def iso(dt: datetime | None) -> str | None:
    """DB 中为 UTC 朴素时间；输出带 Z 后缀的 ISO8601 字符串，前端按本地时区展示。"""
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return dt.replace(microsecond=0).isoformat().replace("+00:00", "Z")


def parse_iso_to_utc(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        s = value.strip().replace("Z", "+00:00")
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    except Exception:
        return None
