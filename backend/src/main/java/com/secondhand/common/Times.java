package com.secondhand.common;

import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;

/** 时间工具：数据库统一存 UTC 朴素时间，接口输出带 Z 的 ISO8601。 */
public final class Times {

    private static final DateTimeFormatter ISO_Z = DateTimeFormatter.ofPattern("yyyy-MM-dd'T'HH:mm:ss'Z'");

    private Times() {
    }

    public static LocalDateTime nowUtc() {
        return LocalDateTime.now(ZoneOffset.UTC).withNano(0);
    }

    public static String iso(LocalDateTime dt) {
        if (dt == null) {
            return null;
        }
        return dt.withNano(0).format(ISO_Z);
    }

    /** 解析 ISO8601（带 Z 或偏移量）为 UTC 朴素时间，解析失败返回 null。 */
    public static LocalDateTime parseIso(String value) {
        if (value == null || value.isBlank()) {
            return null;
        }
        try {
            return LocalDateTime.ofInstant(Instant.parse(value.trim()), ZoneOffset.UTC).withNano(0);
        } catch (Exception ignored) {
            try {
                return LocalDateTime.parse(value.trim().replace(" ", "T")).withNano(0);
            } catch (Exception e2) {
                return null;
            }
        }
    }
}