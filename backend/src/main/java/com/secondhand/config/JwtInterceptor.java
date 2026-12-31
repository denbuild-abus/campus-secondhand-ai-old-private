package com.secondhand.config;

import com.secondhand.common.AuthContext;
import com.secondhand.common.BusinessException;
import com.secondhand.common.RequireLogin;
import com.secondhand.entity.User;
import com.secondhand.mapper.UserMapper;
import io.jsonwebtoken.Claims;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.stereotype.Component;
import org.springframework.web.method.HandlerMethod;
import org.springframework.web.servlet.HandlerInterceptor;

/**
 * JWT 鉴权拦截器：
 *  - 所有 /api/** 都尝试解析 Token（公开接口也可携带 Token 以识别用户）；
 *  - 标注 @RequireLogin 的接口未登录时返回 40101。
 */
@Component
public class JwtInterceptor implements HandlerInterceptor {

    private final JwtUtil jwtUtil;
    private final UserMapper userMapper;

    public JwtInterceptor(JwtUtil jwtUtil, UserMapper userMapper) {
        this.jwtUtil = jwtUtil;
        this.userMapper = userMapper;
    }

    @Override
    public boolean preHandle(HttpServletRequest request, HttpServletResponse response, Object handler) {
        AuthContext.clear();
        if ("OPTIONS".equalsIgnoreCase(request.getMethod())) {
            return true;
        }
        String token = extractToken(request);
        Long userId = null;
        if (token != null) {
            Claims claims = jwtUtil.parse(token);
            if (claims != null) {
                Object uid = claims.get("uid");
                if (uid instanceof Number n) {
                    userId = n.longValue();
                } else if (claims.getSubject() != null) {
                    try {
                        userId = Long.parseLong(claims.getSubject());
                    } catch (NumberFormatException ignored) {
                    }
                }
            }
        }
        if (userId != null) {
            User user = userMapper.selectById(userId);
            if (user != null && user.getStatus() != null && user.getStatus() == 1) {
                AuthContext.setUserId(userId);
            }
        }
        boolean needLogin = false;
        if (handler instanceof HandlerMethod hm) {
            needLogin = hm.hasMethodAnnotation(RequireLogin.class)
                    || hm.getBeanType().isAnnotationPresent(RequireLogin.class);
        }
        if (needLogin && AuthContext.getUserId() == null) {
            String raw = extractToken(request);
            if (raw == null) {
                throw BusinessException.unauthorized("未登录或登录已过期");
            }
            throw BusinessException.unauthorized("登录已过期，请重新登录");
        }
        return true;
    }

    @Override
    public void afterCompletion(HttpServletRequest request, HttpServletResponse response, Object handler, Exception ex) {
        AuthContext.clear();
    }

    private String extractToken(HttpServletRequest request) {
        String auth = request.getHeader("Authorization");
        if (auth != null && auth.toLowerCase().startsWith("bearer ")) {
            String t = auth.substring(7).trim();
            return t.isEmpty() ? null : t;
        }
        String t = request.getParameter("token");
        return (t == null || t.isBlank()) ? null : t.trim();
    }
}