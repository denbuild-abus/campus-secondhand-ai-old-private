package com.secondhand.controller;

import com.secondhand.common.Result;
import com.secondhand.service.BehaviorService;
import com.fasterxml.jackson.databind.JsonNode;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.LinkedHashMap;
import java.util.Map;

@RestController
@RequestMapping("/api/behaviors")
public class BehaviorController {

    private final BehaviorService behaviorService;

    public BehaviorController(BehaviorService behaviorService) {
        this.behaviorService = behaviorService;
    }

    /** 支持单条对象或数组批量上报 EXPOSE/CLICK/VIEW/SEARCH 等行为事件。 */
    @PostMapping
    public Result<Map<String, Object>> track(@RequestBody JsonNode body) {
        int accepted = behaviorService.ingest(body);
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("accepted", accepted);
        return Result.ok(m);
    }
}