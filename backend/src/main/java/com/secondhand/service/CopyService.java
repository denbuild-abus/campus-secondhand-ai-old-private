package com.secondhand.service;

import com.secondhand.common.BusinessException;
import org.springframework.stereotype.Service;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** 多模态文案生成：优先调用 Python 智能服务（VLM），失败或未配置时走本地规则降级文案。 */
@Service
public class CopyService {

    private static final long MAX_IMAGE_BYTES = 5 * 1024 * 1024;

    private static final List<String[]> CATEGORY_KEYWORDS = List.of(
            new String[]{"数码电子", "iphone|手机|平板|ipad|耳机|键盘|鼠标|相机|电脑|笔记本|手表|游戏机|switch|充电宝|显示器|音箱|音响|数码|airpods|华为|小米|索尼"},
            new String[]{"图书教材", "书|教材|真题|考研|英语|四六级|小说|习题|笔记"},
            new String[]{"服饰鞋包", "衣|外套|卫衣|鞋|包|帽|裤|裙|羽绒服|围巾"},
            new String[]{"生活家居", "台灯|灯|水杯|杯|收纳|床|枕|被|厨|锅|摆件|香薰|蜡烛|家居"},
            new String[]{"运动户外", "自行车|单车|骑行|瑜伽|哑铃|羽毛球|球拍|篮球|足球|帐篷|露营|跑鞋|运动"},
            new String[]{"美妆个护", "口红|唇膏|粉底|面膜|香水|护肤|防晒|眼影|化妆|洁面|精华|洗护"},
            new String[]{"乐器文玩", "吉他|尤克里里|钢琴|电子琴|口琴|笛子|手串|文玩|茶具|乐器"}
    );
    private static final List<String> CONDITIONS = ProductService.CONDITIONS;

    private final AiServiceClient aiClient;

    public CopyService(AiServiceClient aiClient) {
        this.aiClient = aiClient;
    }

    public Map<String, Object> generate(Long userId, byte[] bytes, String filename, String contentType,
                                        String imageUrl, String style, String hint, String categoryHint,
                                        String conditionHint) {
        if ((bytes == null || bytes.length == 0) && (imageUrl == null || imageUrl.isBlank())) {
            throw BusinessException.param("请上传图片或提供图片地址");
        }
        if (bytes != null && bytes.length > MAX_IMAGE_BYTES) {
            throw BusinessException.param("图片大小不能超过 5MB");
        }
        Map<String, Object> aiRes = aiClient.generateCopy(bytes, filename, contentType, imageUrl,
                style, hint, categoryHint, conditionHint);
        if (aiRes != null) {
            Map<String, Object> m = new LinkedHashMap<>();
            m.put("title", aiRes.get("title"));
            m.put("description", aiRes.get("description"));
            m.put("suggestedCategory", aiRes.get("suggested_category"));
            m.put("suggestedCondition", aiRes.get("suggested_condition"));
            m.put("degraded", Boolean.TRUE.equals(aiRes.get("degraded")));
            m.put("rawModel", aiRes.get("raw_model"));
            return m;
        }
        return fallback(style, hint, categoryHint, conditionHint);
    }

    private static String inferCategory(String text) {
        String t = text == null ? "" : text.toLowerCase();
        for (String[] pair : CATEGORY_KEYWORDS) {
            for (String k : pair[1].split("\\|")) {
                if (t.contains(k)) {
                    return pair[0];
                }
            }
        }
        return "其他闲置";
    }

    private static String inferCondition(String text) {
        String t = text == null ? "" : text;
        for (String c : CONDITIONS) {
            if (t.contains(c)) {
                return c;
            }
        }
        return "9成新";
    }

    /** 本地规则降级文案（与 ai-service 规则文案风格一致）。 */
    public static Map<String, Object> fallback(String style, String hint, String categoryHint, String conditionHint) {
        String h = hint == null ? "" : hint.trim();
        String category = categoryHint != null && !categoryHint.isBlank() ? categoryHint : inferCategory(h);
        String condition = conditionHint != null && !conditionHint.isBlank() ? conditionHint : inferCondition(h);
        String keyword = h.isEmpty() ? "个人闲置好物" : (h.length() > 14 ? h.substring(0, 14) : h);
        String shortName = keyword.length() <= 10 ? keyword : keyword.substring(0, 10);
        String st = style == null ? "简洁" : style;
        String title;
        String description;
        if ("种草".equals(st)) {
            title = "自用宝藏 " + shortName + "｜" + condition + "诚意转让 手慢无";
            description = "来自个人的" + shortName + "，成色" + condition + "，日常使用很爱惜。" + category + "类好物，功能完好，细节可私聊看图。"
                    + "闲置在家占地方，想转给真正需要它的有缘人。价格实在，支持站内留言咨询，看好再拍～";
        } else if ("成色详述".equals(st)) {
            title = shortName + " " + condition + " 个人自用闲置 功能完好";
            description = "【商品】" + shortName + "（" + category + "）\n【成色】" + condition + "，外观如图，正常使用痕迹，无拆无修。\n"
                    + "【功能】各项功能测试正常，可当面验货。\n【说明】个人闲置转让，非商家，介意成色细节请先留言确认，谢谢理解。";
        } else {
            title = shortName + " " + condition + " 个人闲置 低价转";
            description = "个人闲置" + shortName + "，成色" + condition + "，功能正常，配件情况以图片为准。"
                    + "适合日常自用或入门体验，价格可小刀，同城可自提。有需要的朋友欢迎站内留言～";
        }
        if (title.length() > 30) {
            title = title.substring(0, 30);
        }
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("title", title);
        m.put("description", description);
        m.put("suggestedCategory", category);
        m.put("suggestedCondition", CONDITIONS.contains(condition) ? condition : "9成新");
        m.put("degraded", true);
        m.put("rawModel", Map.of("mode", "backend-rule-fallback"));
        return m;
    }
}