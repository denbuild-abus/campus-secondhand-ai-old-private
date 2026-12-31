package com.secondhand.service;

import com.secondhand.common.AuthContext;
import com.secondhand.common.BusinessException;
import com.secondhand.common.Times;
import com.secondhand.entity.UserBehavior;
import com.secondhand.mapper.UserBehaviorMapper;
import com.fasterxml.jackson.databind.JsonNode;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;

import java.time.LocalDateTime;
import java.util.Set;

/** 用户行为埋点上报与查询。 */
@Slf4j
@Service
public class BehaviorService {

    public static final Set<String> EVENT_TYPES = Set.of(
            "EXPOSE", "CLICK", "VIEW", "SEARCH", "FAVORITE", "UNFAVORITE", "MESSAGE", "PUBLISH");
    private static final Set<String> SOURCE_PAGES = Set.of("home", "detail", "search", "category", "profile");

    private final UserBehaviorMapper behaviorMapper;

    public BehaviorService(UserBehaviorMapper behaviorMapper) {
        this.behaviorMapper = behaviorMapper;
    }

    /** 内部记录一条行为（userId 可为空，例如未登录浏览）。 */
    public void record(Long userId, String sessionId, Long productId, String eventType, String sourcePage) {
        UserBehavior b = new UserBehavior();
        b.setUserId(userId);
        b.setSessionId(sessionId == null || sessionId.isBlank() ? "anonymous" : sessionId);
        b.setProductId(productId);
        b.setEventType(eventType);
        b.setSourcePage(sourcePage == null || sourcePage.isBlank() ? "home" : sourcePage);
        b.setEventTime(Times.nowUtc());
        behaviorMapper.insert(b);
    }

    /** POST /api/behaviors：支持单条对象或数组批量上报。 */
    public int ingest(JsonNode body) {
        if (body == null || body.isNull()) {
            throw BusinessException.param("请求体不能为空");
        }
        int accepted = 0;
        if (body.isArray()) {
            for (JsonNode node : body) {
                if (saveOne(node)) {
                    accepted++;
                }
            }
        } else if (body.isObject()) {
            if (saveOne(body)) {
                accepted++;
            }
        } else {
            throw BusinessException.param("请求体格式不正确");
        }
        return accepted;
    }

    private boolean saveOne(JsonNode node) {
        if (node == null || !node.isObject()) {
            return false;
        }
        String eventType = text(node, "eventType");
        if (eventType == null) {
            eventType = text(node, "event_type");
        }
        if (eventType == null || !EVENT_TYPES.contains(eventType.toUpperCase())) {
            throw BusinessException.param("事件类型不合法");
        }
        UserBehavior b = new UserBehavior();
        b.setUserId(AuthContext.getUserId());
        String sessionId = text(node, "sessionId");
        b.setSessionId(sessionId == null || sessionId.isBlank() ? "anonymous" : sessionId);
        b.setProductId(longVal(node, "productId", "product_id"));
        b.setEventType(eventType.toUpperCase());
        String sourcePage = text(node, "sourcePage");
        b.setSourcePage(sourcePage != null && SOURCE_PAGES.contains(sourcePage) ? sourcePage : "home");
        b.setSearchKeyword(truncate(text(node, "searchKeyword"), 100));
        b.setRequestId(truncate(text(node, "requestId"), 64));
        Long duration = longVal(node, "durationMs", "duration_ms");
        b.setDurationMs(duration == null ? null : (int) Math.min(duration, Integer.MAX_VALUE));
        LocalDateTime t = Times.parseIso(text(node, "eventTime"));
        b.setEventTime(t == null ? Times.nowUtc() : t);
        behaviorMapper.insert(b);
        return true;
    }

    private static String text(JsonNode node, String field) {
        JsonNode v = node.get(field);
        return v == null || v.isNull() ? null : v.asText();
    }

    private static Long longVal(JsonNode node, String camel, String snake) {
        JsonNode v = node.get(camel);
        if (v == null || v.isNull()) {
            v = node.get(snake);
        }
        if (v == null || v.isNull()) {
            return null;
        }
        if (v.isNumber()) {
            return v.asLong();
        }
        try {
            return Long.parseLong(v.asText().trim());
        } catch (Exception e) {
            return null;
        }
    }

    private static String truncate(String s, int max) {
        if (s == null) {
            return null;
        }
        return s.length() <= max ? s : s.substring(0, max);
    }
}