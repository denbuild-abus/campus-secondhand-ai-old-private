package com.secondhand.controller;

import com.secondhand.common.AuthContext;
import com.secondhand.common.Result;
import com.secondhand.service.RecommendService;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.Map;

@RestController
@RequestMapping("/api")
public class RecommendController {

    private final RecommendService recommendService;

    public RecommendController(RecommendService recommendService) {
        this.recommendService = recommendService;
    }

    @GetMapping("/recommendations")
    public Result<Map<String, Object>> recommendations(
            @RequestParam(defaultValue = "home") String scene,
            @RequestParam(required = false) Long productId,
            @RequestParam(required = false) Long categoryId,
            @RequestParam(required = false) String keyword,
            @RequestParam(required = false) String sessionId,
            @RequestParam(defaultValue = "1") Integer page,
            @RequestParam(defaultValue = "8") Integer size,
            @RequestParam(required = false) String excludeProductIds) {
        return Result.ok(recommendService.recommend(scene, productId, categoryId, keyword, sessionId,
                page, size, excludeProductIds, AuthContext.getUserId()));
    }
}