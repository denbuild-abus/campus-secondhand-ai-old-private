package com.secondhand.service;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.core.conditions.update.LambdaUpdateWrapper;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.secondhand.common.BusinessException;
import com.secondhand.common.Times;
import com.secondhand.common.Vo;
import com.secondhand.dto.ProductRequest;
import com.secondhand.entity.Category;
import com.secondhand.entity.Favorite;
import com.secondhand.entity.Product;
import com.secondhand.entity.User;
import com.secondhand.entity.UserBehavior;
import com.secondhand.mapper.CategoryMapper;
import com.secondhand.mapper.FavoriteMapper;
import com.secondhand.mapper.ProductMapper;
import com.secondhand.mapper.UserBehaviorMapper;
import com.secondhand.mapper.UserMapper;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.Collection;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

@Slf4j
@Service
public class ProductService {

    public static final List<String> CONDITIONS = List.of("全新", "99新", "95新", "9成新", "8成新及以下");
    public static final Set<String> STATUSES = Set.of("ON_SALE", "SOLD", "OFF_SHELF", "DELETED");

    private final ProductMapper productMapper;
    private final CategoryMapper categoryMapper;
    private final UserMapper userMapper;
    private final FavoriteMapper favoriteMapper;
    private final UserBehaviorMapper behaviorMapper;
    private final BehaviorService behaviorService;
    private final FileStorageService fileStorageService;
    private final AiServiceClient aiClient;

    public ProductService(ProductMapper productMapper, CategoryMapper categoryMapper, UserMapper userMapper,
                          FavoriteMapper favoriteMapper, UserBehaviorMapper behaviorMapper,
                          BehaviorService behaviorService, FileStorageService fileStorageService,
                          AiServiceClient aiClient) {
        this.productMapper = productMapper;
        this.categoryMapper = categoryMapper;
        this.userMapper = userMapper;
        this.favoriteMapper = favoriteMapper;
        this.behaviorMapper = behaviorMapper;
        this.behaviorService = behaviorService;
        this.fileStorageService = fileStorageService;
        this.aiClient = aiClient;
    }

    // ------------------------------------------------------------------ 组装
    public Map<Long, String> categoryNames() {
        Map<Long, String> map = new HashMap<>();
        for (Category c : categoryMapper.selectList(null)) {
            map.put(c.getId(), c.getName());
        }
        return map;
    }

    public Map<Long, User> users(Collection<Long> ids) {
        Map<Long, User> map = new HashMap<>();
        if (ids == null || ids.isEmpty()) {
            return map;
        }
        for (User u : userMapper.selectBatchIds(ids)) {
            map.put(u.getId(), u);
        }
        return map;
    }

    public Set<Long> favoritedIds(Long viewerId, Collection<Long> productIds) {
        Set<Long> set = new HashSet<>();
        if (viewerId == null || productIds == null || productIds.isEmpty()) {
            return set;
        }
        List<Favorite> rows = favoriteMapper.selectList(new LambdaQueryWrapper<Favorite>()
                .eq(Favorite::getUserId, viewerId).in(Favorite::getProductId, productIds));
        for (Favorite f : rows) {
            set.add(f.getProductId());
        }
        return set;
    }

    public List<Map<String, Object>> assemble(List<Product> rows, Long viewerId) {
        if (rows.isEmpty()) {
            return new ArrayList<>();
        }
        Map<Long, String> cats = categoryNames();
        Set<Long> sellerIds = new HashSet<>();
        Set<Long> productIds = new HashSet<>();
        for (Product p : rows) {
            sellerIds.add(p.getSellerId());
            productIds.add(p.getId());
        }
        Map<Long, User> sellers = users(sellerIds);
        Set<Long> favs = favoritedIds(viewerId, productIds);
        List<Map<String, Object>> result = new ArrayList<>();
        for (Product p : rows) {
            boolean owner = viewerId != null && viewerId.equals(p.getSellerId());
            result.add(Vo.productVo(p, cats.getOrDefault(p.getCategoryId(), ""), sellers.get(p.getSellerId()),
                    favs.contains(p.getId()), owner));
        }
        return result;
    }

    public Map<String, Object> assembleOne(Product p, Long viewerId, Boolean favorited, Boolean isOwner) {
        Map<Long, String> cats = categoryNames();
        Map<Long, User> sellers = users(List.of(p.getSellerId()));
        return Vo.productVo(p, cats.getOrDefault(p.getCategoryId(), ""), sellers.get(p.getSellerId()),
                favorited, isOwner);
    }

    // ------------------------------------------------------------------ 公开列表
    public Map<String, Object> list(Long viewerId, Long categoryId, String keyword, BigDecimal minPrice,
                                    BigDecimal maxPrice, String conditionLevel, String sort,
                                    Long sellerId, String status, int pageNum, int pageSize) {
        int page = Math.max(1, pageNum);
        int size = Math.min(50, Math.max(1, pageSize));
        LambdaQueryWrapper<Product> w = new LambdaQueryWrapper<>();
        boolean selfView = viewerId != null && sellerId != null && sellerId.equals(viewerId);
        String st = status == null ? "" : status.trim().toUpperCase();
        if (selfView) {
            w.ne(Product::getStatus, "DELETED");
            if (!st.isEmpty() && !"ALL".equals(st)) {
                if (!STATUSES.contains(st)) {
                    throw BusinessException.param("状态参数不合法");
                }
                w.eq(Product::getStatus, st);
            }
        } else {
            w.eq(Product::getStatus, "ON_SALE");
        }
        if (sellerId != null) {
            w.eq(Product::getSellerId, sellerId);
        }
        if (categoryId != null) {
            w.eq(Product::getCategoryId, categoryId);
        }
        if (keyword != null && !keyword.isBlank()) {
            String kw = keyword.trim();
            w.and(q -> q.like(Product::getTitle, kw).or().like(Product::getDescription, kw).or().like(Product::getBrand, kw));
        }
        if (minPrice != null) {
            w.ge(Product::getPrice, minPrice);
        }
        if (maxPrice != null) {
            w.le(Product::getPrice, maxPrice);
        }
        if (conditionLevel != null && !conditionLevel.isBlank()) {
            if (!CONDITIONS.contains(conditionLevel)) {
                throw BusinessException.param("成色取值不合法");
            }
            w.eq(Product::getConditionLevel, conditionLevel);
        }
        String sortKey = sort == null ? "latest" : sort.trim().toLowerCase();
        switch (sortKey) {
            case "price_asc" -> w.orderByAsc(Product::getPrice).orderByDesc(Product::getId);
            case "price_desc" -> w.orderByDesc(Product::getPrice).orderByDesc(Product::getId);
            case "hot", "hottest" -> w.last("ORDER BY (COALESCE(view_count,0) + 3*COALESCE(favorite_count,0) + 4*COALESCE(message_count,0)) DESC, id DESC");
            default -> w.orderByDesc(Product::getCreatedAt).orderByDesc(Product::getId);
        }
        Page<Product> result = productMapper.selectPage(new Page<>(page, size), w);
        List<Map<String, Object>> items = assemble(result.getRecords(), viewerId);
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("items", items);
        m.put("total", result.getTotal());
        m.put("page", page);
        m.put("size", size);
        return m;
    }

    // ------------------------------------------------------------------ 详情
    @Transactional
    public Map<String, Object> detail(Long id, Long viewerId) {
        Product p = productMapper.selectById(id);
        if (p == null || "DELETED".equals(p.getStatus())) {
            throw BusinessException.notFound("商品不存在或已下架");
        }
        boolean owner = viewerId != null && viewerId.equals(p.getSellerId());
        if (!"ON_SALE".equals(p.getStatus()) && !owner) {
            throw BusinessException.notFound("商品不存在或已下架");
        }
        if (!owner) {
            productMapper.update(null, new LambdaUpdateWrapper<Product>()
                    .eq(Product::getId, p.getId())
                    .setSql("view_count = COALESCE(view_count,0) + 1"));
            p.setViewCount((p.getViewCount() == null ? 0 : p.getViewCount()) + 1);
            if (viewerId != null) {
                behaviorService.record(viewerId, "anonymous", p.getId(), "VIEW", "detail");
            }
        }
        boolean favorited = viewerId != null && favoriteMapper.selectCount(new LambdaQueryWrapper<Favorite>()
                .eq(Favorite::getUserId, viewerId).eq(Favorite::getProductId, p.getId())) > 0;
        return assembleOne(p, viewerId, favorited, owner);
    }

    // ------------------------------------------------------------------ 发布 / 编辑
    private Map<String, Object> clean(ProductRequest req) {
        String title = req.getTitle() == null ? "" : req.getTitle().trim();
        if (title.length() < 2) {
            throw BusinessException.param("标题至少 2 个字符");
        }
        BigDecimal price = req.getPrice() == null ? BigDecimal.ZERO : req.getPrice().setScale(2, RoundingMode.HALF_UP);
        if (price.compareTo(BigDecimal.ZERO) <= 0) {
            throw BusinessException.param("价格必须大于 0");
        }
        String condition = req.getConditionLevel() == null || req.getConditionLevel().isBlank()
                ? "9成新" : req.getConditionLevel().trim();
        if (!CONDITIONS.contains(condition)) {
            throw BusinessException.param("成色取值不合法");
        }
        Category cat = req.getCategoryId() == null ? null : categoryMapper.selectById(req.getCategoryId());
        if (cat == null) {
            throw BusinessException.param("分类不存在");
        }
        List<String> urls = new ArrayList<>();
        if (req.getImageUrls() != null) {
            for (String u : req.getImageUrls()) {
                if (u == null) {
                    continue;
                }
                String t = u.trim();
                if (!t.isEmpty() && !urls.contains(t) && urls.size() < 9) {
                    urls.add(t);
                }
            }
        }
        if (urls.isEmpty()) {
            throw BusinessException.param("请至少上传一张商品图片");
        }
        Map<String, Object> f = new HashMap<>();
        f.put("title", title);
        f.put("description", req.getDescription() == null ? "" : req.getDescription().trim());
        f.put("price", price);
        f.put("categoryId", cat.getId());
        f.put("categoryName", cat.getName());
        f.put("conditionLevel", condition);
        f.put("brand", req.getBrand() == null ? "" : req.getBrand().trim());
        f.put("imageUrls", urls);
        f.put("coverImageUrl", urls.get(0));
        f.put("aiGeneratedTitle", blankToNull(req.getAiGeneratedTitle()));
        f.put("aiGeneratedDescription", blankToNull(req.getAiGeneratedDescription()));
        return f;
    }

    private static String blankToNull(String s) {
        return s == null || s.isBlank() ? null : s.trim();
    }

    private boolean trySync(Product p, String categoryName) {
        boolean ok = aiClient.upsertVector(p, categoryName);
        p.setVectorSynced(ok ? 1 : 0);
        return ok;
    }

    @Transactional
    public Map<String, Object> create(ProductRequest req, Long userId) {
        Map<String, Object> f = clean(req);
        Product p = new Product();
        p.setSellerId(userId);
        p.setTitle((String) f.get("title"));
        p.setDescription((String) f.get("description"));
        p.setPrice((BigDecimal) f.get("price"));
        p.setCategoryId((Long) f.get("categoryId"));
        p.setConditionLevel((String) f.get("conditionLevel"));
        p.setBrand((String) f.get("brand"));
        p.setImageUrls(Vo.toJson(f.get("imageUrls")));
        p.setCoverImageUrl((String) f.get("coverImageUrl"));
        p.setAiGeneratedTitle((String) f.get("aiGeneratedTitle"));
        p.setAiGeneratedDescription((String) f.get("aiGeneratedDescription"));
        p.setStatus("ON_SALE");
        p.setViewCount(0);
        p.setFavoriteCount(0);
        p.setMessageCount(0);
        p.setVectorSynced(0);
        p.setCreatedAt(Times.nowUtc());
        p.setUpdatedAt(Times.nowUtc());
        productMapper.insert(p);
        trySync(p, (String) f.get("categoryName"));
        productMapper.updateById(p);
        behaviorService.record(userId, "anonymous", p.getId(), "PUBLISH", "profile");
        Product saved = productMapper.selectById(p.getId());
        return assembleOne(saved, userId, false, true);
    }

    @Transactional
    public Map<String, Object> update(Long id, ProductRequest req, Long userId) {
        Product p = productMapper.selectById(id);
        if (p == null || "DELETED".equals(p.getStatus())) {
            throw BusinessException.notFound("商品不存在");
        }
        if (!p.getSellerId().equals(userId) && !isAdmin(userId)) {
            throw BusinessException.forbidden("无权编辑他人商品");
        }
        Map<String, Object> f = clean(req);
        List<String> oldUrls = Vo.parseImageUrls(p.getImageUrls());
        p.setTitle((String) f.get("title"));
        p.setDescription((String) f.get("description"));
        p.setPrice((BigDecimal) f.get("price"));
        p.setCategoryId((Long) f.get("categoryId"));
        p.setConditionLevel((String) f.get("conditionLevel"));
        p.setBrand((String) f.get("brand"));
        p.setImageUrls(Vo.toJson(f.get("imageUrls")));
        p.setCoverImageUrl((String) f.get("coverImageUrl"));
        p.setAiGeneratedTitle((String) f.get("aiGeneratedTitle"));
        p.setAiGeneratedDescription((String) f.get("aiGeneratedDescription"));
        p.setUpdatedAt(Times.nowUtc());
        if ("ON_SALE".equals(p.getStatus())) {
            trySync(p, (String) f.get("categoryName"));
        } else if ("OFF_SHELF".equals(p.getStatus()) || "SOLD".equals(p.getStatus())) {
            if (aiClient.isEnabled()) {
                aiClient.deleteVector(p.getId());
            }
            p.setVectorSynced(0);
        }
        productMapper.updateById(p);
        // 清理被移除的本地图片
        List<String> newUrls = new ArrayList<>();
        Object nu = f.get("imageUrls");
        if (nu instanceof List<?> list) {
            for (Object o : list) {
                newUrls.add(String.valueOf(o));
            }
        }
        for (String u : oldUrls) {
            if (!newUrls.contains(u)) {
                fileStorageService.delete(u);
            }
        }
        Product saved = productMapper.selectById(id);
        return assembleOne(saved, userId, null, true);
    }

    private boolean isAdmin(Long userId) {
        User u = userMapper.selectById(userId);
        return u != null && "ADMIN".equals(u.getRole());
    }

    // ------------------------------------------------------------------ 状态流转
    @Transactional
    public Map<String, Object> changeStatus(Long id, String rawStatus, Long userId) {
        Product p = productMapper.selectById(id);
        if (p == null || "DELETED".equals(p.getStatus())) {
            throw BusinessException.notFound("商品不存在");
        }
        if (!p.getSellerId().equals(userId) && !isAdmin(userId)) {
            throw BusinessException.forbidden("无权操作他人商品");
        }
        String st = rawStatus == null ? "" : rawStatus.trim().toUpperCase();
        if ("DELETED".equals(st)) {
            return delete(id, userId);
        }
        if (!Set.of("ON_SALE", "OFF_SHELF", "SOLD").contains(st)) {
            throw BusinessException.param("状态不合法");
        }
        if ("SOLD".equals(p.getStatus()) && !"SOLD".equals(st)) {
            throw BusinessException.param("已售出的商品不能重新上架");
        }
        if ("SOLD".equals(st) && "SOLD".equals(p.getStatus())) {
            return assembleOne(p, userId, null, true);
        }
        p.setStatus(st);
        p.setUpdatedAt(Times.nowUtc());
        if ("ON_SALE".equals(st)) {
            String catName = categoryMapper.selectById(p.getCategoryId()) == null ? ""
                    : categoryMapper.selectById(p.getCategoryId()).getName();
            trySync(p, catName);
        } else if ("SOLD".equals(st)) {
            if (aiClient.isEnabled()) {
                boolean ok = aiClient.patchVectorMeta(p.getId(), Map.of("status", "SOLD"));
                p.setVectorSynced(ok ? 1 : 0);
            }
        } else { // OFF_SHELF：从向量库移除
            if (aiClient.isEnabled()) {
                aiClient.deleteVector(p.getId());
            }
            p.setVectorSynced(0);
        }
        productMapper.updateById(p);
        Product saved = productMapper.selectById(id);
        return assembleOne(saved, userId, null, true);
    }

    @Transactional
    public Map<String, Object> delete(Long id, Long userId) {
        Product p = productMapper.selectById(id);
        if (p == null || "DELETED".equals(p.getStatus())) {
            throw BusinessException.notFound("商品不存在");
        }
        if (!p.getSellerId().equals(userId) && !isAdmin(userId)) {
            throw BusinessException.forbidden("无权删除他人商品");
        }
        if (aiClient.isEnabled()) {
            aiClient.deleteVector(p.getId());
        }
        List<String> urls = Vo.parseImageUrls(p.getImageUrls());
        p.setStatus("DELETED");
        p.setVectorSynced(0);
        p.setUpdatedAt(Times.nowUtc());
        productMapper.updateById(p);
        for (String u : urls) {
            fileStorageService.delete(u);
        }
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("deleted", true);
        m.put("id", id);
        return m;
    }

    // ------------------------------------------------------------------ 个人中心
    public List<Map<String, Object>> myProducts(Long userId, String status) {
        LambdaQueryWrapper<Product> w = new LambdaQueryWrapper<Product>()
                .eq(Product::getSellerId, userId).ne(Product::getStatus, "DELETED");
        if (status != null && !status.isBlank() && !"ALL".equalsIgnoreCase(status)) {
            w.eq(Product::getStatus, status.trim().toUpperCase());
        }
        w.orderByDesc(Product::getCreatedAt).orderByDesc(Product::getId);
        return assemble(productMapper.selectList(w), userId);
    }

    public List<Map<String, Object>> myFavorites(Long userId) {
        List<Favorite> favs = favoriteMapper.selectList(new LambdaQueryWrapper<Favorite>()
                .eq(Favorite::getUserId, userId).orderByDesc(Favorite::getCreatedAt).orderByDesc(Favorite::getId));
        if (favs.isEmpty()) {
            return new ArrayList<>();
        }
        List<Long> ids = favs.stream().map(Favorite::getProductId).toList();
        List<Product> rows = productMapper.selectBatchIds(ids);
        Map<Long, Product> byId = new HashMap<>();
        for (Product p : rows) {
            byId.put(p.getId(), p);
        }
        List<Map<String, Object>> result = new ArrayList<>();
        Map<Long, String> cats = categoryNames();
        Set<Long> sellerIds = new HashSet<>();
        for (Product p : rows) {
            sellerIds.add(p.getSellerId());
        }
        Map<Long, User> sellers = users(sellerIds);
        for (Favorite f : favs) {
            Product p = byId.get(f.getProductId());
            if (p == null || "DELETED".equals(p.getStatus())) {
                continue;
            }
            Map<String, Object> vo = Vo.productVo(p, cats.getOrDefault(p.getCategoryId(), ""), sellers.get(p.getSellerId()), true, userId.equals(p.getSellerId()));
            vo.put("favoritedAt", Times.iso(f.getCreatedAt()));
            result.add(vo);
        }
        return result;
    }

    public List<Map<String, Object>> myHistory(Long userId) {
        List<UserBehavior> rows = behaviorMapper.selectList(new LambdaQueryWrapper<UserBehavior>()
                .eq(UserBehavior::getUserId, userId).eq(UserBehavior::getEventType, "VIEW")
                .isNotNull(UserBehavior::getProductId)
                .orderByDesc(UserBehavior::getEventTime).orderByDesc(UserBehavior::getId)
                .last("LIMIT 200"));
        Map<Long, java.time.LocalDateTime> viewedAt = new LinkedHashMap<>();
        for (UserBehavior b : rows) {
            viewedAt.putIfAbsent(b.getProductId(), b.getEventTime());
            if (viewedAt.size() >= 50) {
                break;
            }
        }
        if (viewedAt.isEmpty()) {
            return new ArrayList<>();
        }
        List<Product> products = productMapper.selectBatchIds(viewedAt.keySet());
        products.removeIf(p -> "DELETED".equals(p.getStatus()));
        products.sort(Comparator.comparingInt(p -> indexOf(viewedAt, p.getId())));
        List<Map<String, Object>> vos = assemble(products, userId);
        List<Map<String, Object>> result = new ArrayList<>();
        for (int i = 0; i < products.size(); i++) {
            Map<String, Object> vo = new LinkedHashMap<>(vos.get(i));
            vo.put("viewedAt", Times.iso(viewedAt.get(products.get(i).getId())));
            result.add(vo);
        }
        return result;
    }

    private static int indexOf(Map<Long, java.time.LocalDateTime> map, Long id) {
        int i = 0;
        for (Long k : map.keySet()) {
            if (k.equals(id)) {
                return i;
            }
            i++;
        }
        return Integer.MAX_VALUE;
    }
}