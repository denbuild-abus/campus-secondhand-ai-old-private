package com.secondhand.service;

import com.secondhand.common.BusinessException;
import com.secondhand.config.AppProperties;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.mock.web.MockMultipartFile;

import javax.imageio.ImageIO;
import java.awt.Color;
import java.awt.Graphics2D;
import java.awt.image.BufferedImage;
import java.io.ByteArrayOutputStream;
import java.nio.file.Files;
import java.nio.file.Path;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

/**
 * LocalFileStorageService 单元测试：真实图片落盘、扩展名/魔数校验、大小限制、头像目录、删除。
 */
class LocalFileStorageServiceTest {

    @TempDir
    Path tempDir;

    private LocalFileStorageService storage;

    @BeforeEach
    void setUp() {
        AppProperties props = new AppProperties();
        props.setUploadsDir(tempDir.toString());
        storage = new LocalFileStorageService(props);
    }

    private static byte[] realPngBytes() throws Exception {
        BufferedImage img = new BufferedImage(16, 16, BufferedImage.TYPE_INT_RGB);
        Graphics2D g = img.createGraphics();
        g.setColor(new Color(15, 138, 104));
        g.fillRect(0, 0, 16, 16);
        g.dispose();
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        ImageIO.write(img, "png", out);
        return out.toByteArray();
    }

    @Test
    @DisplayName("合法 PNG 保存成功：返回 /uploads/images 路径且文件真实落盘")
    void saveValidPng() throws Exception {
        byte[] bytes = realPngBytes();
        MockMultipartFile file = new MockMultipartFile("file", "sample.png", "image/png", bytes);

        String[] saved = storage.save(file, "images", LocalFileStorageService.MAX_IMAGE_SIZE);

        assertThat(saved[0]).startsWith("/uploads/images/").endsWith(".png");
        Path onDisk = Path.of(saved[1]);
        assertThat(onDisk).exists();
        assertThat(Files.readAllBytes(onDisk)).isEqualTo(bytes);
        assertThat(onDisk.getParent()).isEqualTo(tempDir.toAbsolutePath().normalize().resolve("images"));
    }

    @Test
    @DisplayName("头像保存到 /uploads/avatars 目录")
    void saveAvatar() throws Exception {
        MockMultipartFile file = new MockMultipartFile("file", "me.png", "image/png", realPngBytes());
        String[] saved = storage.save(file, "avatars", LocalFileStorageService.MAX_IMAGE_SIZE);
        assertThat(saved[0]).startsWith("/uploads/avatars/");
        assertThat(Path.of(saved[1]).getParent().getFileName().toString()).isEqualTo("avatars");
    }

    @Test
    @DisplayName("伪装成 png 的文本文件被魔数校验拒绝（40001）")
    void rejectFakeImageByMagicNumber() {
        MockMultipartFile fake = new MockMultipartFile("file", "hack.png", "image/png",
                "this is not an image".getBytes());
        assertThatThrownBy(() -> storage.save(fake, "images", LocalFileStorageService.MAX_IMAGE_SIZE))
                .isInstanceOf(BusinessException.class)
                .hasMessageContaining("不是有效图片")
                .extracting(e -> ((BusinessException) e).getCode())
                .isEqualTo(40001);
    }

    @Test
    @DisplayName("不支持的扩展名与 MIME 被拒绝")
    void rejectUnsupportedType() {
        MockMultipartFile txt = new MockMultipartFile("file", "note.txt", "text/plain", "hello".getBytes());
        assertThatThrownBy(() -> storage.save(txt, "images", LocalFileStorageService.MAX_IMAGE_SIZE))
                .isInstanceOf(BusinessException.class)
                .hasMessageContaining("仅支持");
    }

    @Test
    @DisplayName("空文件与超过大小限制的文件被拒绝")
    void rejectEmptyAndOversize() {
        MockMultipartFile empty = new MockMultipartFile("file", "empty.png", "image/png", new byte[0]);
        assertThatThrownBy(() -> storage.save(empty, "images", LocalFileStorageService.MAX_IMAGE_SIZE))
                .isInstanceOf(BusinessException.class)
                .hasMessageContaining("上传文件为空");

        byte[] oversize = new byte[(int) LocalFileStorageService.MAX_IMAGE_SIZE + 1];
        MockMultipartFile big = new MockMultipartFile("file", "big.png", "image/png", oversize);
        assertThatThrownBy(() -> storage.save(big, "images", LocalFileStorageService.MAX_IMAGE_SIZE))
                .isInstanceOf(BusinessException.class)
                .hasMessageContaining("不能超过");
    }

    @Test
    @DisplayName("delete 删除已保存文件；非法路径与越界路径被安全忽略")
    void deleteSavedFileAndIgnoreUnsafePaths() throws Exception {
        MockMultipartFile file = new MockMultipartFile("file", "to-delete.png", "image/png", realPngBytes());
        String[] saved = storage.save(file, "images", LocalFileStorageService.MAX_IMAGE_SIZE);
        Path onDisk = Path.of(saved[1]);
        assertThat(onDisk).exists();

        storage.delete(saved[0]);
        assertThat(onDisk).doesNotExist();

        storage.delete(null);
        storage.delete("/etc/passwd");
        storage.delete("http://evil.example.com/a.png");
        storage.delete("/uploads/../../outside.txt");
        // 没有抛异常即通过；再删一次不存在的文件也应静默
        storage.delete(saved[0]);
    }
}