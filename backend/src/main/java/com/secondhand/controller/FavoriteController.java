package com.secondhand.controller;

import com.secondhand.common.AuthContext;
import com.secondhand.common.RequireLogin;
import com.secondhand.common.Result;
import com.secondhand.service.FavoriteService;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.Map;

@RestController
@RequestMapping("/api/favorites")
public class FavoriteController {

    private final FavoriteService favoriteService;

    public FavoriteController(FavoriteService favoriteService) {
        this.favoriteService = favoriteService;
    }

    @RequireLogin
    @PostMapping("/{productId}")
    public Result<Map<String, Object>> add(@PathVariable Long productId) {
        return Result.ok(favoriteService.add(AuthContext.getUserId(), productId));
    }

    @RequireLogin
    @DeleteMapping("/{productId}")
    public Result<Map<String, Object>> remove(@PathVariable Long productId) {
        return Result.ok(favoriteService.remove(AuthContext.getUserId(), productId));
    }
}