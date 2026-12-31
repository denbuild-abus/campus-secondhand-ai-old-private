package com.secondhand.service;

import com.secondhand.config.AppProperties;
import com.secondhand.entity.Product;
import com.fasterxml.jackson.databind.ObjectMapper;
import lombok.extern.slf4j.Slf4j;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;
import org.springframework.web.client.RestTemplate;

import java.util.LinkedHashMap;
import java.util.Map;

/**
 * 智能服务（Python FastAPI ai-service）HTTP 客户端。
 * 统一超时与降级：任何失败（超时、连接失败、非 2xx）返回 null，由调用方走本地降级逻辑。
 */
@Slf4j
@Component
public class AiServiceClient {

    private final AppProperties props;
    private final ObjectMapper mapper = new ObjectMapper();

    public AiServiceClient(AppProperties props) {
        this.props = props;
    }

    public boolean isEnabled() {
        return props.getAi().isEnabled() && props.getAi().getBaseUrl() != null && !props.getAi().getBaseUrl().isBlank();
    }

    private String baseUrl() {
        String u = props.getAi().getBaseUrl();
        return u.endsWith("/") ? u.substring(0, u.length() - 1) : u;
    }

    private RestTemplate template(long timeoutMs) {
        SimpleClientHttpRequestFactory f = new SimpleClientHttpRequestFactory();
        f.setConnectTimeout((int) Math.min(1500, timeoutMs));
        f.setReadTimeout((int) timeoutMs);
        return new RestTemplate(f);
    }

    @SuppressWarnings("unchecked")
    private Map<String, Object> request(HttpMethod method, String path, long timeoutMs, Object jsonBody,
                                        MultiValueMap<String, Object> form) {
        if (!isEnabled()) {
            return null;
        }
        String url = baseUrl() + path;
        try {
            HttpHeaders headers = new HttpHeaders();
            HttpEntity<?> entity;
            if (form != null) {
                headers.setContentType(MediaType.MULTIPART_FORM_DATA);
                entity = new HttpEntity<>(form, headers);
            } else if (jsonBody != null) {
                headers.setContentType(MediaType.APPLICATION_JSON);
                String json = jsonBody instanceof String s ? s : mapper.writeValueAsString(jsonBody);
                entity = new HttpEntity<>(json, headers);
            } else {
                entity = new HttpEntity<>(headers);
            }
            ResponseEntity<String> resp = template(timeoutMs).exchange(url, method, entity, String.class);
            if (!resp.getStatusCode().is2xxSuccessful() || resp.getBody() == null) {
                log.warn("ai-service {} {} -> HTTP {}", method, path, resp.getStatusCode().value());
                return null;
            }
            return mapper.readValue(resp.getBody(), Map.class);
        } catch (Exception e) {
            log.warn("ai-service {} {} unavailable: {}: {}", method, path, e.getClass().getSimpleName(),
                    e.getMessage() == null ? "" : e.getMessage().length() > 160 ? e.getMessage().substring(0, 160) : e.getMessage());
            return null;
        }
    }

    public Map<String, Object> health() {
        return request(HttpMethod.GET, "/internal/health", 2000, null, null);
    }

    // ------------------------------------------------------------------ 向量
    public boolean upsertVector(Product p, String categoryName) {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("product_id", p.getId());
        body.put("image_path_or_url", p.getCoverImageUrl() == null ? "" : p.getCoverImageUrl());
        body.put("title", p.getTitle() == null ? "" : p.getTitle());
        body.put("description", p.getDescription() == null ? "" : p.getDescription());
        body.put("category_id", p.getCategoryId());
        body.put("category_name", categoryName == null ? "" : categoryName);
        body.put("price", p.getPrice() == null ? 0 : p.getPrice().doubleValue());
        body.put("condition_level", p.getConditionLevel());
        body.put("status", p.getStatus());
        Map<String, Object> res = request(HttpMethod.POST, "/internal/vectors/upsert",
                props.getAi().getVectorTimeoutMs(), body, null);
        return res != null && Boolean.TRUE.equals(res.get("ok"));
    }

    public boolean deleteVector(Long productId) {
        Map<String, Object> res = request(HttpMethod.DELETE, "/internal/vectors/" + productId,
                props.getAi().getVectorTimeoutMs(), null, null);
        return res != null;
    }

    public boolean patchVectorMeta(Long productId, Map<String, Object> meta) {
        Map<String, Object> res = request(HttpMethod.POST, "/internal/vectors/patch-meta/" + productId,
                props.getAi().getVectorTimeoutMs(), meta, null);
        return res != null && Boolean.TRUE.equals(res.get("ok"));
    }

    // ------------------------------------------------------------------ 检索
    @SuppressWarnings("unchecked")
    public Map<String, Object> searchText(String query, int topK, Map<String, Object> filters) {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("query", query);
        body.put("top_k", topK);
        body.put("filters", filters);
        Map<String, Object> res = request(HttpMethod.POST, "/internal/search/text",
                props.getAi().getSearchTimeoutMs(), body, null);
        if (res == null || !(res.get("items") instanceof java.util.List)) {
            return null;
        }
        return res;
    }

    public Map<String, Object> searchImage(byte[] bytes, String filename, String contentType, int topK,
                                           Map<String, Object> filters) {
        MultiValueMap<String, Object> form = new LinkedMultiValueMap<>();
        ByteArrayResource resource = new ByteArrayResource(bytes) {
            @Override
            public String getFilename() {
                return filename == null || filename.isBlank() ? "query.jpg" : filename;
            }
        };
        HttpHeaders partHeaders = new HttpHeaders();
        if (contentType != null && !contentType.isBlank()) {
            partHeaders.setContentType(MediaType.parseMediaType(contentType));
        }
        form.add("file", new HttpEntity<>(resource, partHeaders));
        form.add("top_k", String.valueOf(topK));
        if (filters != null && !filters.isEmpty()) {
            try {
                form.add("filters", mapper.writeValueAsString(filters));
            } catch (Exception ignored) {
            }
        }
        Map<String, Object> res = request(HttpMethod.POST, "/internal/search/image",
                props.getAi().getImageTimeoutMs(), null, form);
        if (res == null || !(res.get("items") instanceof java.util.List)) {
            return null;
        }
        return res;
    }

    // ------------------------------------------------------------------ 文案
    public Map<String, Object> generateCopy(byte[] imageBytes, String filename, String contentType, String imageUrl,
                                            String style, String hint, String categoryHint, String conditionHint) {
        MultiValueMap<String, Object> form = new LinkedMultiValueMap<>();
        if (imageBytes != null) {
            ByteArrayResource resource = new ByteArrayResource(imageBytes) {
                @Override
                public String getFilename() {
                    return filename == null || filename.isBlank() ? "image.jpg" : filename;
                }
            };
            HttpHeaders partHeaders = new HttpHeaders();
            if (contentType != null && !contentType.isBlank()) {
                partHeaders.setContentType(MediaType.parseMediaType(contentType));
            }
            form.add("file", new HttpEntity<>(resource, partHeaders));
        } else if (imageUrl != null && !imageUrl.isBlank()) {
            form.add("image_url", imageUrl);
        } else {
            return null;
        }
        form.add("style", style == null || style.isBlank() ? "简洁" : style);
        form.add("hint", hint == null ? "" : hint);
        if (categoryHint != null && !categoryHint.isBlank()) {
            form.add("category_hint", categoryHint);
        }
        if (conditionHint != null && !conditionHint.isBlank()) {
            form.add("condition_hint", conditionHint);
        }
        Map<String, Object> res = request(HttpMethod.POST, "/internal/ai/generate-copy",
                props.getAi().getCopyTimeoutMs(), null, form);
        if (res == null || !res.containsKey("title")) {
            return null;
        }
        return res;
    }

    // ------------------------------------------------------------------ 推荐
    @SuppressWarnings("unchecked")
    public Map<String, Object> recommend(Map<String, Object> payload) {
        Map<String, Object> res = request(HttpMethod.POST, "/internal/recommendations",
                props.getAi().getRecommendTimeoutMs(), payload, null);
        if (res == null || !(res.get("items") instanceof java.util.List)) {
            return null;
        }
        return res;
    }
}