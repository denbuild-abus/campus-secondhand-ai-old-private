-- ============================================================
-- 种子数据：8 个分类、2 个测试账号、24 件示例商品、收藏/留言/行为日志
-- 测试账号密码均为 123456（BCrypt 哈希）：
--   student / 123456  校园卖家（有 14 件在售商品）
--   buyer   / 123456  爱淘好物（有 10 件在售商品）
-- 幂等：全部使用显式主键 + INSERT IGNORE，可随 Spring Boot 启动重复执行
-- ============================================================

USE `secondhand_ai`;

-- ---------- 分类 ----------
INSERT IGNORE INTO `categories` (`id`, `name`, `sort_order`) VALUES
(1, '数码电子', 1),
(2, '图书教材', 2),
(3, '服饰鞋包', 3),
(4, '生活家居', 4),
(5, '运动户外', 5),
(6, '美妆个护', 6),
(7, '乐器文玩', 7),
(8, '其他闲置', 8);

-- ---------- 测试用户 ----------
-- 1/2 为主测试账号；3~6 为演示卖家（用于满足推荐“同一卖家最多 2 件”的打散规则，使首页能填满一页）
INSERT IGNORE INTO `users` (`id`, `username`, `password_hash`, `nickname`, `role`, `status`) VALUES
(1, 'student',    '$2b$10$kHm/yofJmWspUVvjyLGkouhWS.cyNGaTq/K1/9qWMw40gW0oNC11.', '校园卖家', 'USER', 1),
(2, 'buyer',      '$2b$10$kHm/yofJmWspUVvjyLGkouhWS.cyNGaTq/K1/9qWMw40gW0oNC11.', '爱淘好物', 'USER', 1),
(3, 'zhe_digital','$2b$10$kHm/yofJmWspUVvjyLGkouhWS.cyNGaTq/K1/9qWMw40gW0oNC11.', '数码阿哲', 'USER', 1),
(4, 'bookworm',   '$2b$10$kHm/yofJmWspUVvjyLGkouhWS.cyNGaTq/K1/9qWMw40gW0oNC11.', '书虫同学', 'USER', 1),
(5, 'xiaolu_style','$2b$10$kHm/yofJmWspUVvjyLGkouhWS.cyNGaTq/K1/9qWMw40gW0oNC11.', '穿搭小鹿', 'USER', 1),
(6, 'aze_home',   '$2b$10$kHm/yofJmWspUVvjyLGkouhWS.cyNGaTq/K1/9qWMw40gW0oNC11.', '生活家阿泽', 'USER', 1);

-- ---------- 示例商品（24 件，覆盖 8 个分类）----------
INSERT IGNORE INTO `products`
(`id`, `seller_id`, `category_id`, `title`, `description`, `price`, `condition_level`, `brand`, `cover_image_url`, `image_urls`, `status`, `view_count`, `favorite_count`, `message_count`, `vector_synced`, `created_at`, `updated_at`) VALUES
(1, 1, 1, 'iPhone 13 128G 国行 蓝色 95新',
 '自用 iPhone 13 128G 国行蓝色，电池健康 86%，无拆无修，一直带壳贴膜使用。原装充电线+包装盒齐全，支持当面验机，同城可自提。',
 3299.00, '95新', 'Apple', '/uploads/products/p01.png', '["/uploads/products/p01.png"]', 'ON_SALE', 86, 12, 2, 0, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 2 DAY), DATE_SUB(UTC_TIMESTAMP(), INTERVAL 2 DAY)),
(2, 1, 1, 'iPad 第9代 64G WiFi版 学习网课平板',
 '考研期间用的 iPad 第 9 代，64G WiFi 版，屏幕无划痕，看网课记笔记很流畅。附赠保护壳和钢化膜。',
 1299.00, '9成新', 'Apple', '/uploads/products/p02.png', '["/uploads/products/p02.png"]', 'ON_SALE', 54, 8, 0, 0, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 5 DAY), DATE_SUB(UTC_TIMESTAMP(), INTERVAL 5 DAY)),
(3, 2, 1, '索尼 WH-1000XM4 头戴式降噪耳机',
 '索尼旗舰降噪耳机，通勤自习神器，降噪功能完好，耳罩无破损。带原装收纳盒和音频线，可小刀。',
 1099.00, '95新', 'Sony', '/uploads/products/p03.png', '["/uploads/products/p03.png"]', 'ON_SALE', 120, 15, 1, 0, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 8 DAY), DATE_SUB(UTC_TIMESTAMP(), INTERVAL 8 DAY)),
(4, 3, 1, '罗技 MX Keys 无线键盘 办公神器',
 '罗技 MX Keys 无线键盘，手感接近笔记本键盘，智能背光，支持多设备切换。键帽无打油，功能正常。',
 329.00, '9成新', 'Logitech', '/uploads/products/p04.png', '["/uploads/products/p04.png"]', 'ON_SALE', 32, 3, 0, 0, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 12 DAY), DATE_SUB(UTC_TIMESTAMP(), INTERVAL 12 DAY)),
(5, 3, 1, '小米手环8 NFC版 几乎全新',
 '小米手环 8 NFC 版，买来戴了两周，功能完好，支持门禁卡和公交卡。原装表带和充电线都在。',
 159.00, '99新', '小米', '/uploads/products/p05.png', '["/uploads/products/p05.png"]', 'ON_SALE', 44, 5, 0, 0, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 1 DAY), DATE_SUB(UTC_TIMESTAMP(), INTERVAL 1 DAY)),
(6, 1, 1, '任天堂 Switch OLED 日版 白色',
 'Switch OLED 日版白色，平时接电视玩，屏幕贴膜无划痕，手柄无漂移。含底座、电源线和 HDMI 线。',
 1799.00, '95新', 'Nintendo', '/uploads/products/p06.png', '["/uploads/products/p06.png"]', 'ON_SALE', 76, 9, 0, 0, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 15 DAY), DATE_SUB(UTC_TIMESTAMP(), INTERVAL 15 DAY)),
(7, 2, 1, '佳能 EOS 200D 单反相机 入门套机',
 '佳能 200D 入门单反，配 18-55 镜头，快门数不多，适合社团活动和人像入门。含相机包和 32G 内存卡。',
 2599.00, '9成新', 'Canon', '/uploads/products/p07.png', '["/uploads/products/p07.png"]', 'ON_SALE', 58, 6, 0, 0, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 20 DAY), DATE_SUB(UTC_TIMESTAMP(), INTERVAL 20 DAY)),
(8, 4, 2, '考研英语一 真题+单词书 全套',
 '2025 考研英语一复习全套：历年真题解析+恋练有词+作文模板，有少量铅笔笔记，可扫码看视频课。',
 45.00, '9成新', '', '/uploads/products/p08.png', '["/uploads/products/p08.png"]', 'ON_SALE', 130, 10, 0, 0, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 3 DAY), DATE_SUB(UTC_TIMESTAMP(), INTERVAL 3 DAY)),
(9, 2, 2, '《数据结构与算法分析》C语言版 教材',
 '数据结构课程推荐教材，C 语言描述版，几乎没翻过，无笔记无划线，考公考研都能用。',
 28.00, '95新', '机械工业出版社', '/uploads/products/p09.png', '["/uploads/products/p09.png"]', 'ON_SALE', 40, 4, 0, 0, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 7 DAY), DATE_SUB(UTC_TIMESTAMP(), INTERVAL 7 DAY)),
(10, 1, 2, '高等数学 同济第七版 上下册',
 '同济第七版高数上下册，考研/期末复习必备，笔记很工整，带课后习题答案册。',
 32.00, '9成新', '高等教育出版社', '/uploads/products/p10.png', '["/uploads/products/p10.png"]', 'ON_SALE', 66, 6, 0, 0, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 10 DAY), DATE_SUB(UTC_TIMESTAMP(), INTERVAL 10 DAY)),
(11, 4, 2, '大学英语四级 历年真题 含听力',
 '四级真题 10 套含听力扫码音频，做过两套其余全新，低价出给学弟学妹。',
 19.90, '8成新及以下', '', '/uploads/products/p11.png', '["/uploads/products/p11.png"]', 'ON_SALE', 22, 1, 0, 0, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 25 DAY), DATE_SUB(UTC_TIMESTAMP(), INTERVAL 25 DAY)),
(12, 5, 3, '优衣库 男士连帽卫衣 L码 灰色',
 '优衣库经典款连帽卫衣，L 码灰色，身高 178 体重 70kg 合身。洗过两次，无起球无破损。',
 69.00, '95新', 'UNIQLO', '/uploads/products/p12.png', '["/uploads/products/p12.png"]', 'ON_SALE', 35, 2, 0, 0, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 4 DAY), DATE_SUB(UTC_TIMESTAMP(), INTERVAL 4 DAY)),
(13, 2, 3, 'Nike Air Force 1 板鞋 42码 白色',
 '空军一号经典纯白 42 码，鞋底有正常磨损，鞋面已清洗干净，无开胶。附原装鞋盒。',
 299.00, '9成新', 'Nike', '/uploads/products/p13.png', '["/uploads/products/p13.png"]', 'ON_SALE', 88, 11, 0, 0, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 9 DAY), DATE_SUB(UTC_TIMESTAMP(), INTERVAL 9 DAY)),
(14, 5, 3, '小ck 单肩斜挎包 粉色',
 '小ck 粉色单肩斜挎包，容量能装下手机粉饼，五金无掉色，背过三次。',
 128.00, '95新', 'CHARLES&KEITH', '/uploads/products/p14.png', '["/uploads/products/p14.png"]', 'ON_SALE', 47, 5, 0, 0, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 14 DAY), DATE_SUB(UTC_TIMESTAMP(), INTERVAL 14 DAY)),
(15, 2, 3, '北面 羽绒服 男款 XL 黑色',
 'The North Face 黑色羽绒服 XL 码，90% 白鸭绒，保暖性好，袖口轻微磨损不影响穿着。',
 458.00, '9成新', 'The North Face', '/uploads/products/p15.png', '["/uploads/products/p15.png"]', 'ON_SALE', 61, 7, 0, 0, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 30 DAY), DATE_SUB(UTC_TIMESTAMP(), INTERVAL 30 DAY)),
(16, 1, 4, '小米 米家台灯 Pro 护眼',
 '米家台灯 Pro，无频闪护眼，支持手机调光调色温，宿舍学习必备。底座轻微使用痕。',
 149.00, '95新', '小米', '/uploads/products/p16.png', '["/uploads/products/p16.png"]', 'ON_SALE', 30, 3, 0, 0, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 6 DAY), DATE_SUB(UTC_TIMESTAMP(), INTERVAL 6 DAY)),
(17, 6, 4, '桌面收纳盒 三层抽屉 白色',
 '桌面三层抽屉收纳盒，白色简约，放文具和化妆品都可以，搬宿舍闲置出。',
 25.00, '9成新', '', '/uploads/products/p17.png', '["/uploads/products/p17.png"]', 'ON_SALE', 18, 1, 0, 0, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 11 DAY), DATE_SUB(UTC_TIMESTAMP(), INTERVAL 11 DAY)),
(18, 1, 4, '手工香薰蜡烛 白茶味 礼盒装',
 '白茶味手工香薰蜡烛，全新未拆封，朋友送的生日礼物，味道偏清香不刺鼻，适合当伴手礼。',
 58.00, '全新', '', '/uploads/products/p18.png', '["/uploads/products/p18.png"]', 'ON_SALE', 25, 2, 0, 0, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 2 DAY), DATE_SUB(UTC_TIMESTAMP(), INTERVAL 2 DAY)),
(19, 6, 5, '捷安特 山地自行车 24速 26寸',
 '捷安特山地车，24 速，26 寸车架，刹车变速都刚保养过，适合校园通勤和周末骑行。可校内看车。',
 680.00, '8成新及以下', 'Giant', '/uploads/products/p19.png', '["/uploads/products/p19.png"]', 'ON_SALE', 95, 8, 0, 0, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 13 DAY), DATE_SUB(UTC_TIMESTAMP(), INTERVAL 13 DAY)),
(20, 6, 5, '尤尼克斯 羽毛球拍 双拍套装',
 '尤尼克斯双拍套装，送 6 个球和拍包，线磅数适中，体育课和社团活动够用。',
 210.00, '95新', 'YONEX', '/uploads/products/p20.png', '["/uploads/products/p20.png"]', 'ON_SALE', 42, 4, 0, 0, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 18 DAY), DATE_SUB(UTC_TIMESTAMP(), INTERVAL 18 DAY)),
(21, 5, 6, 'YSL 小金条口红 1966号 99新',
 'YSL 小金条 1966 号，专柜购入，仅试色一次，膏体几乎全新，有外盒。',
 199.00, '99新', 'YSL', '/uploads/products/p21.png', '["/uploads/products/p21.png"]', 'ON_SALE', 110, 14, 0, 0, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 5 DAY), DATE_SUB(UTC_TIMESTAMP(), INTERVAL 5 DAY)),
(22, 1, 6, '兰蔻 小黑瓶精华 50ml 全新未拆',
 '兰蔻小黑瓶肌底精华 50ml，全新专柜正装未拆封，有购买小票，支持验货。',
 520.00, '全新', 'Lancome', '/uploads/products/p22.png', '["/uploads/products/p22.png"]', 'ON_SALE', 70, 9, 0, 0, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 16 DAY), DATE_SUB(UTC_TIMESTAMP(), INTERVAL 16 DAY)),
(23, 1, 7, '尤克里里 23寸 桃花心木 入门款',
 '23 寸桃花心木尤克里里，音色温暖，送了琴包和调音器，适合零基础入门。',
 158.00, '9成新', '', '/uploads/products/p23.png', '["/uploads/products/p23.png"]', 'ON_SALE', 50, 5, 0, 0, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 19 DAY), DATE_SUB(UTC_TIMESTAMP(), INTERVAL 19 DAY)),
(24, 6, 8, '宿舍折叠小书桌 可升降',
 '宿舍床上折叠小书桌，可升降可倾斜，桌面有轻微划痕，稳固不晃。',
 39.00, '9成新', '', '/uploads/products/p24.png', '["/uploads/products/p24.png"]', 'ON_SALE', 15, 0, 0, 0, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 22 DAY), DATE_SUB(UTC_TIMESTAMP(), INTERVAL 22 DAY));

-- ---------- 收藏（buyer 收藏了 4 件他人商品）----------
INSERT IGNORE INTO `favorites` (`id`, `user_id`, `product_id`, `created_at`) VALUES
(1, 2, 1,  DATE_SUB(UTC_TIMESTAMP(), INTERVAL 6 DAY)),
(2, 2, 8,  DATE_SUB(UTC_TIMESTAMP(), INTERVAL 2 DAY)),
(3, 2, 21, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 7 DAY)),
(4, 2, 23, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 4 DAY));

-- ---------- 站内留言 ----------
INSERT IGNORE INTO `messages` (`id`, `product_id`, `sender_id`, `receiver_id`, `parent_id`, `content`, `is_read`, `created_at`) VALUES
(1, 1, 2, 1, NULL, '同学你好，手机还在吗？电池健康多少？', 1, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 26 HOUR)),
(2, 1, 1, 2, 1,    '在的，电池健康 86%，可以当面验机，诚心要可以小刀。', 0, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 25 HOUR)),
(3, 3, 1, 2, NULL, '耳机降噪功能还正常吗？有没有购买发票？', 0, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 5 DAY));

-- ---------- 用户行为日志（buyer + 匿名会话，用于推荐冷热启动演示）----------
INSERT IGNORE INTO `user_behaviors` (`id`, `user_id`, `session_id`, `product_id`, `event_type`, `source_page`, `search_keyword`, `request_id`, `duration_ms`, `event_time`) VALUES
(1,  2, 'seed-session-buyer', 1,  'VIEW',     'detail', NULL, NULL, 18000, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 50 HOUR)),
(2,  2, 'seed-session-buyer', 1,  'CLICK',    'home',   NULL, 'rec-seed-1', NULL, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 50 HOUR)),
(3,  2, 'seed-session-buyer', 1,  'FAVORITE', 'detail', NULL, NULL, NULL, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 49 HOUR)),
(4,  2, 'seed-session-buyer', 8,  'VIEW',     'search', '考研英语', NULL, 15000, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 40 HOUR)),
(5,  2, 'seed-session-buyer', 8,  'FAVORITE', 'detail', NULL, NULL, NULL, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 40 HOUR)),
(6,  2, 'seed-session-buyer', 2,  'VIEW',     'detail', NULL, NULL, 22000, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 30 HOUR)),
(7,  2, 'seed-session-buyer', 1,  'MESSAGE',  'detail', NULL, NULL, NULL, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 26 HOUR)),
(8,  2, 'seed-session-buyer', 21, 'VIEW',     'category', NULL, NULL, 12000, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 20 HOUR)),
(9,  2, 'seed-session-buyer', 21, 'FAVORITE', 'detail', NULL, NULL, NULL, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 20 HOUR)),
(10, 2, 'seed-session-buyer', 23, 'VIEW',     'search', '尤克里里', NULL, 9000, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 12 HOUR)),
(11, 2, 'seed-session-buyer', 23, 'FAVORITE', 'detail', NULL, NULL, NULL, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 12 HOUR)),
(12, 2, 'seed-session-buyer', NULL, 'SEARCH', 'search', '降噪耳机', NULL, NULL, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 10 HOUR)),
(13, 2, 'seed-session-buyer', 4,  'VIEW',     'home',   NULL, NULL, 8000,  DATE_SUB(UTC_TIMESTAMP(), INTERVAL 9 HOUR)),
(14, 2, 'seed-session-buyer', 22, 'VIEW',     'home',   NULL, NULL, 6000,  DATE_SUB(UTC_TIMESTAMP(), INTERVAL 6 HOUR)),
(15, 2, 'seed-session-buyer', 5,  'VIEW',     'home',   NULL, NULL, 5000,  DATE_SUB(UTC_TIMESTAMP(), INTERVAL 3 HOUR)),
(16, NULL, 'seed-session-anon', 2,  'VIEW',   'home',   NULL, NULL, 7000,  DATE_SUB(UTC_TIMESTAMP(), INTERVAL 8 HOUR)),
(17, NULL, 'seed-session-anon', 16, 'VIEW',   'home',   NULL, NULL, 4000,  DATE_SUB(UTC_TIMESTAMP(), INTERVAL 7 HOUR)),
(18, NULL, 'seed-session-anon', 19, 'CLICK',  'home',   NULL, 'rec-seed-2', NULL, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 7 HOUR)),
(19, NULL, 'seed-session-anon', 23, 'VIEW',   'search', '尤克里里', NULL, 6000, DATE_SUB(UTC_TIMESTAMP(), INTERVAL 5 HOUR)),
(20, NULL, 'seed-session-anon', 6,  'VIEW',   'home',   NULL, NULL, 5000,  DATE_SUB(UTC_TIMESTAMP(), INTERVAL 2 HOUR));