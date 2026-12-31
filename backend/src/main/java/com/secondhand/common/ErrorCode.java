package com.secondhand.common;

/** 业务错误码（与规格书一致）。 */
public final class ErrorCode {

    public static final int OK = 0;
    public static final int PARAM_ERROR = 40001;
    public static final int UNAUTHORIZED = 40101;
    public static final int FORBIDDEN = 40301;
    public static final int NOT_FOUND = 40401;
    public static final int INTERNAL_ERROR = 50001;

    private ErrorCode() {
    }
}