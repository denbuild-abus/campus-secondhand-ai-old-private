package com.secondhand.service;

import com.baomidou.mybatisplus.core.MybatisConfiguration;
import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.core.metadata.TableInfoHelper;
import org.apache.ibatis.builder.MapperBuilderAssistant;
import com.secondhand.entity.Product;
import com.secondhand.mapper.ProductMapper;
import com.secondhand.mapper.UserBehaviorMapper;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.Mockito.lenient;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

/**
 * RecommendService 单元测试（不依赖数据库与 Python 服务）：
 *  1. AI 服务不可用时走本地降级：degraded=true，仍返回在售候选，同一卖家最多 2 件；
 *  2. AI 服务正常时保留 requestId/reason/source/score，并过滤掉不在候选池中的商品 id；
 *  3. 详情页推荐会把当前商品加入 exclude_ids，且查询条件包含 status / seller_id / 排除项。
 */
@ExtendWith(MockitoExtension.class)
class RecommendServiceTest {

    @Mock
    private AiServiceClient aiClient;
    @Mock
    private ProductMapper productMapper;
    @Mock
    private UserBehaviorMapper behaviorMapper;
    @Mock
    private ProductService productService;

    private RecommendService service;

    @BeforeEach
    void setUp() {
        // 脱离 Spring 容器时手动初始化实体元数据缓存，使 LambdaQueryWrapper.getSqlSegment() 可用
        if (TableInfoHelper.getTableInfo(Product.class) == null) {
            MapperBuilderAssistant assistant = new MapperBuilderAssistant(new MybatisConfiguration(), "");
            assistant.setCurrentNamespace("com.secondhand.mapper.ProductMapper");
            TableInfoHelper.initTableInfo(assistant, Product.class);
        }
        service = new RecommendService(aiClient, productMapper, behaviorMapper, productService);
        lenient().when(behaviorMapper.selectList(any())).thenReturn(List.of());
        lenient().when(productService.categoryNames()).thenReturn(Map.of(1L, "数码电子", 2L, "图书教材"));
        lenient().when(productService.assembleOne(any(), any(), any(), any())).thenAnswer(inv -> {
            Product p = inv.getArgument(0);
            Map<String, Object> m = new LinkedHashMap<>();
            m.put("id", p.getId());
            m.put("sellerId", p.getSellerId());
            m.put("title", p.getTitle());
            return m;
        });
    }

    private static Product product(long id, long sellerId, long categoryId, String title,
                                   int views, int favorites, int messages, int ageDays) {
        Product p = new Product();
        p.setId(id);
        p.setSellerId(sellerId);
        p.setCategoryId(categoryId);
        p.setTitle(title);
        p.setDescription(title + " 的商品描述");
        p.setPrice(BigDecimal.valueOf(100 + id));
        p.setConditionLevel("95新");
        p.setStatus("ON_SALE");
        p.setViewCount(views);
        p.setFavoriteCount(favorites);
        p.setMessageCount(messages);
        p.setCreatedAt(LocalDateTime.now().minusDays(ageDays));
        return p;
    }

    /** 模拟数据库层已经过滤后的候选池：不含 viewerId=1 自己的商品，全部 ON_SALE。 */
    private List<Product> candidatesExcludingSeller1() {
        List<Product> list = new ArrayList<>();
        list.add(product(5, 2, 1, "索尼 降噪耳机", 120, 15, 1, 8));
        list.add(product(6, 2, 1, "iPad 平板", 54, 8, 0, 5));
        list.add(product(7, 3, 1, "罗技 键盘", 32, 3, 0, 12));
        list.add(product(8, 3, 2, "考研英语真题", 130, 10, 0, 3));
        list.add(product(9, 4, 2, "数据结构教材", 40, 4, 0, 7));
        list.add(product(10, 4, 2, "高等数学教材", 66, 6, 0, 10));
        list.add(product(11, 5, 3, "优衣库卫衣", 35, 2, 0, 4));
        list.add(product(12, 5, 3, "Nike 板鞋", 88, 11, 0, 9));
        list.add(product(13, 6, 4, "米家台灯", 30, 3, 0, 6));
        list.add(product(14, 6, 4, "桌面收纳盒", 18, 1, 0, 11));
        return list;
    }

    @Test
    @DisplayName("AI 服务不可用（返回 null）时降级为本地推荐：degraded=true 且仍能填满一页")
    void fallbackWhenAiUnavailable() {
        when(aiClient.recommend(any())).thenReturn(null);
        when(productMapper.selectList(any())).thenReturn(candidatesExcludingSeller1());

        Map<String, Object> res = service.recommend("home", null, null, null, "sess-1", 1, 8, null, 1L);

        assertThat(res.get("degraded")).isEqualTo(true);
        assertThat(String.valueOf(res.get("requestId"))).startsWith("fb");
        @SuppressWarnings("unchecked")
        List<Map<String, Object>> items = (List<Map<String, Object>>) res.get("items");
        assertThat(items).hasSize(8);

        // 不包含当前用户（卖家 1）自己的商品；同一卖家最多 2 件
        Map<Long, Integer> sellerCount = new LinkedHashMap<>();
        for (Map<String, Object> item : items) {
            @SuppressWarnings("unchecked")
            Map<String, Object> p = (Map<String, Object>) item.get("product");
            long sellerId = ((Number) p.get("sellerId")).longValue();
            assertThat(sellerId).isNotEqualTo(1L);
            sellerCount.merge(sellerId, 1, Integer::sum);
            assertThat(item.get("reason")).asString().isNotBlank();
            assertThat(item.get("source")).isIn("hot", "latest", "category", "vector");
        }
        assertThat(sellerCount.values()).allMatch(c -> c <= 2);

        // 校验数据库查询已把 status / seller_id 条件下推到 SQL
        ArgumentCaptor<LambdaQueryWrapper<Product>> captor = ArgumentCaptor.forClass(LambdaQueryWrapper.class);
        verify(productMapper, times(2)).selectList(captor.capture()); // 候选池查询 + 降级重查
        for (LambdaQueryWrapper<Product> wrapper : captor.getAllValues()) {
            String sql = wrapper.getSqlSegment();
            assertThat(sql).contains("status").contains("seller_id");
        }
    }

    @Test
    @DisplayName("AI 服务正常时保留 requestId / reason / source，并丢弃不在候选池中的商品")
    void useAiResultWhenAvailable() {
        when(productMapper.selectList(any())).thenReturn(candidatesExcludingSeller1());
        Map<String, Object> ai = new LinkedHashMap<>();
        ai.put("request_id", "req-abc-001");
        ai.put("degraded", false);
        List<Map<String, Object>> rawItems = new ArrayList<>();
        rawItems.add(item(5, 0.912, "根据你的浏览兴趣推荐", "interest"));
        rawItems.add(item(999, 0.888, "热门推荐", "hot")); // 不在候选池中 -> 应被丢弃
        rawItems.add(item(8, 0.803, "相似商品", "vector"));
        ai.put("items", rawItems);
        when(aiClient.recommend(any())).thenReturn(ai);

        Map<String, Object> res = service.recommend("home", null, null, null, "sess-1", 1, 8, null, 1L);

        assertThat(res.get("degraded")).isEqualTo(false);
        assertThat(res.get("requestId")).isEqualTo("req-abc-001");
        @SuppressWarnings("unchecked")
        List<Map<String, Object>> items = (List<Map<String, Object>>) res.get("items");
        assertThat(items).hasSize(2);
        @SuppressWarnings("unchecked")
        Map<String, Object> firstProduct = (Map<String, Object>) items.get(0).get("product");
        assertThat(((Number) firstProduct.get("id")).longValue()).isEqualTo(5L);
        assertThat(items.get(0).get("reason")).isEqualTo("根据你的浏览兴趣推荐");
        assertThat(items.get(0).get("source")).isEqualTo("interest");
        assertThat(items.get(0).get("score")).isEqualTo(0.912);
    }

    @Test
    @DisplayName("详情页推荐：当前商品被加入 exclude_ids 并随 payload 传给 AI 服务；分页切片正确")
    void detailSceneExcludesCurrentProductAndPaginates() {
        when(productMapper.selectList(any())).thenReturn(candidatesExcludingSeller1());
        Map<String, Object> ai = new LinkedHashMap<>();
        ai.put("request_id", "req-detail-1");
        ai.put("degraded", false);
        List<Map<String, Object>> rawItems = new ArrayList<>();
        rawItems.add(item(8, 0.9, "相似商品", "vector"));
        rawItems.add(item(9, 0.8, "相似商品", "vector"));
        rawItems.add(item(10, 0.7, "相似商品", "vector"));
        ai.put("items", rawItems);
        when(aiClient.recommend(any())).thenReturn(ai);

        Map<String, Object> res = service.recommend("detail", 5L, null, null, null, 2, 2, "7,8", 1L);

        // 第 2 页、每页 2 条：3 条中取第 2 页 -> 仅剩 1 条
        @SuppressWarnings("unchecked")
        List<Map<String, Object>> items = (List<Map<String, Object>>) res.get("items");
        assertThat(items).hasSize(1);
        @SuppressWarnings("unchecked")
        Map<String, Object> only = (Map<String, Object>) items.get(0).get("product");
        assertThat(((Number) only.get("id")).longValue()).isEqualTo(10L);

        ArgumentCaptor<Map<String, Object>> payloadCaptor = ArgumentCaptor.forClass(Map.class);
        verify(aiClient).recommend(payloadCaptor.capture());
        Map<String, Object> payload = payloadCaptor.getValue();
        assertThat(payload.get("scene")).isEqualTo("detail");
        assertThat(payload.get("product_id")).isEqualTo(5L);
        @SuppressWarnings("unchecked")
        List<Long> excludeIds = (List<Long>) payload.get("exclude_ids");
        assertThat(excludeIds).contains(5L, 7L, 8L); // 当前商品 + excludeProductIds
        assertThat(payload.get("limit")).isEqualTo(4); // page * size
        assertThat((List<?>) payload.get("candidate_products")).hasSize(10);
    }

    private static Map<String, Object> item(long productId, double score, String reason, String source) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("product_id", productId);
        m.put("score", score);
        m.put("reason", reason);
        m.put("source", source);
        return m;
    }
}