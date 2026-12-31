package com.secondhand.service;

import com.secondhand.common.BusinessException;
import com.secondhand.config.AppProperties;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import org.springframework.web.multipart.MultipartFile;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

@Slf4j
@Service
public class LocalFileStorageService implements FileStorageService {

    public static final long MAX_IMAGE_SIZE = 5 * 1024 * 1024; // 5MB（与规格书一致）

    private static final Map<String, String> MIME_EXT = Map.of(
            "image/jpeg", ".jpg", "image/png", ".png", "image/webp", ".webp",
            "image/gif", ".gif", "image/bmp", ".bmp");
    private static final Set<String> ALLOWED_EXT = Set.of(".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif");

    private final Path uploadsRoot;

    public LocalFileStorageService(AppProperties props) {
        this.uploadsRoot = Path.of(props.getUploadsDir()).toAbsolutePath().normalize();
        try {
            Files.createDirectories(uploadsRoot.resolve("images"));
            Files.createDirectories(uploadsRoot.resolve("avatars"));
        } catch (IOException e) {
            throw new IllegalStateException("无法创建上传目录: " + uploadsRoot, e);
        }
    }

    @Override
    public String[] save(MultipartFile file, String kind, long maxSize) {
        if (file == null || file.isEmpty()) {
            throw BusinessException.param("上传文件为空");
        }
        if (file.getSize() > maxSize) {
            throw BusinessException.param("图片大小不能超过 " + (maxSize / 1024 / 1024) + "MB");
        }
        byte[] data;
        try {
            data = file.getBytes();
        } catch (IOException e) {
            throw BusinessException.param("读取上传文件失败");
        }
        String ext = extensionOf(file.getOriginalFilename());
        if (!ALLOWED_EXT.contains(ext)) {
            String ct = file.getContentType() == null ? "" : file.getContentType().toLowerCase(Locale.ROOT);
            ext = MIME_EXT.getOrDefault(ct, "");
        }
        if (!ALLOWED_EXT.contains(ext)) {
            throw BusinessException.param("仅支持 jpg/jpeg/png/webp/bmp/gif 格式的图片");
        }
        if (!looksLikeImage(data)) {
            throw BusinessException.param("文件内容不是有效图片");
        }
        String folder = "avatars".equals(kind) ? "avatars" : "images";
        String name = UUID.randomUUID().toString().replace("-", "") + ext;
        Path target = uploadsRoot.resolve(folder).resolve(name);
        try {
            Files.write(target, data);
        } catch (IOException e) {
            throw new BusinessException(50001, "保存图片失败");
        }
        return new String[]{"/uploads/" + folder + "/" + name, target.toAbsolutePath().toString()};
    }

    @Override
    public void delete(String urlPath) {
        if (urlPath == null || !urlPath.startsWith("/uploads/")) {
            return;
        }
        try {
            Path target = uploadsRoot.resolve(urlPath.substring("/uploads/".length())).normalize();
            if (target.startsWith(uploadsRoot) && Files.isRegularFile(target)) {
                Files.deleteIfExists(target);
            }
        } catch (Exception e) {
            log.warn("删除本地图片失败 {}: {}", urlPath, e.getMessage());
        }
    }

    private static String extensionOf(String filename) {
        if (filename == null) {
            return "";
        }
        int dot = filename.lastIndexOf('.');
        return dot < 0 ? "" : filename.substring(dot).toLowerCase(Locale.ROOT);
    }

    private static boolean looksLikeImage(byte[] d) {
        if (d.length >= 3 && (d[0] & 0xFF) == 0xFF && (d[1] & 0xFF) == 0xD8 && (d[2] & 0xFF) == 0xFF) {
            return true;
        }
        if (d.length >= 8 && (d[0] & 0xFF) == 0x89 && d[1] == 'P' && d[2] == 'N' && d[3] == 'G') {
            return true;
        }
        if (d.length >= 12 && d[0] == 'R' && d[1] == 'I' && d[2] == 'F' && d[3] == 'F'
                && d[8] == 'W' && d[9] == 'E' && d[10] == 'B' && d[11] == 'P') {
            return true;
        }
        if (d.length >= 6 && d[0] == 'G' && d[1] == 'I' && d[2] == 'F') {
            return true;
        }
        return d.length >= 2 && d[0] == 'B' && d[1] == 'M';
    }
}