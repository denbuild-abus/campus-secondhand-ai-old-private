package com.secondhand.service;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.secondhand.entity.Product;
import com.secondhand.mapper.ProductMapper;
import lombok.extern.slf4j.Slf4j;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

import java.util.List;

/** 向量增量同步：周期扫描 vector_synced=0 且在售的商品，重试写入 Python 智能服务向量库。 */
@Slf4j
@Component
public class VectorSyncWorker {

    private final ProductMapper productMapper;
    private final CategoryService categoryService;
    private final AiServiceClient aiClient;

    public VectorSyncWorker(ProductMapper productMapper, CategoryService categoryService, AiServiceClient aiClient) {
        this.productMapper = productMapper;
        this.categoryService = categoryService;
        this.aiClient = aiClient;
    }

    @Scheduled(initialDelayString = "${secondhand.vector-sync-initial-delay-ms:6000}",
            fixedDelayString = "${secondhand.vector-sync-interval-ms:15000}")
    public void syncOnce() {
        if (!aiClient.isEnabled()) {
            return;
        }
        List<Product> pending;
        try {
            pending = productMapper.selectList(new LambdaQueryWrapper<Product>()
                    .eq(Product::getVectorSynced, 0).eq(Product::getStatus, "ON_SALE")
                    .orderByDesc(Product::getCreatedAt).last("LIMIT 200"));
        } catch (Exception e) {
            log.warn("vector sync query failed: {}", e.getMessage());
            return;
        }
        if (pending.isEmpty()) {
            return;
        }
        int ok = 0;
        for (Product p : pending) {
            try {
                String catName = categoryService.nameOf(p.getCategoryId());
                boolean synced = aiClient.upsertVector(p, catName);
                if (synced) {
                    Product upd = new Product();
                    upd.setId(p.getId());
                    upd.setVectorSynced(1);
                    productMapper.updateById(upd);
                    ok++;
                }
            } catch (Exception e) {
                log.warn("vector sync failed for product {}: {}", p.getId(), e.getMessage());
            }
        }
        if (ok > 0) {
            log.info("vector sync: synced {}/{} pending products", ok, pending.size());
        } else {
            log.debug("vector sync: ai-service unavailable, {} pending products waiting", pending.size());
        }
    }
}