package com.secondhand.controller;

import com.secondhand.common.AuthContext;
import com.secondhand.common.RequireLogin;
import com.secondhand.common.Result;
import com.secondhand.dto.MessageRequest;
import com.secondhand.service.MessageService;
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api")
public class MessageController {

    private final MessageService messageService;

    public MessageController(MessageService messageService) {
        this.messageService = messageService;
    }

    @GetMapping("/products/{productId}/messages")
    public Result<List<Map<String, Object>>> list(@PathVariable Long productId) {
        return Result.ok(messageService.listByProduct(productId));
    }

    @RequireLogin
    @PostMapping("/products/{productId}/messages")
    public Result<Map<String, Object>> post(@PathVariable Long productId, @Valid @RequestBody MessageRequest req) {
        return Result.ok(messageService.post(AuthContext.getUserId(), productId, req));
    }

    @RequireLogin
    @GetMapping("/messages/inbox")
    public Result<List<Map<String, Object>>> inbox() {
        return Result.ok(messageService.inbox(AuthContext.getUserId()));
    }

    @RequireLogin
    @GetMapping("/messages/unread-count")
    public Result<Map<String, Object>> unreadCount() {
        return Result.ok(messageService.unreadCount(AuthContext.getUserId()));
    }
}