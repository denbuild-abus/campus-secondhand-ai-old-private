package com.secondhand.service;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.secondhand.common.BusinessException;
import com.secondhand.common.Vo;
import com.secondhand.entity.Product;
import com.secondhand.entity.User;
import com.secondhand.mapper.ProductMapper;
import org.springframework.stereotype.Service;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

/** 跨模态检索：调用 Python 智能服务，异常时文字检索降级为 MySQL LIKE，以图搜图返回友好提示。 */
@Service
public class SearchService {

    private final AiServiceClient aiClient;
    private final ProductMapper productMapper;
    private final ProductService productService;

    public SearchService(AiServiceClient aiClient, ProductMapper productMapper, ProductService productService) {
        this.aiClient = aiClient;
        this.productMapper = productMapper;
        this.productService = productService;
    }

    private static int clampTopK(Integer topK) {
        if (topK == null) {
            return 20;
        }
        return Math.max(1, Math.min(50, topK));
    }

    private static Map<String, Object> buildFilters(Long categoryId, BigDecimal minPrice, BigDecimal maxPrice, String conditionLevel) {
        Map<String, Object> filters = new LinkedHashMap<>();
        if (categoryId != null) {
            filters.put("category_id", categoryId);
        }
        if (minPrice != null) {
            filters.put("min_price", minPrice.doubleValue());
        }
        if (maxPrice != null) {
            filters.put("max_price", maxPrice.doubleValue());
        }
        if (conditionLevel != null && !conditionLevel.isBlank()) {
            filters.put("condition_levels", List.of(conditionLevel.trim()));
        }
        return filters;
    }

    /** 按向量检索返回的 (product_id, score) 顺序回查 MySQL 商品详情。 */
    @SuppressWarnings("unchecked")
    private Map<String, Object> mapHits(List<Map<String, Object>> hits, Long viewerId) {
        List<Long> ids = new ArrayList<>();
        Map<Long, Double> scoreMap = new HashMap<>();
        for (Map<String, Object> h : hits) {
            Object pid = h.get("product_id");
            if (pid == null) {
                continue;
            }
            long id = ((Number) pid).longValue();
            ids.add(id);
            Object sc = h.get("score");
            scoreMap.put(id, sc instanceof Number n ? n.doubleValue() : 0.0);
        }
        List<Product> ordered = new ArrayList<>();
        if (!ids.isEmpty()) {
            Map<Long, Product> byId = new HashMap<>();
            for (Product p : productMapper.selectBatchIds(ids)) {
                byId.put(p.getId(), p);
            }
            for (Long id : ids) {
                Product p = byId.get(id);
                if (p != null && "ON_SALE".equals(p.getStatus())) {
                    ordered.add(p);
                }
            }
        }
        List<Map<String, Object>> vos = productService.assemble(ordered, viewerId);
        List<Map<String, Object>> items = new ArrayList<>();
        for (int i = 0; i < ordered.size(); i++) {
            Map<String, Object> vo = new LinkedHashMap<>(vos.get(i));
            vo.put("similarity", scoreMap.getOrDefault(ordered.get(i).getId(), 0.0));
            items.add(vo);
        }
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("items", items);
        return result;
    }

    public Map<String, Object> searchText(String q, Long categoryId, BigDecimal minPrice, BigDecimal maxPrice,
                                          String conditionLevel, Integer topK, Long viewerId) {
        if (q == null || q.isBlank()) {
            throw BusinessException.param("搜索关键词不能为空");
        }
        String query = q.trim();
        int k = clampTopK(topK);
        Map<String, Object> filters = buildFilters(categoryId, minPrice, maxPrice, conditionLevel);
        Map<String, Object> aiRes = aiClient.searchText(query, k, filters);
        if (aiRes != null && aiRes.get("items") instanceof List<?> raw) {
            @SuppressWarnings("unchecked")
            List<Map<String, Object>> hits = (List<Map<String, Object>>) raw;
            Map<String, Object> result = mapHits(hits, viewerId);
            result.put("degraded", false);
            return result;
        }
        // ---------- 降级：MySQL 关键词匹配 ----------
        LambdaQueryWrapper<Product> w = new LambdaQueryWrapper<Product>().eq(Product::getStatus, "ON_SALE");
        w.and(x -> x.like(Product::getTitle, query).or().like(Product::getDescription, query).or().like(Product::getBrand, query));
        if (categoryId != null) {
            w.eq(Product::getCategoryId, categoryId);
        }
        if (minPrice != null) {
            w.ge(Product::getPrice, minPrice);
        }
        if (maxPrice != null) {
            w.le(Product::getPrice, maxPrice);
        }
        if (conditionLevel != null && !conditionLevel.isBlank()) {
            w.eq(Product::getConditionLevel, conditionLevel.trim());
        }
        w.orderByDesc(Product::getViewCount).orderByDesc(Product::getId).last("LIMIT " + k);
        List<Product> rows = productMapper.selectList(w);
        List<Map<String, Object>> items = new ArrayList<>();
        for (Map<String, Object> vo : productService.assemble(rows, viewerId)) {
            vo.put("similarity", null);
            items.add(vo);
        }
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("items", items);
        result.put("degraded", true);
        result.put("hint", "智能检索服务暂不可用，已切换为关键词匹配结果");
        return result;
    }

    public Map<String, Object> searchImage(byte[] bytes, String filename, String contentType, Long categoryId,
                                           BigDecimal minPrice, BigDecimal maxPrice, String conditionLevel,
                                           Integer topK, Long viewerId) {
        if (bytes == null || bytes.length == 0) {
            throw BusinessException.param("请上传要搜索的图片");
        }
        int k = clampTopK(topK);
        Map<String, Object> filters = buildFilters(categoryId, minPrice, maxPrice, conditionLevel);
        Map<String, Object> aiRes = aiClient.searchImage(bytes, filename, contentType, k, filters);
        if (aiRes == null || !(aiRes.get("items") instanceof List<?>)) {
            Map<String, Object> result = new LinkedHashMap<>();
            result.put("items", new ArrayList<>());
            result.put("degraded", true);
            result.put("hint", "以图搜图服务暂不可用，请稍后重试或改用关键词搜索");
            return result;
        }
        @SuppressWarnings("unchecked")
        List<Map<String, Object>> hits = (List<Map<String, Object>>) aiRes.get("items");
        Map<String, Object> result = mapHits(hits, viewerId);
        result.put("degraded", false);
        return result;
    }
}