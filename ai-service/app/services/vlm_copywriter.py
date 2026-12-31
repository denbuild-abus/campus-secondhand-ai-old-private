"""多模态大模型文案生成（OpenAI 兼容协议）+ 结构化规则降级。

调用：POST {VLM_BASE_URL}/chat/completions，model=VLM_MODEL，messages 中含 image_url(data:image/...;base64,...)。
未配置 VLM_API_KEY 或请求失败（超时 20s、重试 1 次）时降级为结构化规则文案，并返回 degraded=True。
"""
from __future__ import annotations

import base64
import colorsys
import io
import json
import re
import time
from typing import Any

import httpx
import numpy as np
from PIL import Image

CATEGORY_HINTS: list[tuple[str, list[str]]] = [
    ("数码电子", ["数码", "电子", "手机", "iphone", "ipad", "平板", "笔记本", "电脑", "macbook", "耳机", "airpods", "相机", "键盘", "鼠标", "手表", "游戏机", "switch", "音响", "音箱", "充电", "显示器", "u盘", "硬盘", "数码配件", "手机壳", "数据线", "台灯"]),
    ("图书教材", ["书", "教材", "课本", "考研", "英语", "四级", "六级", "小说", "图书", "习题", "笔记", "单词", "专业书"]),
    ("服饰鞋包", ["衣", "外套", "卫衣", "羽绒服", "大衣", "衬衫", "裙", "裤", "鞋", "靴", "包", "背包", "帽子", "围巾", "行李箱", "帆布"]),
    ("生活家居", ["台灯", "水杯", "保温杯", "收纳", "床", "枕", "被", "毯", "锅", "厨", "吹风机", "摆件", "香薰", "镜子", "碗", "餐具", "家居", "日用"]),
    ("运动户外", ["瑜伽", "健身", "哑铃", "羽毛球", "球拍", "篮球", "足球", "自行车", "单车", "帐篷", "露营", "登山", "跳绳", "滑板", "跑步机", "运动"]),
    ("美妆个护", ["口红", "粉底", "面膜", "香水", "防晒", "眼影", "化妆刷", "洗面奶", "护手霜", "精华", "面霜", "卸妆", "美妆", "护肤", "化妆品"]),
    ("乐器文玩", ["吉他", "口琴", "电子琴", "钢琴", "笛子", "葫芦丝", "手串", "文玩", "紫砂", "茶叶", "茶具", "书法", "毛笔", "乐器", "尤克里里"]),
    ("其他闲置", ["玩具", "乐高", "积木", "拼图", "模型", "手办", "文具", "钢笔", "宠物", "雨伞", "其他", "闲置"]),
]

CONDITION_OPTIONS = ["全新", "99新", "95新", "9成新", "8成新及以下"]

STYLE_DESC = {
    "简洁": "一句话讲清物品与成色，适合快速发布。",
    "种草": "突出亮点与使用体验，语气活泼，适合吸引同好。",
    "成色详述": "重点描述成色、使用痕迹与附件情况，适合高客单价商品。",
}

PROMPT_SYSTEM = (
    "你是一名二手交易平台的资深文案编辑。请根据用户上传的商品图片，判断商品品类与成色，"
    "输出严格 JSON（不要 markdown 代码块、不要多余解释），字段：\n"
    '{"title": "15-30字标题", "description": "80-160字描述，突出外观成色、适用场景与亮点，避免夸大虚假承诺", '
    '"suggested_category": "数码电子|图书教材|服饰鞋包|生活家居|运动户外|美妆个护|乐器文玩|其他闲置 之一", '
    '"suggested_condition": "全新|99新|95新|9成新|8成新及以下 之一"}'
)

STYLE_PROMPT = {
    "简洁": "文案风格：简洁直接，信息密度高。",
    "种草": "文案风格：小红书种草风，适度使用 emoji，突出性价比与使用场景。",
    "成色详述": "文案风格：成色详述，客观描述外观、使用痕迹与附件情况，不夸大。",
}


# --------------------------------------------------------------------------- 图片分析
def _color_name(h: float, s: float, v: float) -> str:
    """h in [0,1), s/v in [0,1]."""
    if v < 0.18:
        return "黑"
    if s < 0.12:
        return "白" if v > 0.82 else "灰"
    deg = h * 360
    if deg < 15 or deg >= 345:
        return "红"
    if deg < 40:
        return "橙" if s > 0.55 and v > 0.55 else "棕"
    if deg < 68:
        return "黄"
    if deg < 160:
        return "绿"
    if deg < 200:
        return "青"
    if deg < 255:
        return "蓝"
    if deg < 290:
        return "紫"
    return "粉"


def analyze_image_features(image_bytes: bytes) -> dict[str, Any]:
    with Image.open(io.BytesIO(image_bytes)) as im:
        img = im.convert("RGB").resize((96, 96), Image.BILINEAR)
        w, h = im.size
    arr = np.asarray(img, dtype=np.float32) / 255.0
    # 去掉接近纯白/纯灰的背景像素后统计前景主色
    mx = arr.max(axis=2)
    mn = arr.min(axis=2)
    sat = np.where(mx > 1e-6, (mx - mn) / np.maximum(mx, 1e-6), 0)
    v = mx
    fg_mask = (sat > 0.22) & (v > 0.15)
    if fg_mask.sum() < 60:
        fg_mask = np.ones(mx.shape, dtype=bool)
    mean_rgb = arr[fg_mask].mean(axis=0)
    r, g, b = [float(x) for x in mean_rgb]
    hh, ss, vv = colorsys.rgb_to_hsv(r, g, b)
    # 亮度与对比度
    gray = arr[..., 0] * 0.299 + arr[..., 1] * 0.587 + arr[..., 2] * 0.114
    brightness = float(gray.mean())
    contrast = float(gray.std())
    gx = np.abs(np.diff(gray, axis=1)).mean()
    gy = np.abs(np.diff(gray, axis=0)).mean()
    edge = float(gx + gy)
    return {
        "color": _color_name(hh, ss, vv),
        "color_rgb": [round(r * 255), round(g * 255), round(b * 255)],
        "brightness": round(brightness, 3),
        "contrast": round(contrast, 3),
        "edge": round(edge, 4),
        "width": w,
        "height": h,
        "foreground_ratio": round(float(fg_mask.mean()), 3),
    }


def infer_category_from_text(text: str) -> str | None:
    t = (text or "").lower()
    if not t:
        return None
    best, best_hits = None, 0
    for cat, words in CATEGORY_HINTS:
        hits = sum(1 for w in words if w in t)
        if hits > best_hits:
            best, best_hits = cat, hits
    return best


# --------------------------------------------------------------------------- 规则降级文案
FALLBACK_TEMPLATES: dict[str, dict[str, str]] = {
    "数码电子": {
        "noun": "数码好物", "title": "{cond}{color}款{noun} 个人自用闲置 功能正常",
        "desc": "自用{color}款{noun}，成色约{cond}，外观{appearance}，功能正常无暗病。适合日常通勤、学习办公或影音娱乐场景，性价比高，诚心出可小刀，支持当面验货。",
    },
    "图书教材": {
        "noun": "正版教材", "title": "{cond}{color}封皮{noun} 重点已划 适合备考复习",
        "desc": "正版{noun}，整体成色{cond}，内页{appearance}，笔记清晰不影响阅读。适合在校生期末复习、考研备考或课外拓展使用，多本可打包优惠。",
    },
    "服饰鞋包": {
        "noun": "休闲单品", "title": "{cond}{color}系{noun} 百搭耐看 换季清理衣柜",
        "desc": "衣柜清理出的{noun}，{color}系百搭耐看，成色{cond}，面料{appearance}。适合日常通勤、校园穿搭或周末出游，尺码合适可私聊咨询细节，支持实拍。",
    },
    "生活家居": {
        "noun": "家居好物", "title": "{cond}{color}系{noun} 提升幸福感 宿舍出租屋适用",
        "desc": "{color}系{noun}，成色{cond}，外观{appearance}，已清洁消毒。适合宿舍、出租屋或居家使用，实用不占地，为生活增添一份舒适与仪式感。",
    },
    "运动户外": {
        "noun": "运动装备", "title": "{cond}{color}款{noun} 轻便好用 健身户外两相宜",
        "desc": "{color}款{noun}，成色{cond}，外观{appearance}，结构牢固。适合日常健身打卡、周末户外露营或朋友约球，入手即可开练，详情可留言咨询。",
    },
    "美妆个护": {
        "noun": "美妆好物", "title": "{cond}{color}调{noun} 闲置转手 日期新鲜可查",
        "desc": "{color}调{noun}，成色{cond}，瓶身{appearance}，保质期可查。适合日常通勤妆、约会补妆或学生党入门尝试，介意者慎拍，支持专柜验货。",
    },
    "乐器文玩": {
        "noun": "乐器文玩", "title": "{cond}{color}系{noun} 手感在线 闲置寻有缘人",
        "desc": "{color}系{noun}，成色{cond}，外观{appearance}，配件基本齐全。适合零基础入门、社团排练或业余休闲把玩，诚意出售，欢迎私信看细节图。",
    },
    "其他闲置": {
        "noun": "闲置好物", "title": "{cond}{color}系{noun} 九成以上新 超值转让",
        "desc": "个人闲置{noun}，整体成色{cond}，外观{appearance}，功能完好。适合日常自用或作为小礼物，价格实惠，同城可自提，外地可邮寄，欢迎咨询。",
    },
}


def _appearance_phrase(feats: dict[str, Any]) -> str:
    bright = feats.get("brightness", 0.5)
    contrast = feats.get("contrast", 0.2)
    if bright > 0.72:
        return "干净清爽"
    if bright < 0.32:
        return "质感沉稳"
    if contrast > 0.28:
        return "层次分明"
    return "保存良好"


def rule_based_copy(
    image_bytes: bytes | None = None,
    hint: str = "",
    style: str = "简洁",
    category_hint: str | None = None,
    condition_hint: str | None = None,
) -> dict[str, Any]:
    """结构化规则降级文案：基于图片颜色/亮度统计 + 文件名/提示词关键词推断。"""
    feats = analyze_image_features(image_bytes) if image_bytes else {
        "color": "浅", "brightness": 0.5, "contrast": 0.2, "edge": 0.02, "foreground_ratio": 0.5,
    }
    color = feats["color"]
    cat = category_hint if category_hint in FALLBACK_TEMPLATES else None
    if not cat:
        cat = infer_category_from_text(hint) or "其他闲置"
    tpl = FALLBACK_TEMPLATES[cat]
    cond = condition_hint if condition_hint in CONDITION_OPTIONS else "95新"
    appearance = _appearance_phrase(feats)
    title = tpl["title"].format(cond=cond, color=color, noun=tpl["noun"])
    # 标题控制在 15-30 字：不足 15 字补充卖点词，超过 30 字截断
    if len(title) < 15:
        title = title + " 可小刀"
    if len(title) > 30:
        title = title[:30]
    desc = tpl["desc"].format(cond=cond, color=color, noun=tpl["noun"], appearance=appearance)
    if style == "种草":
        desc = "✨ " + desc + " 喜欢的小伙伴不要错过～"
    elif style == "成色详述":
        desc = desc + "（注：以上成色描述由系统根据图片初步判断，请卖家发布前核实补充。）"
    if len(desc) > 160:
        desc = desc[:160]
    return {
        "title": title,
        "description": desc,
        "suggested_category": cat,
        "suggested_condition": cond,
        "degraded": True,
        "raw_model": None,
    }


# --------------------------------------------------------------------------- VLM 调用
class VlmCopywriter:
    def __init__(self, base_url: str, api_key: str, model: str, timeout: float = 20.0, retry: int = 1):
        self.base_url = (base_url or "").rstrip("/")
        self.api_key = (api_key or "").strip()
        self.model = model
        self.timeout = timeout
        self.retry = retry

    @property
    def configured(self) -> bool:
        return bool(self.api_key and self.base_url)

    def _endpoint(self) -> str:
        if self.base_url.endswith("/chat/completions"):
            return self.base_url
        if self.base_url.endswith("/v1"):
            return self.base_url + "/chat/completions"
        return self.base_url + "/v1/chat/completions"

    def _call_once(self, image_bytes: bytes, mime: str, style: str, hint: str) -> dict[str, Any]:
        b64 = base64.b64encode(image_bytes).decode("ascii")
        user_text = f"请为这件二手闲置商品生成标题与描述。{STYLE_PROMPT.get(style, STYLE_PROMPT['简洁'])}"
        if hint:
            user_text += f" 卖家补充提示：{hint}"
        payload = {
            "model": self.model,
            "temperature": 0.4,
            "max_tokens": 600,
            "messages": [
                {"role": "system", "content": PROMPT_SYSTEM},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": user_text},
                        {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}},
                    ],
                },
            ],
        }
        with httpx.Client(timeout=self.timeout) as client:
            resp = client.post(self._endpoint(), json=payload, headers={"Authorization": f"Bearer {self.api_key}"})
            resp.raise_for_status()
            data = resp.json()
        content = data["choices"][0]["message"]["content"]
        if isinstance(content, list):  # 部分兼容网关返回分段
            content = "".join(p.get("text", "") for p in content if isinstance(p, dict))
        return {"content": content, "raw": data}

    @staticmethod
    def _parse_json(content: str) -> dict[str, Any]:
        text = content.strip()
        m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
        if m:
            text = m.group(1).strip()
        try:
            return json.loads(text)
        except Exception:
            m = re.search(r"\{.*\}", text, re.S)
            if not m:
                raise ValueError("model output is not JSON")
            return json.loads(m.group(0))

    def generate(
        self,
        image_bytes: bytes | None,
        mime: str = "image/jpeg",
        style: str = "简洁",
        hint: str = "",
        category_hint: str | None = None,
        condition_hint: str | None = None,
    ) -> dict[str, Any]:
        if not self.configured or not image_bytes:
            return rule_based_copy(image_bytes, hint, style, category_hint, condition_hint)
        last_err: Exception | None = None
        for attempt in range(self.retry + 1):
            try:
                res = self._call_once(image_bytes, mime, style, hint)
                parsed = self._parse_json(res["content"])
                title = str(parsed.get("title", "")).strip()[:120]
                desc = str(parsed.get("description", "")).strip()
                cat = parsed.get("suggested_category") or category_hint or "其他闲置"
                cond = parsed.get("suggested_condition") or condition_hint or "95新"
                if not title or not desc:
                    raise ValueError("empty title/description from model")
                return {
                    "title": title,
                    "description": desc,
                    "suggested_category": cat,
                    "suggested_condition": cond,
                    "degraded": False,
                    "raw_model": {"content": res["content"], "model": self.model},
                }
            except Exception as e:  # noqa: BLE001
                last_err = e
                if attempt < self.retry:
                    time.sleep(0.4)
        out = rule_based_copy(image_bytes, hint, style, category_hint, condition_hint)
        out["raw_model"] = {"error": str(last_err)[:300]}
        return out
