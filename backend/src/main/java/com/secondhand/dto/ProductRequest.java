package com.secondhand.dto;

import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import lombok.Data;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;

@Data
public class ProductRequest {

    @NotBlank(message = "标题不能为空")
    @Size(min = 2, max = 120, message = "标题长度需为 2-120 个字符")
    private String title;

    @Size(max = 3000, message = "描述不能超过 3000 个字符")
    private String description;

    @NotNull(message = "价格不能为空")
    @DecimalMin(value = "0.01", message = "价格必须大于 0")
    private BigDecimal price;

    @NotNull(message = "请选择商品分类")
    private Long categoryId;

    private String conditionLevel;

    @Size(max = 60, message = "品牌不能超过 60 个字符")
    private String brand;

    private List<String> imageUrls = new ArrayList<>();

    private String aiGeneratedTitle;
    private String aiGeneratedDescription;
}