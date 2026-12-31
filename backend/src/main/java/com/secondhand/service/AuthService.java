package com.secondhand.service;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.secondhand.common.BusinessException;
import com.secondhand.common.Times;
import com.secondhand.common.Vo;
import com.secondhand.config.JwtUtil;
import com.secondhand.dto.LoginRequest;
import com.secondhand.dto.PasswordRequest;
import com.secondhand.dto.ProfileRequest;
import com.secondhand.dto.RegisterRequest;
import com.secondhand.entity.User;
import com.secondhand.mapper.UserMapper;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.web.multipart.MultipartFile;

import java.util.LinkedHashMap;
import java.util.Map;

@Service
public class AuthService {

    private final UserMapper userMapper;
    private final JwtUtil jwtUtil;
    private final FileStorageService fileStorageService;
    private final BCryptPasswordEncoder encoder = new BCryptPasswordEncoder(10);

    public AuthService(UserMapper userMapper, JwtUtil jwtUtil, FileStorageService fileStorageService) {
        this.userMapper = userMapper;
        this.jwtUtil = jwtUtil;
        this.fileStorageService = fileStorageService;
    }

    public User requireUser(Long userId) {
        User user = userId == null ? null : userMapper.selectById(userId);
        if (user == null || user.getStatus() == null || user.getStatus() != 1) {
            throw BusinessException.unauthorized("用户不存在或已被禁用");
        }
        return user;
    }

    public Map<String, Object> register(RegisterRequest req) {
        String username = req.getUsername().trim();
        Long exists = userMapper.selectCount(new LambdaQueryWrapper<User>()
                .apply("LOWER(username) = LOWER({0})", username));
        if (exists != null && exists > 0) {
            throw BusinessException.param("用户名已存在");
        }
        String nickname = req.getNickname() == null ? "" : req.getNickname().trim();
        if (nickname.isEmpty()) {
            nickname = username;
        }
        if (nickname.length() > 20) {
            throw BusinessException.param("昵称不能超过 20 个字符");
        }
        User user = new User();
        user.setUsername(username);
        user.setPasswordHash(encoder.encode(req.getPassword()));
        user.setNickname(nickname);
        user.setRole("USER");
        user.setStatus(1);
        user.setCreatedAt(Times.nowUtc());
        user.setUpdatedAt(Times.nowUtc());
        userMapper.insert(user);
        return authResult(user);
    }

    public Map<String, Object> login(LoginRequest req) {
        String username = req.getUsername() == null ? "" : req.getUsername().trim();
        User user = userMapper.selectOne(new LambdaQueryWrapper<User>()
                .apply("LOWER(username) = LOWER({0})", username).last("LIMIT 1"));
        if (user == null || !encoder.matches(req.getPassword(), user.getPasswordHash())) {
            throw BusinessException.unauthorized("用户名或密码错误");
        }
        if (user.getStatus() == null || user.getStatus() != 1) {
            throw BusinessException.unauthorized("账号已被禁用，请联系管理员");
        }
        return authResult(user);
    }

    private Map<String, Object> authResult(User user) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("token", jwtUtil.createToken(user.getId(), user.getUsername()));
        m.put("user", Vo.userVo(user));
        return m;
    }

    public Map<String, Object> updateProfile(Long userId, ProfileRequest req) {
        User user = requireUser(userId);
        if (req.getNickname() != null) {
            String nickname = req.getNickname().trim();
            if (nickname.isEmpty()) {
                throw BusinessException.param("昵称不能为空");
            }
            user.setNickname(nickname);
        }
        if (req.getAvatarUrl() != null) {
            user.setAvatarUrl(req.getAvatarUrl().trim());
        }
        if (req.getPhone() != null) {
            user.setPhone(req.getPhone().trim());
        }
        user.setUpdatedAt(Times.nowUtc());
        userMapper.updateById(user);
        return Vo.userVo(user);
    }

    public Map<String, Object> changePassword(Long userId, PasswordRequest req) {
        User user = requireUser(userId);
        if (!encoder.matches(req.getOldPassword(), user.getPasswordHash())) {
            throw BusinessException.param("原密码不正确");
        }
        if (req.getOldPassword().equals(req.getNewPassword())) {
            throw BusinessException.param("新密码不能与原密码相同");
        }
        user.setPasswordHash(encoder.encode(req.getNewPassword()));
        user.setUpdatedAt(Times.nowUtc());
        userMapper.updateById(user);
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("updated", true);
        return m;
    }

    public Map<String, Object> uploadAvatar(Long userId, MultipartFile file) {
        User user = requireUser(userId);
        String[] saved = fileStorageService.save(file, "avatars", LocalFileStorageService.MAX_IMAGE_SIZE);
        String old = user.getAvatarUrl();
        user.setAvatarUrl(saved[0]);
        user.setUpdatedAt(Times.nowUtc());
        userMapper.updateById(user);
        if (old != null && old.startsWith("/uploads/avatars/")) {
            fileStorageService.delete(old);
        }
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("avatarUrl", saved[0]);
        return m;
    }
}