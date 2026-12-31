package com.secondhand.controller;

import com.secondhand.common.AuthContext;
import com.secondhand.common.BusinessException;
import com.secondhand.common.Result;
import com.secondhand.service.SearchService;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

import java.io.IOException;
import java.math.BigDecimal;
import java.util.Map;

@RestController
@RequestMapping("/api/search")
public class SearchController {

    private final SearchService searchService;

    public SearchController(SearchService searchService) {
        this.searchService = searchService;
    }

    @GetMapping("/text")
    public Result<Map<String, Object>> searchText(
            @RequestParam String q,
            @RequestParam(required = false) Long categoryId,
            @RequestParam(required = false) BigDecimal minPrice,
            @RequestParam(required = false) BigDecimal maxPrice,
            @RequestParam(required = false) String conditionLevel,
            @RequestParam(defaultValue = "20") Integer topK) {
        return Result.ok(searchService.searchText(q, categoryId, minPrice, maxPrice, conditionLevel, topK,
                AuthContext.getUserId()));
    }

    @PostMapping("/image")
    public Result<Map<String, Object>> searchImage(
            @RequestParam(value = "file", required = false) MultipartFile file,
            @RequestParam(required = false) Long categoryId,
            @RequestParam(required = false) BigDecimal minPrice,
            @RequestParam(required = false) BigDecimal maxPrice,
            @RequestParam(required = false) String conditionLevel,
            @RequestParam(defaultValue = "20") Integer topK) {
        if (file == null || file.isEmpty()) {
            throw BusinessException.param("请上传要搜索的图片");
        }
        byte[] bytes;
        try {
            bytes = file.getBytes();
        } catch (IOException e) {
            throw BusinessException.param("读取上传图片失败");
        }
        return Result.ok(searchService.searchImage(bytes, file.getOriginalFilename(), file.getContentType(),
                categoryId, minPrice, maxPrice, conditionLevel, topK, AuthContext.getUserId()));
    }
}