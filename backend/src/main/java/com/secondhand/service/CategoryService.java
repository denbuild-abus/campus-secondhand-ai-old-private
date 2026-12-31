package com.secondhand.service;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.secondhand.common.Vo;
import com.secondhand.entity.Category;
import com.secondhand.mapper.CategoryMapper;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

@Service
public class CategoryService {

    private final CategoryMapper categoryMapper;

    public CategoryService(CategoryMapper categoryMapper) {
        this.categoryMapper = categoryMapper;
    }

    @Cacheable("categories")
    public List<Map<String, Object>> listVo() {
        List<Category> rows = categoryMapper.selectList(new LambdaQueryWrapper<Category>()
                .orderByAsc(Category::getSortOrder).orderByAsc(Category::getId));
        List<Map<String, Object>> result = new ArrayList<>();
        for (Category c : rows) {
            result.add(Vo.categoryVo(c));
        }
        return result;
    }

    public Map<Long, String> nameMap() {
        Map<Long, String> map = new LinkedHashMap<>();
        for (Category c : categoryMapper.selectList(null)) {
            map.put(c.getId(), c.getName());
        }
        return map;
    }

    public String nameOf(Long id) {
        if (id == null) {
            return "";
        }
        Category c = categoryMapper.selectById(id);
        return c == null ? "" : c.getName();
    }
}