package com.secondhand.dto;

import jakarta.validation.constraints.Size;
import lombok.Data;

@Data
public class ProfileRequest {

    @Size(max = 20, message = "昵称不能超过 20 个字符")
    private String nickname;
    @Size(max = 500, message = "头像地址过长")
    private String avatarUrl;
    @Size(max = 20, message = "手机号过长")
    private String phone;
}