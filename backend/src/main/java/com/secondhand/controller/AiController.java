package com.secondhand.controller;

import com.secondhand.common.AuthContext;
import com.secondhand.common.BusinessException;
import com.secondhand.common.RequireLogin;
import com.secondhand.common.Result;
import com.secondhand.service.CopyService;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

import java.io.IOException;
import java.util.Map;

@RestController
@RequestMapping("/api/ai")
public class AiController {

    private final CopyService copyService;

    public AiController(CopyService copyService) {
        this.copyService = copyService;
    }

    @RequireLogin
    @PostMapping("/generate-copy")
    public Result<Map<String, Object>> generateCopy(
            @RequestParam(value = "file", required = false) MultipartFile file,
            @RequestParam(required = false) String imageUrl,
            @RequestParam(required = false, defaultValue = "简洁") String style,
            @RequestParam(required = false) String hint,
            @RequestParam(required = false) String categoryHint,
            @RequestParam(required = false) String conditionHint) {
        byte[] bytes = null;
        String filename = null;
        String contentType = null;
        if (file != null && !file.isEmpty()) {
            try {
                bytes = file.getBytes();
            } catch (IOException e) {
                throw BusinessException.param("读取上传图片失败");
            }
            filename = file.getOriginalFilename();
            contentType = file.getContentType();
        }
        return Result.ok(copyService.generate(AuthContext.getUserId(), bytes, filename, contentType,
                imageUrl, style, hint, categoryHint, conditionHint));
    }
}