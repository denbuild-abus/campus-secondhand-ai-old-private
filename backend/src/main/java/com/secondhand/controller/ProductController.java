package com.secondhand.controller;

import com.secondhand.common.AuthContext;
import com.secondhand.common.RequireLogin;
import com.secondhand.common.Result;
import com.secondhand.dto.ProductRequest;
import com.secondhand.dto.StatusRequest;
import com.secondhand.service.ProductService;
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.math.BigDecimal;
import java.util.Map;

@RestController
@RequestMapping("/api/products")
public class ProductController {

    private final ProductService productService;

    public ProductController(ProductService productService) {
        this.productService = productService;
    }

    @GetMapping
    public Result<Map<String, Object>> list(
            @RequestParam(defaultValue = "1") int page,
            @RequestParam(defaultValue = "12") int size,
            @RequestParam(required = false) Long categoryId,
            @RequestParam(required = false) String keyword,
            @RequestParam(required = false) BigDecimal minPrice,
            @RequestParam(required = false) BigDecimal maxPrice,
            @RequestParam(required = false) String conditionLevel,
            @RequestParam(defaultValue = "latest") String sort,
            @RequestParam(required = false) Long sellerId,
            @RequestParam(required = false) String status) {
        return Result.ok(productService.list(AuthContext.getUserId(), categoryId, keyword, minPrice, maxPrice,
                conditionLevel, sort, sellerId, status, page, size));
    }

    @GetMapping("/{id}")
    public Result<Map<String, Object>> detail(@PathVariable Long id) {
        return Result.ok(productService.detail(id, AuthContext.getUserId()));
    }

    @RequireLogin
    @PostMapping
    public Result<Map<String, Object>> create(@Valid @RequestBody ProductRequest req) {
        return Result.ok(productService.create(req, AuthContext.getUserId()));
    }

    @RequireLogin
    @PutMapping("/{id}")
    public Result<Map<String, Object>> update(@PathVariable Long id, @Valid @RequestBody ProductRequest req) {
        return Result.ok(productService.update(id, req, AuthContext.getUserId()));
    }

    @RequireLogin
    @PatchMapping("/{id}/status")
    public Result<Map<String, Object>> changeStatus(@PathVariable Long id, @Valid @RequestBody StatusRequest req) {
        return Result.ok(productService.changeStatus(id, req.getStatus(), AuthContext.getUserId()));
    }

    @RequireLogin
    @DeleteMapping("/{id}")
    public Result<Map<String, Object>> delete(@PathVariable Long id) {
        return Result.ok(productService.delete(id, AuthContext.getUserId()));
    }
}