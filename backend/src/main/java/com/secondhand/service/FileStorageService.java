package com.secondhand.service;

import org.springframework.web.multipart.MultipartFile;

/** 对象存储抽象：默认本地磁盘实现，预留 MinIO 扩展。 */
public interface FileStorageService {

    /**
     * 保存上传文件。
     *
     * @param file    上传文件
     * @param kind    images / avatars
     * @param maxSize 最大字节数
     * @return [url, absolutePath]，url 形如 /uploads/images/xxx.jpg
     */
    String[] save(MultipartFile file, String kind, long maxSize);

    /** 删除 /uploads/... 对应的本地文件（带路径越界校验）。 */
    void delete(String urlPath);
}