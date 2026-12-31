package com.secondhand.service;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.core.conditions.update.LambdaUpdateWrapper;
import com.secondhand.common.BusinessException;
import com.secondhand.entity.Favorite;
import com.secondhand.entity.Product;
import com.secondhand.mapper.FavoriteMapper;
import com.secondhand.mapper.ProductMapper;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.LinkedHashMap;
import java.util.Map;

@Service
public class FavoriteService {

    private final FavoriteMapper favoriteMapper;
    private final ProductMapper productMapper;
    private final BehaviorService behaviorService;

    public FavoriteService(FavoriteMapper favoriteMapper, ProductMapper productMapper, BehaviorService behaviorService) {
        this.favoriteMapper = favoriteMapper;
        this.productMapper = productMapper;
        this.behaviorService = behaviorService;
    }

    @Transactional
    public Map<String, Object> add(Long userId, Long productId) {
        Product p = productMapper.selectById(productId);
        if (p == null || !"ON_SALE".equals(p.getStatus())) {
            throw BusinessException.notFound("商品不存在或已下架");
        }
        Long exists = favoriteMapper.selectCount(new LambdaQueryWrapper<Favorite>()
                .eq(Favorite::getUserId, userId).eq(Favorite::getProductId, productId));
        if (exists == null || exists == 0) {
            Favorite f = new Favorite();
            f.setUserId(userId);
            f.setProductId(productId);
            favoriteMapper.insert(f);
            productMapper.update(null, new LambdaUpdateWrapper<Product>()
                    .eq(Product::getId, productId)
                    .setSql("favorite_count = COALESCE(favorite_count,0) + 1"));
            behaviorService.record(userId, "anonymous", productId, "FAVORITE", "detail");
        }
        Product fresh = productMapper.selectById(productId);
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("favorited", true);
        m.put("favoriteCount", fresh.getFavoriteCount() == null ? 0 : fresh.getFavoriteCount());
        return m;
    }

    @Transactional
    public Map<String, Object> remove(Long userId, Long productId) {
        Product p = productMapper.selectById(productId);
        if (p == null) {
            throw BusinessException.notFound("商品不存在");
        }
        int deleted = favoriteMapper.delete(new LambdaQueryWrapper<Favorite>()
                .eq(Favorite::getUserId, userId).eq(Favorite::getProductId, productId));
        if (deleted > 0) {
            productMapper.update(null, new LambdaUpdateWrapper<Product>()
                    .eq(Product::getId, productId)
                    .setSql("favorite_count = GREATEST(COALESCE(favorite_count,0) - 1, 0)"));
            behaviorService.record(userId, "anonymous", productId, "UNFAVORITE", "detail");
        }
        Product fresh = productMapper.selectById(productId);
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("favorited", false);
        m.put("favoriteCount", fresh.getFavoriteCount() == null ? 0 : fresh.getFavoriteCount());
        return m;
    }
}