package com.secondhand.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import lombok.Data;

@Data
public class MessageRequest {

    @NotBlank(message = "留言内容不能为空")
    @Size(max = 500, message = "留言内容不能超过 500 个字符")
    private String content;

    /** 回复某条留言时传入父留言 ID */
    private Long parentId;
}