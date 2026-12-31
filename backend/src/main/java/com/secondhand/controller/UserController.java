package com.secondhand.controller;

import com.secondhand.common.AuthContext;
import com.secondhand.common.RequireLogin;
import com.secondhand.common.Result;
import com.secondhand.service.ProductService;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;
import java.util.Map;

@RequireLogin
@RestController
@RequestMapping("/api/users/me")
public class UserController {

    private final ProductService productService;

    public UserController(ProductService productService) {
        this.productService = productService;
    }

    @GetMapping("/products")
    public Result<List<Map<String, Object>>> myProducts(@RequestParam(required = false) String status) {
        return Result.ok(productService.myProducts(AuthContext.getUserId(), status));
    }

    @GetMapping("/favorites")
    public Result<List<Map<String, Object>>> myFavorites() {
        return Result.ok(productService.myFavorites(AuthContext.getUserId()));
    }

    @GetMapping("/history")
    public Result<List<Map<String, Object>>> myHistory() {
        return Result.ok(productService.myHistory(AuthContext.getUserId()));
    }
}