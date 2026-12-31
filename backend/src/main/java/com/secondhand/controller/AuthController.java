package com.secondhand.controller;

import com.secondhand.common.AuthContext;
import com.secondhand.common.RequireLogin;
import com.secondhand.common.Result;
import com.secondhand.dto.LoginRequest;
import com.secondhand.dto.PasswordRequest;
import com.secondhand.dto.ProfileRequest;
import com.secondhand.dto.RegisterRequest;
import com.secondhand.service.AuthService;
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

import java.util.Map;

@RestController
@RequestMapping("/api/auth")
public class AuthController {

    private final AuthService authService;

    public AuthController(AuthService authService) {
        this.authService = authService;
    }

    @PostMapping("/register")
    public Result<Map<String, Object>> register(@Valid @RequestBody RegisterRequest req) {
        return Result.ok(authService.register(req));
    }

    @PostMapping("/login")
    public Result<Map<String, Object>> login(@Valid @RequestBody LoginRequest req) {
        return Result.ok(authService.login(req));
    }

    @RequireLogin
    @GetMapping("/me")
    public Result<Map<String, Object>> me() {
        return Result.ok(com.secondhand.common.Vo.userVo(authService.requireUser(AuthContext.getUserId())));
    }

    @RequireLogin
    @PutMapping("/profile")
    public Result<Map<String, Object>> updateProfile(@Valid @RequestBody ProfileRequest req) {
        return Result.ok(authService.updateProfile(AuthContext.getUserId(), req));
    }

    @RequireLogin
    @PutMapping("/password")
    public Result<Map<String, Object>> changePassword(@Valid @RequestBody PasswordRequest req) {
        return Result.ok(authService.changePassword(AuthContext.getUserId(), req));
    }

    @RequireLogin
    @PostMapping("/avatar")
    public Result<Map<String, Object>> uploadAvatar(@RequestParam("file") MultipartFile file) {
        return Result.ok(authService.uploadAvatar(AuthContext.getUserId(), file));
    }
}