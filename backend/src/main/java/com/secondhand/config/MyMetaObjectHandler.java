package com.secondhand.config;

import com.baomidou.mybatisplus.core.handlers.MetaObjectHandler;
import com.secondhand.common.Times;
import org.apache.ibatis.reflection.MetaObject;
import org.springframework.stereotype.Component;

/** 自动填充 created_at / updated_at（UTC 朴素时间）。 */
@Component
public class MyMetaObjectHandler implements MetaObjectHandler {

    @Override
    public void insertFill(MetaObject metaObject) {
        Object now = Times.nowUtc();
        if (metaObject.hasSetter("createdAt") && getFieldValByName("createdAt", metaObject) == null) {
            setFieldValByName("createdAt", now, metaObject);
        }
        if (metaObject.hasSetter("updatedAt") && getFieldValByName("updatedAt", metaObject) == null) {
            setFieldValByName("updatedAt", now, metaObject);
        }
        if (metaObject.hasSetter("eventTime") && getFieldValByName("eventTime", metaObject) == null) {
            setFieldValByName("eventTime", now, metaObject);
        }
    }

    @Override
    public void updateFill(MetaObject metaObject) {
        if (metaObject.hasSetter("updatedAt")) {
            setFieldValByName("updatedAt", Times.nowUtc(), metaObject);
        }
    }
}