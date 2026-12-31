package com.secondhand.service;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.secondhand.common.Times;
import com.secondhand.entity.Product;
import com.secondhand.entity.UserBehavior;
import com.secondhand.mapper.ProductMapper;
import com.secondhand.mapper.UserBehaviorMapper;
import org.springframework.stereotype.Service;

import java.time.Duration;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

/**
 * 智能推荐：组装候选商品与用户行为历史调用 Python 多路召回 + 加权排序服务；
 * 超时/不可用时走本地降级（同分类或热门/最新在售商品，degraded=true）。
 */
@Service
public class RecommendService {

    private static final int HISTORY_LIMIT = 30;

    private final AiServiceClient aiClient;
    private final ProductMapper productMapper;
    private final UserBehaviorMapper behaviorMapper;
    private final ProductService productService;

    public RecommendService(AiServiceClient aiClient, ProductMapper productMapper,
                            UserBehaviorMapper behaviorMapper, ProductService productService) {
        this.aiClient = aiClient;
        this.productMapper = productMapper;
        this.behaviorMapper = behaviorMapper;
        this.productService = productService;
    }

    public Map<String, Object> recommend(String scene, Long productId, Long categoryId, String keyword,
                                         String sessionId, Integer pageNum, Integer sizeNum,
                                         String excludeProductIds, Long viewerId) {
        String sc = scene == null || scene.isBlank() ? "home" : scene.trim().toLowerCase();
        int page = Math.max(1, pageNum == null ? 1 : pageNum);
        int size = Math.min(50, Math.max(1, sizeNum == null ? 8 : sizeNum));
        int limit = Math.min(50, page * size);

        Set<Long> excludeIds = new HashSet<>();
        if (excludeProductIds != null && !excludeProductIds.isBlank()) {
            for (String s : excludeProductIds.split(",")) {
                try {
                    excludeIds.add(Long.parseLong(s.trim()));
                } catch (NumberFormatException ignored) {
                }
            }
        }
        if (productId != null) {
            excludeIds.add(productId);
        }

        // 候选池：全部在售商品（排除自己的商品、排除指定商品）
        LambdaQueryWrapper<Product> w = new LambdaQueryWrapper<Product>().eq(Product::getStatus, "ON_SALE");
        if (viewerId != null) {
            w.ne(Product::getSellerId, viewerId);
        }
        if (!excludeIds.isEmpty()) {
            w.notIn(Product::getId, excludeIds);
        }
        w.orderByDesc(Product::getCreatedAt).last("LIMIT 500");
        List<Product> candidates = productMapper.selectList(w);

        Map<Long, Product> byId = new HashMap<>();
        for (Product p : candidates) {
            byId.put(p.getId(), p);
        }

        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("scene", sc);
        payload.put("user_id", viewerId);
        payload.put("product_id", productId);
        payload.put("category_id", categoryId);
        payload.put("keyword", keyword);
        payload.put("user_history", history(viewerId, sessionId));
        payload.put("candidate_products", candidateDicts(candidates));
        payload.put("exclude_ids", new ArrayList<>(excludeIds));
        payload.put("limit", limit);

        Map<String, Object> aiRes = aiClient.recommend(payload);
        if (aiRes != null && aiRes.get("items") instanceof List<?> rawItems) {
            List<Map<String, Object>> items = new ArrayList<>();
            for (Object o : rawItems) {
                if (!(o instanceof Map<?, ?> it)) {
                    continue;
                }
                Long pid = it.get("product_id") instanceof Number n ? n.longValue() : null;
                Product p = pid == null ? null : byId.get(pid);
                if (p == null) {
                    continue;
                }
                Map<String, Object> item = new LinkedHashMap<>();
                item.put("product", productService.assembleOne(p, viewerId, null, null));
                item.put("score", it.get("score"));
                item.put("reason", it.get("reason"));
                item.put("source", it.get("source"));
                items.add(item);
            }
            Map<String, Object> result = new LinkedHashMap<>();
            result.put("requestId", aiRes.get("request_id"));
            result.put("degraded", Boolean.TRUE.equals(aiRes.get("degraded")));
            result.put("items", slice(items, page, size));
            return result;
        }
        return fallback(sc, viewerId, productId, categoryId, keyword, excludeIds, page, size, limit);
    }

    private List<Map<String, Object>> history(Long viewerId, String sessionId) {
        List<UserBehavior> rows = null;
        if (viewerId != null) {
            rows = behaviorMapper.selectList(new LambdaQueryWrapper<UserBehavior>()
                    .eq(UserBehavior::getUserId, viewerId)
                    .in(UserBehavior::getEventType, List.of("VIEW", "CLICK", "FAVORITE", "MESSAGE", "SEARCH"))
                    .orderByDesc(UserBehavior::getEventTime).orderByDesc(UserBehavior::getId)
                    .last("LIMIT " + HISTORY_LIMIT));
        } else if (sessionId != null && !sessionId.isBlank() && !"anonymous".equals(sessionId)) {
            rows = behaviorMapper.selectList(new LambdaQueryWrapper<UserBehavior>()
                    .eq(UserBehavior::getSessionId, sessionId)
                    .in(UserBehavior::getEventType, List.of("VIEW", "CLICK", "FAVORITE", "MESSAGE", "SEARCH"))
                    .orderByDesc(UserBehavior::getEventTime).orderByDesc(UserBehavior::getId)
                    .last("LIMIT " + HISTORY_LIMIT));
        }
        List<Map<String, Object>> list = new ArrayList<>();
        if (rows == null) {
            return list;
        }
        LocalDateTime now = Times.nowUtc();
        for (UserBehavior b : rows) {
            Map<String, Object> h = new LinkedHashMap<>();
            h.put("product_id", b.getProductId());
            h.put("event_type", b.getEventType());
            double hours = 0.0;
            if (b.getEventTime() != null) {
                hours = Math.max(0.0, Duration.between(b.getEventTime(), now).toMinutes() / 60.0);
            }
            h.put("hours_ago", Math.round(hours * 100.0) / 100.0);
            list.add(h);
        }
        return list;
    }

    private List<Map<String, Object>> candidateDicts(List<Product> candidates) {
        Map<Long, String> cats = productService.categoryNames();
        List<Map<String, Object>> list = new ArrayList<>();
        for (Product p : candidates) {
            Map<String, Object> c = new LinkedHashMap<>();
            c.put("id", p.getId());
            c.put("seller_id", p.getSellerId());
            c.put("category_id", p.getCategoryId());
            c.put("category_name", cats.getOrDefault(p.getCategoryId(), ""));
            c.put("title", p.getTitle());
            c.put("description", p.getDescription() == null ? "" : p.getDescription());
            c.put("price", p.getPrice() == null ? 0.0 : p.getPrice().doubleValue());
            c.put("condition_level", p.getConditionLevel());
            c.put("status", p.getStatus());
            c.put("view_count", p.getViewCount() == null ? 0 : p.getViewCount());
            c.put("favorite_count", p.getFavoriteCount() == null ? 0 : p.getFavoriteCount());
            c.put("message_count", p.getMessageCount() == null ? 0 : p.getMessageCount());
            c.put("created_at", Times.iso(p.getCreatedAt()));
            list.add(c);
        }
        return list;
    }

    private static <T> List<T> slice(List<T> list, int page, int size) {
        int from = Math.min((page - 1) * size, list.size());
        int to = Math.min(from + size, list.size());
        return new ArrayList<>(list.subList(from, to));
    }

    // ------------------------------------------------------------------ 本地降级推荐
    private Map<String, Object> fallback(String scene, Long viewerId, Long productId, Long categoryId,
                                         String keyword, Set<Long> excludeIds, int page, int size, int limit) {
        LambdaQueryWrapper<Product> w = new LambdaQueryWrapper<Product>().eq(Product::getStatus, "ON_SALE");
        if (viewerId != null) {
            w.ne(Product::getSellerId, viewerId);
        }
        if (!excludeIds.isEmpty()) {
            w.notIn(Product::getId, excludeIds);
        }
        w.orderByDesc(Product::getCreatedAt).last("LIMIT 500");
        List<Product> rows = productMapper.selectList(w);

        Long targetCat = categoryId;
        if (targetCat == null && productId != null) {
            Product cur = productMapper.selectById(productId);
            if (cur != null) {
                targetCat = cur.getCategoryId();
            }
        }
        String kw = keyword == null ? "" : keyword.trim().toLowerCase();
        LocalDateTime now = Times.nowUtc();

        record Scored(Product p, double score, String reason, String source) {
        }
        List<Scored> scored = new ArrayList<>();
        for (Product p : rows) {
            double heat = (p.getViewCount() == null ? 0 : p.getViewCount())
                    + 3.0 * (p.getFavoriteCount() == null ? 0 : p.getFavoriteCount())
                    + 4.0 * (p.getMessageCount() == null ? 0 : p.getMessageCount());
            double ageDays = p.getCreatedAt() == null ? 0.0
                    : Math.max(0.0, Duration.between(p.getCreatedAt(), now).toMinutes() / 1440.0);
            double fresh = Math.pow(0.5, ageDays / 10.0);
            double base = 0.12 * Math.min(heat / 30.0, 1.0) + 0.08 * fresh;
            String title = p.getTitle() == null ? "" : p.getTitle().toLowerCase();
            String desc = p.getDescription() == null ? "" : p.getDescription().toLowerCase();
            boolean kwHit = !kw.isEmpty() && (title.contains(kw) || desc.contains(kw));
            if (("detail".equals(scene) || "category".equals(scene)) && targetCat != null && targetCat.equals(p.getCategoryId())) {
                scored.add(new Scored(p, base + 0.14, "同分类热门", "category"));
            } else if ("search".equals(scene) && kwHit) {
                scored.add(new Scored(p, base + 0.38, "相似商品", "vector"));
            } else if ("home".equals(scene) && kwHit) {
                scored.add(new Scored(p, base + 0.20, "相似商品", "vector"));
            } else {
                scored.add(new Scored(p, base, heat > 0 ? "热门推荐" : "最新发布", heat > 0 ? "hot" : "latest"));
            }
        }
        scored.sort(Comparator.comparingDouble(Scored::score).reversed()
                .thenComparing((a, b) -> Long.compare(b.p().getId() == null ? 0 : b.p().getId(), a.p().getId() == null ? 0 : a.p().getId())));
        List<Scored> chosen = new ArrayList<>();
        Map<Long, Integer> sellerCount = new HashMap<>();
        for (Scored s : scored) {
            if (chosen.size() >= limit) {
                break;
            }
            int cnt = sellerCount.getOrDefault(s.p().getSellerId(), 0);
            if (cnt >= 2) {
                continue;
            }
            sellerCount.put(s.p().getSellerId(), cnt + 1);
            chosen.add(s);
        }
        List<Map<String, Object>> items = new ArrayList<>();
        for (Scored s : chosen) {
            Map<String, Object> item = new LinkedHashMap<>();
            item.put("product", productService.assembleOne(s.p(), viewerId, null, null));
            item.put("score", Math.round(s.score() * 1_000_000d) / 1_000_000d);
            item.put("reason", s.reason());
            item.put("source", s.source());
            items.add(item);
        }
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("requestId", "fb" + UUID.randomUUID().toString().replace("-", "").substring(0, 14));
        result.put("degraded", true);
        result.put("items", slice(items, page, size));
        return result;
    }
}