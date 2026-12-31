package com.secondhand.config;

import lombok.Data;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.stereotype.Component;

@Data
@Component
@ConfigurationProperties(prefix = "secondhand")
public class AppProperties {

    private Jwt jwt = new Jwt();
    private String uploadsDir = "./uploads";
    private String corsOrigins = "*";
    private Ai ai = new Ai();
    private long vectorSyncIntervalMs = 15000;

    @Data
    public static class Jwt {
        private String secret;
        private int expireHours = 168;
    }

    @Data
    public static class Ai {
        private boolean enabled = true;
        private String baseUrl = "http://127.0.0.1:8000";
        private long searchTimeoutMs = 5000;
        private long imageTimeoutMs = 8000;
        private long recommendTimeoutMs = 2500;
        private long copyTimeoutMs = 55000;
        private long vectorTimeoutMs = 5000;
    }
}