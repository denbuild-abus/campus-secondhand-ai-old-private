package com.secondhand.service;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.core.conditions.update.LambdaUpdateWrapper;
import com.secondhand.common.BusinessException;
import com.secondhand.common.Times;
import com.secondhand.common.Vo;
import com.secondhand.dto.MessageRequest;
import com.secondhand.entity.Message;
import com.secondhand.entity.Product;
import com.secondhand.entity.User;
import com.secondhand.mapper.MessageMapper;
import com.secondhand.mapper.ProductMapper;
import com.secondhand.mapper.UserMapper;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

@Service
public class MessageService {

    private final MessageMapper messageMapper;
    private final ProductMapper productMapper;
    private final UserMapper userMapper;
    private final BehaviorService behaviorService;

    public MessageService(MessageMapper messageMapper, ProductMapper productMapper, UserMapper userMapper,
                          BehaviorService behaviorService) {
        this.messageMapper = messageMapper;
        this.productMapper = productMapper;
        this.userMapper = userMapper;
        this.behaviorService = behaviorService;
    }

    private Map<Long, String> nicknames(Set<Long> ids) {
        Map<Long, String> map = new HashMap<>();
        if (ids == null || ids.isEmpty()) {
            return map;
        }
        for (User u : userMapper.selectBatchIds(ids)) {
            map.put(u.getId(), u.getNickname() == null || u.getNickname().isBlank() ? u.getUsername() : u.getNickname());
        }
        return map;
    }

    public List<Map<String, Object>> listByProduct(Long productId) {
        Product p = productMapper.selectById(productId);
        if (p == null || "DELETED".equals(p.getStatus())) {
            throw BusinessException.notFound("商品不存在");
        }
        List<Message> rows = messageMapper.selectList(new LambdaQueryWrapper<Message>()
                .eq(Message::getProductId, productId)
                .orderByAsc(Message::getCreatedAt).orderByAsc(Message::getId));
        Set<Long> userIds = new LinkedHashSet<>();
        Map<Long, Message> parents = new HashMap<>();
        for (Message m : rows) {
            userIds.add(m.getSenderId());
            userIds.add(m.getReceiverId());
            parents.put(m.getId(), m);
        }
        Map<Long, String> names = nicknames(userIds);
        List<Map<String, Object>> result = new ArrayList<>();
        for (Message m : rows) {
            result.add(Vo.messageVo(m, names, parents));
        }
        return result;
    }

    @Transactional
    public Map<String, Object> post(Long userId, Long productId, MessageRequest req) {
        String content = req.getContent() == null ? "" : req.getContent().trim();
        if (content.isEmpty()) {
            throw BusinessException.param("留言内容不能为空");
        }
        Product p = productMapper.selectById(productId);
        if (p == null || "DELETED".equals(p.getStatus())) {
            throw BusinessException.notFound("商品不存在");
        }
        if (!"ON_SALE".equals(p.getStatus())) {
            throw BusinessException.param("商品已下架或已售出，无法留言");
        }
        Message parent = null;
        if (req.getParentId() != null) {
            parent = messageMapper.selectById(req.getParentId());
            if (parent == null || !productId.equals(parent.getProductId())) {
                throw BusinessException.param("回复的留言不存在");
            }
        }
        Long receiverId;
        if (userId.equals(p.getSellerId())) {
            // 卖家回复：必须指定要回复的买家留言
            if (parent == null || userId.equals(parent.getSenderId())) {
                throw BusinessException.param("卖家回复请指定要回复的买家留言");
            }
            receiverId = parent.getSenderId();
        } else {
            // 买家咨询 / 追问：发给卖家
            receiverId = p.getSellerId();
            if (userId.equals(receiverId)) {
                throw BusinessException.param("不能给自己留言");
            }
        }
        Message m = new Message();
        m.setProductId(productId);
        m.setSenderId(userId);
        m.setReceiverId(receiverId);
        m.setParentId(parent == null ? null : parent.getId());
        m.setContent(content);
        m.setIsRead(0);
        m.setCreatedAt(Times.nowUtc());
        messageMapper.insert(m);
        productMapper.update(null, new LambdaUpdateWrapper<Product>()
                .eq(Product::getId, productId)
                .setSql("message_count = COALESCE(message_count,0) + 1"));
        behaviorService.record(userId, "anonymous", productId, "MESSAGE", "detail");

        Set<Long> ids = new HashSet<>();
        ids.add(m.getSenderId());
        ids.add(m.getReceiverId());
        if (parent != null) {
            ids.add(parent.getSenderId());
        }
        Map<Long, Message> parents = new HashMap<>();
        if (parent != null) {
            parents.put(parent.getId(), parent);
        }
        return Vo.messageVo(m, nicknames(ids), parents);
    }

    /** 当前用户收到的留言咨询。 */
    public List<Map<String, Object>> inbox(Long userId) {
        List<Message> rows = messageMapper.selectList(new LambdaQueryWrapper<Message>()
                .eq(Message::getReceiverId, userId)
                .orderByDesc(Message::getCreatedAt).orderByDesc(Message::getId)
                .last("LIMIT 200"));
        if (rows.isEmpty()) {
            return new ArrayList<>();
        }
        Set<Long> userIds = new HashSet<>();
        Set<Long> productIds = new HashSet<>();
        for (Message m : rows) {
            userIds.add(m.getSenderId());
            userIds.add(m.getReceiverId());
            productIds.add(m.getProductId());
        }
        Map<Long, String> names = nicknames(userIds);
        Map<Long, Product> products = new HashMap<>();
        for (Product p : productMapper.selectBatchIds(productIds)) {
            products.put(p.getId(), p);
        }
        List<Map<String, Object>> result = new ArrayList<>();
        for (Message m : rows) {
            Product p = products.get(m.getProductId());
            Map<String, Object> vo = new LinkedHashMap<>();
            vo.put("id", m.getId());
            vo.put("productId", m.getProductId());
            vo.put("productTitle", p == null ? "（商品已删除）" : p.getTitle());
            vo.put("productCover", p == null ? "" : p.getCoverImageUrl());
            vo.put("senderId", m.getSenderId());
            vo.put("senderNickname", names.getOrDefault(m.getSenderId(), "用户"));
            vo.put("receiverId", m.getReceiverId());
            vo.put("receiverNickname", names.getOrDefault(m.getReceiverId(), "用户"));
            vo.put("parentId", m.getParentId());
            vo.put("content", m.getContent());
            vo.put("isRead", m.getIsRead() != null && m.getIsRead() == 1);
            vo.put("createdAt", Times.iso(m.getCreatedAt()));
            result.add(vo);
        }
        return result;
    }

    /** 未读消息总数（角标用）。 */
    public Map<String, Object> unreadCount(Long userId) {
        Long total = messageMapper.selectCount(new LambdaQueryWrapper<Message>()
                .eq(Message::getReceiverId, userId).eq(Message::getIsRead, 0));
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("total", total == null ? 0 : total);
        return m;
    }
}