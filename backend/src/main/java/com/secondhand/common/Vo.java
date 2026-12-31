package com.secondhand.common;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.secondhand.entity.Category;
import com.secondhand.entity.Message;
import com.secondhand.entity.Product;
import com.secondhand.entity.User;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** 实体 → 接口字典（camelCase，与前端 TypeScript 类型严格对齐）。 */
public final class Vo {

    private static final ObjectMapper MAPPER = new ObjectMapper();

    private Vo() {
    }

    public static Map<String, Object> userVo(User u) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("id", u.getId());
        m.put("username", u.getUsername());
        m.put("nickname", u.getNickname());
        m.put("avatarUrl", u.getAvatarUrl() == null ? "" : u.getAvatarUrl());
        m.put("phone", u.getPhone() == null ? "" : u.getPhone());
        m.put("role", u.getRole());
        m.put("status", u.getStatus());
        m.put("createdAt", Times.iso(u.getCreatedAt()));
        return m;
    }

    public static Map<String, Object> userBrief(User u) {
        if (u == null) {
            return null;
        }
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("id", u.getId());
        m.put("username", u.getUsername());
        m.put("nickname", u.getNickname());
        m.put("avatarUrl", u.getAvatarUrl() == null ? "" : u.getAvatarUrl());
        return m;
    }

    public static Map<String, Object> categoryVo(Category c) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("id", c.getId());
        m.put("name", c.getName());
        m.put("sortOrder", c.getSortOrder());
        return m;
    }

    public static List<String> parseImageUrls(String json) {
        if (json == null || json.isBlank()) {
            return new ArrayList<>();
        }
        try {
            List<String> list = MAPPER.readValue(json, new TypeReference<List<String>>() {
            });
            return list == null ? new ArrayList<>() : list;
        } catch (Exception e) {
            return new ArrayList<>();
        }
    }

    public static String toJson(Object obj) {
        try {
            return MAPPER.writeValueAsString(obj);
        } catch (Exception e) {
            return "[]";
        }
    }

    public static Map<String, Object> productVo(Product p, String categoryName, User seller,
                                                Boolean favorited, Boolean isOwner) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("id", p.getId());
        m.put("sellerId", p.getSellerId());
        m.put("categoryId", p.getCategoryId());
        m.put("categoryName", categoryName == null ? "" : categoryName);
        m.put("title", p.getTitle());
        m.put("description", p.getDescription() == null ? "" : p.getDescription());
        m.put("price", p.getPrice() == null ? BigDecimal.ZERO : p.getPrice());
        m.put("conditionLevel", p.getConditionLevel());
        m.put("brand", p.getBrand() == null ? "" : p.getBrand());
        m.put("coverImageUrl", p.getCoverImageUrl() == null ? "" : p.getCoverImageUrl());
        m.put("imageUrls", parseImageUrls(p.getImageUrls()));
        m.put("status", p.getStatus());
        m.put("viewCount", p.getViewCount() == null ? 0 : p.getViewCount());
        m.put("favoriteCount", p.getFavoriteCount() == null ? 0 : p.getFavoriteCount());
        m.put("messageCount", p.getMessageCount() == null ? 0 : p.getMessageCount());
        m.put("vectorSynced", p.getVectorSynced() != null && p.getVectorSynced() == 1);
        m.put("createdAt", Times.iso(p.getCreatedAt()));
        m.put("updatedAt", Times.iso(p.getUpdatedAt()));
        if (p.getAiGeneratedTitle() != null) {
            m.put("aiGeneratedTitle", p.getAiGeneratedTitle());
        }
        if (p.getAiGeneratedDescription() != null) {
            m.put("aiGeneratedDescription", p.getAiGeneratedDescription());
        }
        if (seller != null) {
            m.put("seller", userBrief(seller));
        }
        if (favorited != null) {
            m.put("favorited", favorited);
        }
        if (isOwner != null) {
            m.put("isOwner", isOwner);
        }
        return m;
    }

    public static Map<String, Object> messageVo(Message msg, Map<Long, String> names, Map<Long, Message> parents) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("id", msg.getId());
        m.put("productId", msg.getProductId());
        m.put("senderId", msg.getSenderId());
        m.put("senderNickname", names.getOrDefault(msg.getSenderId(), "用户"));
        m.put("receiverId", msg.getReceiverId());
        m.put("receiverNickname", names.getOrDefault(msg.getReceiverId(), "用户"));
        m.put("parentId", msg.getParentId());
        String replyTo = null;
        if (msg.getParentId() != null && parents != null) {
            Message parent = parents.get(msg.getParentId());
            if (parent != null) {
                replyTo = names.getOrDefault(parent.getSenderId(), "用户");
            }
        }
        m.put("replyToNickname", replyTo);
        m.put("content", msg.getContent());
        m.put("isRead", msg.getIsRead() != null && msg.getIsRead() == 1);
        m.put("createdAt", Times.iso(msg.getCreatedAt()));
        return m;
    }
}