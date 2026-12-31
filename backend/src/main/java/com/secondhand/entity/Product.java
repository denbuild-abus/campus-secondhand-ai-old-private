package com.secondhand.entity;

import com.baomidou.mybatisplus.annotation.FieldFill;
import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableField;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.math.BigDecimal;
import java.time.LocalDateTime;

@Data
@TableName("products")
public class Product {

    @TableId(type = IdType.AUTO)
    private Long id;
    private Long sellerId;
    private Long categoryId;
    private String title;
    private String description;
    private String aiGeneratedTitle;
    private String aiGeneratedDescription;
    private BigDecimal price;
    private String conditionLevel;
    private String brand;
    private String coverImageUrl;
    /** JSON 数组文本，例如 ["/uploads/images/a.jpg"] */
    private String imageUrls;
    private String status;
    private Integer viewCount;
    private Integer favoriteCount;
    private Integer messageCount;
    private Integer vectorSynced;
    @TableField(fill = FieldFill.INSERT)
    private LocalDateTime createdAt;
    @TableField(fill = FieldFill.INSERT_UPDATE)
    private LocalDateTime updatedAt;
}