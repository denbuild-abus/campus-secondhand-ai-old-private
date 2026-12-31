"""CLIP 图文编码器。

- 真实模式（CLIP_MOCK_MODE=false）：中文 CLIP（OFA-Sys/chinese-clip-vit-base-patch16），
  文本 / 图像分别编码为 512 维 L2 归一化向量，处于同一向量空间。
- Mock 模式（默认，便于离线 / 无 GPU / 单元测试）：确定性轻量特征提取。
  * 文本：jieba 分词 + 字符 bigram + 同义词归并，Hashing Trick 投影到前 `TEXT_DIM` 维；
  * 图像：RGB 颜色直方图 + 亮度/对比度/饱和度/边缘密度等统计量 + 8x8 低分辨率灰度签名，
    映射到后 `IMAGE_DIM` 维；
  * 文本与图像特征占用互不重叠的维度（正交子空间），两者不能直接语义对齐，
    仅为保证全链路可跑的确定性替身；演示效果不等价于真实 CLIP。
"""
from __future__ import annotations

import hashlib
import io
import re
from typing import Iterable

import numpy as np
from PIL import Image

DIM = 512
TEXT_DIM = 256          # mock 文本特征区间 [0, 256)
IMAGE_DIM = DIM - TEXT_DIM

# 同义词 / 近义表达归并：把变体归并到规范词，提升字面检索召回
SYNONYM_GROUPS: dict[str, Iterable[str]] = {
    "手机": ["手机", "智能手机", "iphone", "苹果手机", "安卓机", "安卓", "电话", "huawei", "华为", "小米", "redmi", "mate", "pixel"],
    "笔记本": ["笔记本", "笔记本电脑", "laptop", "macbook", "轻薄本", "游戏本", "电脑", "计算机"],
    "平板": ["平板", "平板电脑", "ipad", "tablet"],
    "耳机": ["耳机", "蓝牙耳机", "airpods", "头戴式耳机", "入耳式耳机", "耳麦", "降噪耳机"],
    "相机": ["相机", "照相机", "微单", "单反", "拍立得", "摄像机", "拍照"],
    "键盘": ["键盘", "机械键盘", "键帽", "轴体"],
    "手表": ["手表", "智能手表", "手环", "watch", "运动手表"],
    "游戏机": ["游戏机", "switch", "switch游戏机", "掌机", "ps5", "手柄"],
    "音响": ["音响", "音箱", "蓝牙音箱", "喇叭"],
    "充电": ["充电宝", "移动电源", "充电器", "快充"],
    "显示器": ["显示器", "屏幕", "投影仪", "投影"],
    "书": ["书", "书籍", "教材", "课本", "图书", "小说", "习题", "考研书", "专业书", "习题集", "教程", "读物"],
    "考研": ["考研", "研究生", "硕士", "初试", "复试"],
    "英语": ["英语", "四级", "六级", "cet4", "cet6", "雅思", "托福", "单词书"],
    "衣服": ["衣服", "外套", "卫衣", "羽绒服", "大衣", "衬衫", "夹克", "t恤", "短袖", "毛衣", "上衣", "连衣裙", "裙子", "裤子"],
    "鞋": ["鞋", "鞋子", "运动鞋", "球鞋", "跑鞋", "板鞋", "帆布鞋", "靴子", "拖鞋"],
    "包": ["包", "背包", "双肩包", "书包", "挎包", "手提包", "旅行包", "电脑包"],
    "帽子": ["帽子", "棒球帽", "渔夫帽", "毛线帽", "围巾"],
    "台灯": ["台灯", "护眼灯", "学习灯", "夜灯", "床头灯", "灯"],
    "水杯": ["水杯", "保温杯", "杯子", "随行杯", "茶杯", "马克杯"],
    "收纳": ["收纳", "收纳箱", "收纳盒", "储物", "置物架", "架子"],
    "床品": ["床单", "被套", "枕头", "枕芯", "被子", "床垫", "四件套", "毛毯", "毯子"],
    "厨具": ["锅", "电饭煲", "电煮锅", "碗", "餐具", "水壶", "烧水壶", "榨汁机"],
    "吹风机": ["吹风机", "电吹风", "直发器", "卷发棒"],
    "行李箱": ["行李箱", "旅行箱", "拉杆箱"],
    "摆件": ["摆件", "挂件", "香薰", "蜡烛", "镜子", "装饰画", "装饰"],
    "瑜伽": ["瑜伽垫", "瑜伽", "普拉提", "健身垫"],
    "健身": ["哑铃", "健身", "壶铃", "弹力带", "握力器", "臂力器"],
    "羽毛球": ["羽毛球", "羽毛球拍", "球拍", "球网"],
    "球类": ["篮球", "足球", "排球", "网球", "乒乓球"],
    "自行车": ["自行车", "单车", "骑行", "山地车", "公路车", "折叠车"],
    "露营": ["帐篷", "露营", "睡袋", "野餐垫", "折叠椅", "登山杖", "户外"],
    "跳绳": ["跳绳", "滑轮", "滑板", "轮滑"],
    "跑步机": ["跑步机", "椭圆机", "动感单车", "划船机"],
    "口红": ["口红", "唇膏", "唇釉", "唇彩", "唇泥"],
    "粉底": ["粉底", "粉底液", "气垫", "遮瑕", "bb霜", "散粉", "定妆"],
    "面膜": ["面膜", "眼膜", "水乳", "护肤品", "护肤"],
    "香水": ["香水", "香氛", "淡香水", "古龙"],
    "防晒": ["防晒", "防晒霜", "隔离"],
    "眼影": ["眼影", "眼妆", "眉笔", "眼线"],
    "化妆刷": ["化妆刷", "刷具", "美妆蛋", "粉扑"],
    "洗护": ["洗面奶", "洁面", "护手霜", "乳液", "精华", "爽肤水", "面霜", "卸妆"],
    "吉他": ["吉他", "民谣吉他", "电吉他", "尤克里里", "贝斯"],
    "口琴": ["口琴", "电子琴", "钢琴", "键盘乐器", "手卷钢琴", "鼓"],
    "笛子": ["笛子", "竹笛", "箫", "葫芦丝"],
    "文玩": ["手串", "文玩", "菩提", "核桃", "紫砂壶", "茶叶", "茶具", "书法", "毛笔", "印章", "字帖"],
    "玩具": ["玩具", "乐高", "积木", "拼图", "模型", "手办", "盲盒", "公仔", "毛绒玩具", "娃娃"],
    "宠物": ["宠物用品", "猫窝", "猫砂", "狗窝", "牵引绳", "猫抓板", "宠物"],
    "文具": ["文具", "笔记本子", "百乐", "钢笔", "中性笔", "笔记本子", "笔袋", "文具盒", "u盘", "雨伞"],
    "数码配件": ["鼠标", "鼠标垫", "支架", "拓展坞", "数据线", "转接头", "硬盘", "u盘", "充电线", "保护壳", "贴膜"],
}

# token -> canonical token
_CANON: dict[str, str] = {}
for _canon, _words in SYNONYM_GROUPS.items():
    for _w in _words:
        _CANON[_w.lower()] = _canon

_LATIN_RE = re.compile(r"[a-z0-9]+")
_CJK_RUN_RE = re.compile(r"[\u4e00-\u9fff]+")


def _md5_int(text: str) -> int:
    return int(hashlib.md5(text.encode("utf-8")).hexdigest()[:8], 16)


def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").lower()).strip()


def _extract_tokens(text: str) -> list[tuple[str, float]]:
    """返回 (token, weight) 列表。"""
    text = _normalize_text(text)
    out: list[tuple[str, float]] = []
    # 拉丁词（含数字）
    for m in _LATIN_RE.finditer(text):
        w = m.group(0)
        out.append((f"w:{w}", 1.6))
        if len(w) >= 4:
            out.append((f"w3:{w[:3]}", 0.6))
    # 中文：单字、二元、三元
    for run in _CJK_RUN_RE.findall(text):
        chars = [c for c in run]
        for i, c in enumerate(chars):
            out.append((f"u:{c}", 0.5))
            if i + 1 < len(chars):
                out.append((f"b:{c}{chars[i + 1]}", 1.1))
            if i + 2 < len(chars):
                out.append((f"t:{c}{chars[i + 1]}{chars[i + 2]}", 0.6))
    # 同义词归并：优先用 jieba 的词粒度，再用整串子串匹配兜底
    try:
        import jieba  # 延迟导入，首次调用稍慢

        words = [w.lower() for w in jieba.lcut(text) if w.strip()]
    except Exception:  # pragma: no cover
        words = []
    hit: set[str] = set()
    for w in words:
        if w in _CANON:
            hit.add(_CANON[w])
    for variant, canon in _CANON.items():
        if variant in text:
            hit.add(canon)
    for canon in hit:
        out.append((f"canon:{canon}", 2.6))
    # 长度归一化（BM25 式）
    if out:
        dl = max(len(text), 1)
        k1, b, avgdl = 1.2, 0.5, 60.0
        norm = k1 * (1 - b + b * dl / avgdl)
        n = len(out)
        out = [(tok, wt * (k1 + 1) / (norm + n * 0.15)) for tok, wt in out]
    return out


class MockClipEncoder:
    """确定性轻量特征提取，接口与真实 CLIP 编码器一致。"""

    mode = "mock"

    def __init__(self, dim: int = DIM):
        self.dim = dim

    # ---------- text ----------
    def encode_text(self, text: str) -> np.ndarray:
        vec = np.zeros(self.dim, dtype=np.float32)
        for token, wt in _extract_tokens(text or ""):
            h = _md5_int(token)
            idx1 = h % TEXT_DIM
            idx2 = (h >> 11) % TEXT_DIM
            sign = 1.0 if (h >> 22) & 1 else -1.0
            vec[idx1] += wt
            vec[idx2] -= sign * wt * 0.5
        norm = float(np.linalg.norm(vec))
        if norm > 0:
            vec /= norm
        return vec

    # ---------- image ----------
    def encode_image(self, image: Image.Image) -> np.ndarray:
        img = image.convert("RGB")
        small = img.resize((64, 64), Image.BILINEAR)
        arr = np.asarray(small, dtype=np.float32) / 255.0
        vec = np.zeros(self.dim, dtype=np.float32)
        out = np.zeros(IMAGE_DIM, dtype=np.float32)

        # 1) 4x4x4 RGB 颜色直方图 (64)
        q = np.clip((arr * 4).astype(np.int32), 0, 3)
        idx = q[..., 0] * 16 + q[..., 1] * 4 + q[..., 2]
        hist = np.bincount(idx.ravel(), minlength=64).astype(np.float32)
        hist = hist / (hist.sum() + 1e-8)
        out[0:64] = hist * 2.2

        # 2) 统计量
        flat = arr.reshape(-1, 3)
        mean = flat.mean(axis=0)
        std = flat.std(axis=0)
        mx = arr.max(axis=2)
        mn = arr.min(axis=2)
        sat = np.where(mx > 1e-6, (mx - mn) / np.maximum(mx, 1e-6), 0)
        gray = arr[..., 0] * 0.299 + arr[..., 1] * 0.587 + arr[..., 2] * 0.114
        gx = np.abs(np.diff(gray, axis=1)).mean()
        gy = np.abs(np.diff(gray, axis=0)).mean()
        # 上/下半区亮度差（天空/地面结构）
        top_bottom = float(gray[:32].mean() - gray[32:].mean())
        out[64:67] = mean * 1.6
        out[67:70] = std * 1.6
        out[70] = float(sat.mean()) * 1.2
        out[71] = float(gx + gy) * 6.0
        out[72] = float(top_bottom) * 1.5
        out[73] = float(img.size[0]) / max(float(img.size[1]), 1.0) - 1.0

        # 3) 8x8 低分辨率灰度签名 (64)，去均值归一化
        g8 = np.asarray(small.convert("L").resize((8, 8), Image.BILINEAR), dtype=np.float32) / 255.0
        g8 = g8 - g8.mean()
        s = g8.std() + 1e-6
        out[74:138] = (g8 / s).ravel() * 0.9

        # 4) 粗粒度空间颜色：4 象限主色 (12)
        for i in range(2):
            for j in range(2):
                blk = arr[i * 32:(i + 1) * 32, j * 32:(j + 1) * 32].reshape(-1, 3).mean(axis=0)
                out[138 + (i * 2 + j) * 3:138 + (i * 2 + j) * 3 + 3] = blk * 1.2

        vec[TEXT_DIM:] = out
        norm = float(np.linalg.norm(vec))
        if norm > 0:
            vec /= norm
        return vec

    def encode_image_bytes(self, data: bytes) -> np.ndarray:
        with Image.open(io.BytesIO(data)) as im:
            return self.encode_image(im)

    def encode_image_path(self, path: str) -> np.ndarray:
        with Image.open(path) as im:
            return self.encode_image(im)


class ChineseClipEncoder:
    """真实中文 CLIP 编码器（需要 torch + transformers + 已下载/可下载模型）。"""

    mode = "clip"

    def __init__(self, model_name: str, device: str = "cpu", dim: int = DIM):
        self.model_name = model_name
        self.device = device
        self.dim = dim
        self._model = None
        self._processor = None

    def _ensure_loaded(self):
        if self._model is None:
            import torch
            from transformers import ChineseCLIPModel, ChineseCLIPProcessor

            dtype = torch.float16 if self.device.startswith("cuda") else torch.float32
            self._processor = ChineseCLIPProcessor.from_pretrained(self.model_name)
            model = ChineseCLIPModel.from_pretrained(self.model_name, torch_dtype=dtype)
            model.to(self.device)
            model.eval()
            self._model = model

    def encode_text(self, text: str) -> np.ndarray:
        import torch

        self._ensure_loaded()
        inputs = self._processor(text=[text or ""], return_tensors="pt", padding=True, truncation=True, max_length=77)
        inputs = {k: v.to(self.device) for k, v in inputs.items()}
        with torch.no_grad():
            feats = self._model.get_text_features(**inputs)
        vec = feats[0].detach().float().cpu().numpy().astype(np.float32)
        return normalize(vec)

    def encode_image(self, image: Image.Image) -> np.ndarray:
        import torch

        self._ensure_loaded()
        inputs = self._processor(images=image.convert("RGB"), return_tensors="pt")
        inputs = {k: v.to(self.device) for k, v in inputs.items()}
        with torch.no_grad():
            feats = self._model.get_image_features(**inputs)
        vec = feats[0].detach().float().cpu().numpy().astype(np.float32)
        return normalize(vec)

    def encode_image_bytes(self, data: bytes) -> np.ndarray:
        with Image.open(io.BytesIO(data)) as im:
            return self.encode_image(im)

    def encode_image_path(self, path: str) -> np.ndarray:
        with Image.open(path) as im:
            return self.encode_image(im)


def normalize(vec: np.ndarray) -> np.ndarray:
    vec = np.asarray(vec, dtype=np.float32)
    n = float(np.linalg.norm(vec))
    return vec / n if n > 0 else vec


def build_encoder(settings) -> MockClipEncoder | ChineseClipEncoder:
    if settings.clip_mock_mode:
        return MockClipEncoder(dim=settings.embedding_dim)
    return ChineseClipEncoder(settings.clip_model_name, settings.clip_device, dim=settings.embedding_dim)
