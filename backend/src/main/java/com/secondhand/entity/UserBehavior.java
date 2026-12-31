package com.secondhand.entity;

import com.baomidou.mybatisplus.annotation.FieldFill;
import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableField;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.time.LocalDateTime;

@Data
@TableName("user_behaviors")
public class UserBehavior {

    @TableId(type = IdType.AUTO)
    private Long id;
    private Long userId;
    private String sessionId;
    private Long productId;
    private String eventType;
    private String sourcePage;
    private String searchKeyword;
    private String requestId;
    private Integer durationMs;
    @TableField(fill = FieldFill.INSERT)
    private LocalDateTime eventTime;
}