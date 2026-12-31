package com.secondhand.config;

import io.jsonwebtoken.Claims;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

/**
 * JwtUtil 单元测试：签发/解析、篡改拒绝、密钥长度校验、过期 Token。
 */
class JwtUtilTest {

    private static final String SECRET = "unit-test-secret-0123456789-abcdefghijklmnopqrstuvwxyz";

    private JwtUtil newJwt(int expireHours) {
        AppProperties props = new AppProperties();
        props.getJwt().setSecret(SECRET);
        props.getJwt().setExpireHours(expireHours);
        return new JwtUtil(props);
    }

    @Test
    @DisplayName("签发的 Token 可被解析且包含用户 id 与用户名")
    void createAndParse() {
        JwtUtil jwt = newJwt(2);
        String token = jwt.createToken(7L, "student");
        assertThat(token).isNotBlank().contains(".");

        Claims claims = jwt.parse(token);
        assertThat(claims).isNotNull();
        assertThat(claims.getSubject()).isEqualTo("7");
        assertThat(((Number) claims.get("uid")).longValue()).isEqualTo(7L);
        assertThat(claims.get("username")).isEqualTo("student");
        assertThat(claims.getExpiration()).isAfter(claims.getIssuedAt());
    }

    @Test
    @DisplayName("被篡改的 Token 解析返回 null")
    void tamperedTokenReturnsNull() {
        JwtUtil jwt = newJwt(2);
        String token = jwt.createToken(1L, "buyer");
        String tampered = token.substring(0, token.length() - 2) + "xx";
        assertThat(jwt.parse(tampered)).isNull();
        assertThat(jwt.parse("not-a-jwt")).isNull();
        assertThat(jwt.parse("")).isNull();
    }

    @Test
    @DisplayName("不同密钥签发的 Token 不能通过校验")
    void otherSecretRejected() {
        JwtUtil issuer = newJwt(2);
        AppProperties other = new AppProperties();
        other.getJwt().setSecret("another-secret-0123456789-abcdefghijklmnopqrstuvwxyz");
        other.getJwt().setExpireHours(2);
        JwtUtil verifier = new JwtUtil(other);

        String token = issuer.createToken(1L, "student");
        assertThat(verifier.parse(token)).isNull();
    }

    @Test
    @DisplayName("已过期的 Token 解析返回 null")
    void expiredTokenReturnsNull() {
        AppProperties props = new AppProperties();
        props.getJwt().setSecret(SECRET);
        props.getJwt().setExpireHours(-1);
        JwtUtil expiredJwt = new JwtUtil(props);

        String token = expiredJwt.createToken(1L, "student");
        assertThat(expiredJwt.parse(token)).isNull();
    }

    @Test
    @DisplayName("密钥长度不足 32 字节时快速失败")
    void shortSecretRejected() {
        AppProperties props = new AppProperties();
        props.getJwt().setSecret("too-short");
        assertThatThrownBy(() -> new JwtUtil(props))
                .isInstanceOf(IllegalStateException.class)
                .hasMessageContaining("JWT_SECRET");
    }
}