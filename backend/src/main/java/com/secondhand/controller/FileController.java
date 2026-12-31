package com.secondhand.controller;

import com.secondhand.common.RequireLogin;
import com.secondhand.common.Result;
import com.secondhand.service.FileStorageService;
import com.secondhand.service.LocalFileStorageService;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

import java.util.LinkedHashMap;
import java.util.Map;

@RestController
@RequestMapping("/api/files")
public class FileController {

    private final FileStorageService fileStorageService;

    public FileController(FileStorageService fileStorageService) {
        this.fileStorageService = fileStorageService;
    }

    @RequireLogin
    @PostMapping("/upload")
    public Result<Map<String, Object>> upload(@RequestParam("file") MultipartFile file) {
        String[] saved = fileStorageService.save(file, "images", LocalFileStorageService.MAX_IMAGE_SIZE);
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("url", saved[0]);
        m.put("path", saved[1]);
        return Result.ok(m);
    }
}