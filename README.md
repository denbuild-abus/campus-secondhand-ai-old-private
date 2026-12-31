# 校园二手闲置交易平台（毕设实践）

三端分离的本地可运行系统，已按 `毕设需求总结.md` 的 Claude 执行标准完成 **Java 后端 + FastAPI AI 服务 + Vue 3 前端 + 数据实验脚本与图表 + 自动化测试**，本地全链路已跑通；暂未部署服务器。

> 目录里的 `pelican.svg / pelican.png / _probe/` 是无关测试素材，不属于本项目，已忽略。

## 1. 技术栈与现状

| 模块 | 技术 | 状态 |
| --- | --- | --- |
| `ai-service/` | Python 3 + FastAPI + numpy 向量库（CLIP 可 mock / 真实模型） | ✅ 完成，pytest 12/12 通过 |
| `backend/` | **Java 17 + Spring Boot 3.2 + MyBatis-Plus 3.5.9 + JWT + MySQL 8** | ✅ 完成，JUnit 14/14、冒烟 39/39 通过 |
| `sql/` | `init.sql`（6 表 + 索引）、`seed.sql`（幂等种子） | ✅ 后端启动自动执行 |
| `frontend/` | Vue 3.5 + Vite 6 + TypeScript + Element Plus + Pinia + Vue Router | ✅ 8 个页面视图 + 5 个组件全部完成，`vue-tsc` 零错误、生产构建通过、Playwright E2E 39/39 通过 |
| `data/` | 数据清洗、模拟行为生成、检索/推荐离线评估脚本与图表 | ✅ 3 个脚本全部跑通，结果在 `data/outputs/` |
| `scripts/` | `start-dev.ps1`（四端一键启停）、`smoke-test.py`、`frontend-e2e.py`、`gen_seed_images.py` | ✅ |

`backend/app/`（旧 Python FastAPI 版半成品）**已弃用，仅保留作参考**，不要再用它启动。

### 服务端口

- frontend `http://127.0.0.1:5173`（Vite dev server，`/api` 与 `/uploads` 代理到 8080）
- backend `http://127.0.0.1:8080`
- ai-service `http://127.0.0.1:8000`（Swagger: `/docs`）
- MySQL `127.0.0.1:3306`，库名 `secondhand_ai`，utf8mb4

## 2. 本机环境（已装好，位于 `C:\tools`，不在项目里）

| 组件 | 路径 | 备注 |
| --- | --- | --- |
| JDK 21 | `C:\Program Files\Java\jdk-21.0.10` | Maven 以 JDK 21 运行，项目 `java.version=17` 编译 |
| Maven 3.9.16 | `C:\tools\apache-maven-3.9.16` | 未加入 PATH；settings: `C:\tools\maven-settings.xml`，本地仓库 `C:\tools\m2-repo`（阿里云镜像） |
| MySQL 8.0.44 | `C:\tools\mysql-8.0.44-winx64` | 配置 `my.ini`，数据目录 `C:\tools\mysql-data`，root 密码 `secondhand_dev_pwd` |
| Python（依赖齐全） | `C:\Users\pc\anaconda3\python.exe` | ai-service/脚本/Playwright 依赖装在 Anaconda base；**不要用系统 PATH 里的 `python`**（Doubao 运行时，无依赖） |
| Node.js + npm | 系统 PATH | 前端依赖在 `frontend\node_modules`（已安装） |

> MySQL 是以 `Start-Process` 后台进程运行，**没装 Windows 服务、没有开机自启**；重启电脑后需用启动脚本重新拉起。

## 3. 一键启动

```powershell
# 启动 MySQL -> ai-service -> backend -> frontend（已启动的自动跳过；首次会自动 npm install）
pwsh -File scripts\start-dev.ps1

# 改了 Java 代码后：重新打包并启动
pwsh -File scripts\start-dev.ps1 -Build

# 停止 frontend / backend / ai-service（按进程树结束；MySQL 保持运行）
pwsh -File scripts\start-dev.ps1 -Stop
```

日志与 PID：`C:\tools\logs\{frontend.log, backend.log, ai-service.log, mysql.log, *.pid}`。

> 兼容性提示：`start-dev.ps1` 以 **UTF-8 with BOM** 保存，Windows PowerShell 5.1 与 PowerShell 7 均可直接运行（`.\scripts\start-dev.ps1` 或 `pwsh -File scripts\start-dev.ps1`）。若用编辑器重新保存，请保留 BOM，否则 5.1 会把中文按 GBK 解析导致引号错位、脚本报语法错误。

手动命令等价于：

```powershell
# ai-service（CWD=ai-service）
C:\Users\pc\anaconda3\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# 打包（CWD=backend）
C:\tools\apache-maven-3.9.16\bin\mvn.cmd -s C:\tools\maven-settings.xml -B -q -DskipTests package

# 启动后端（必须以 backend 为工作目录，application.yml 使用相对路径 ../sql 与 ./uploads）
& "C:\Program Files\Java\jdk-21.0.10\bin\java.exe" -Dfile.encoding=UTF-8 -jar target\secondhand-backend-1.0.0.jar

# 前端（CWD=frontend）
npm run dev
```

可选：`docker-compose.yml` 提供了仅用 Docker 起一个等价 MySQL 8 容器的配置（`docker compose up -d mysql`）；本机默认走原生 MySQL，不需要 Docker。

## 4. 数据库与种子数据

- 后端启动时 `spring.sql.init` 自动执行 `sql/init.sql` + `sql/seed.sql`（全 `IF NOT EXISTS` / `INSERT IGNORE`，可重复执行）。
- 想彻底重置：`DROP DATABASE secondhand_ai;` 后重启 backend 即可重建并重新灌种子，向量同步 Worker 会在约 6 秒后把 24 件在售商品写入 ai-service 向量库。
- 配置全部走环境变量（见 `.env.example`），默认值可直接本地跑。

### 演示账号（密码统一 `123456`）

| 用户名 | 昵称 | 商品数 |
| --- | --- | --- |
| `student` | 校园卖家 | 8（登录页默认演示账号） |
| `buyer` | 爱淘好物 | 5（预置浏览/收藏/留言历史，用于看个性化推荐与消息回复） |
| `zhe_digital` | 数码阿哲 | 2 |
| `bookworm` | 书虫同学 | 2 |
| `xiaolu_style` | 穿搭小鹿 | 3 |
| `aze_home` | 生活家阿泽 | 4 |

24 件商品（id 1~24，分类 1~8），占位图 `/uploads/products/p01.png ~ p24.png`。

## 5. 后端接口一览（统一响应 `{code, message, data}`）

错误码：`40001` 业务参数/状态非法、`40101` 未登录或登录失效、`40301` 越权、`40401` 不存在、`50001` 服务异常。

| 模块 | 接口 |
| --- | --- |
| 认证 | `POST /api/auth/register`、`POST /api/auth/login`、`GET /api/auth/me`、`PUT /api/auth/profile`、`PUT /api/auth/password`、`POST /api/auth/avatar` |
| 分类 | `GET /api/categories` |
| 上传 | `POST /api/files/upload`（字段 `file`，jpg/png/webp/bmp/gif，≤5MB，魔数校验） |
| 商品 | `GET /api/products`（page/size/categoryId/keyword/minPrice/maxPrice/conditionLevel/sort=latest\|price_asc\|price_desc\|hot）、`GET/POST/PUT /api/products/{id}`、`PATCH /api/products/{id}/status`、`DELETE /api/products/{id}` |
| 收藏 | `POST/DELETE /api/favorites/{productId}` |
| 我的 | `GET /api/users/me/products`、`/favorites`、`/history` |
| 留言 | `GET/POST /api/products/{productId}/messages`、`GET /api/messages/inbox`、`GET /api/messages/unread-count` |
| 搜索 | `GET /api/search/text`、`POST /api/search/image`（multipart `file` + 过滤项） |
| AI | `POST /api/ai/generate-copy`（`@RequireLogin`，multipart `file` 或 `imageUrl`） |
| 推荐 | `GET /api/recommendations`（scene=home\|detail\|category\|search，size，productId/categoryId/keyword/sessionId/excludeProductIds） |
| 行为 | `POST /api/behaviors`（单对象或数组） |

前后端字段统一 camelCase（`imageUrls` 为数组，时间为 `yyyy-MM-dd'T'HH:mm:ss'Z'`），`frontend/src/api/index.ts`、`types/index.ts` 已逐一对齐。

## 6. 前端页面与特性

设计风格：绿色品牌色 `#0f8a68` + 奶油底 `#f5f7f4`，卡片网格、圆角、响应式（≤768px 单列），统一在 `frontend/src/styles/main.css` 定义设计变量。

| 页面 / 组件 | 文件 | 主要功能 |
| --- | --- | --- |
| 首页 | `views/Home.vue` | Hero 搜索、分类胶囊、个性化推荐区（`RecommendSection`，登录/匿名/分类切换）、价格/成色/排序筛选、全部商品分页 |
| 商品详情 | `views/ProductDetail.vue` | 轮播图、收藏/取消、留言与卖家回复（楼中楼缩进 + 回复对象标签）、相似推荐、停留时长埋点、编辑/上下架/删除入口（仅卖家） |
| 发布/编辑 | `views/Publish.vue` | 多图上传（首图封面、可改封面/删除、最多 9 张）、**AI 副驾卡片**（风格/卖点生成文案、降级提示、回填/重新生成）、编辑模式回填 |
| 搜索页 | `views/SearchResult.vue` | 关键词检索 + 以图搜图两种模式、二次筛选、匹配度百分比、结果不足 4 条时追加搜索推荐 |
| 个人中心 | `views/Profile.vue` | 4 个 Tab（我的发布含编辑/上下架/标记已售/删除、收藏、浏览历史、收到的留言）、编辑资料、换头像、改密码 |
| 登录 / 注册 / 404 | `views/Login.vue`、`Register.vue`、`NotFound.vue` | 登录含演示账号一键填充；已登录访问登录页自动跳首页 |
| 通用组件 | `components/BrandMark.vue`、`NavBar.vue`、`ImageSearchModal.vue`、`ProductCard.vue`、`RecommendSection.vue` | 品牌标识、全局导航+以图搜图弹窗、商品卡片、推荐区块 |

> 构建提示：`npm run build` 时若 esbuild 报临时文件 `Access is denied`，把 `$env:TEMP/$env:TMP` 指到 `frontend\.tmp` 即可；`vue-tsc`、`vite build` 均已通过。`dist` 里主包约 1.16MB（Element Plus 全量引入），仅影响首屏体积，不影响功能。

## 7. 数据脚本与离线实验结果（Phase 5）

依赖 `pandas / numpy / matplotlib`（Anaconda base 已装），按顺序运行：

```powershell
$env:PYTHONIOENCODING="utf-8"
C:\Users\pc\anaconda3\python.exe data\clean_dataset.py            # 解析 sql/seed.sql -> clean_products.csv（也支持 --input 外部 CSV）
C:\Users\pc\anaconda3\python.exe data\generate_mock_behaviors.py   # --users 120 --days 30 --seed 42 -> mock_users.csv / mock_behaviors.csv
C:\Users\pc\anaconda3\python.exe data\evaluate_experiments.py      # 检索/推荐离线评估 + 图表
```

产物目录 `data/outputs/`：

| 文件 | 内容 |
| --- | --- |
| `dataset_stats.json/.png`、`behavior_stats.json/.png` | 数据集与模拟行为统计图表 |
| `retrieval_comparison.csv/.png`、`retrieval_per_query.csv` | 向量语义检索 vs 关键词基线（25 条中文查询、逐条明细） |
| `recommend_comparison.csv/.png` | 4 种推荐策略 Top-8 对比（120 名模拟用户留出法） |
| `weight_sensitivity.csv/.png` | 兴趣向量权重敏感性分析 |
| `experiment_metrics.json` | 全部指标汇总 |

核心结果（当前种子数据与固定随机种子）：

| 检索方案 | P@5 | R@5 | MRR@10 |
| --- | --- | --- | --- |
| 向量语义检索（Mock CLIP 向量 + 同义词归并） | 0.208 | **1.000** | **0.950** |
| 关键词字面检索（LIKE 基线） | 0.136 | 0.680 | 0.680 |

| 推荐方案（K=8，120 用户） | Precision@8 | Recall@8 | NDCG@8 | Coverage |
| --- | --- | --- | --- | --- |
| 随机推荐（基线） | 0.047 | 0.375 | 0.191 | 1.000 |
| 热门推荐（基线） | 0.046 | 0.367 | 0.183 | 0.333 |
| 最新发布（基线） | 0.053 | 0.425 | 0.196 | 0.333 |
| **多路加权推荐（本文）** | **0.075** | **0.600** | **0.321** | **0.917** |

兴趣向量权重 `rec_w_interest` 敏感性：0 → 0.50 时 NDCG@8 为 0.286 → 0.321（默认 0.20 处 0.3207；0.30/0.40 略有波动，0.50 回落至 0.3180），默认 0.20 位于平台区且兼顾多样性。检索 P@1=0.92、Recall@3=0.94、Recall@5=1.00。

## 8. 自动化验证

```powershell
# 后端单元测试（JWT、上传校验、推荐降级/过滤，不依赖数据库）
$env:MAVEN_OPTS="-Dfile.encoding=UTF-8"
C:\tools\apache-maven-3.9.16\bin\mvn.cmd -s C:\tools\maven-settings.xml -f backend\pom.xml -B test

# 后端全链路冒烟（39 项，会注册临时 smoke_ 用户并清理自己发布的商品）
C:\Users\pc\anaconda3\python.exe scripts\smoke-test.py

# AI 服务单元测试
cd ai-service; C:\Users\pc\anaconda3\python.exe -m pytest -q

# 前端类型检查 / 构建
cd frontend; npm run typecheck; npm run build

# 前端 Playwright E2E（39 项，真实 Chrome 无头，需四端在线；截图写入 docs/screenshots/）
C:\Users\pc\anaconda3\python.exe scripts\frontend-e2e.py
```

已验证结论：
- **后端**：JUnit 14/14（`JwtUtilTest` 5、`LocalFileStorageServiceTest` 6、`RecommendServiceTest` 3）；冒烟 39/39（认证、上传、AI 文案、发布、列表筛选排序、文字/以图搜图、三类推荐、收藏、留言回复、埋点与历史、状态流转、越权与删除）。
- **前端**：`vue-tsc --noEmit` 零错误；`vite build` 成功；Playwright E2E **39/39 通过、浏览器控制台无报错**，覆盖首页/详情/发布（含 AI 副驾）/文字与以图搜图/收藏/浏览历史/留言与回复/个人中心编辑/404/测试数据清理。截图见 `docs/screenshots/01-home.png ~ 12-notfound.png`。
- **AI 服务**：pytest 12/12 通过。
- **降级链路**（实测）：停掉 ai-service 后首页推荐 `degraded=true, source=hot`、文字检索走 MySQL LIKE、以图搜图返回 200 + 友好提示「以图搜图服务暂不可用，请稍后重试或改用关键词搜索」；恢复后 24 条向量自动同步。
- **推荐约束**（单测 + 冒烟覆盖）：仅推荐在售商品、不推荐自己的商品、排除指定商品/当前详情商品、同一卖家最多 2 件。
- 当前 `CLIP_MOCK_MODE=true`（确定性哈希向量，不下载 CLIP 模型）；VLM 未配置，AI 文案走规则降级（`degraded=true`）。

## 9. 目录结构（主要文件）

```text
毕设实践/
├─ ai-service/                 # FastAPI AI 服务（检索/推荐/文案/向量库 + tests）
├─ backend/                    # Spring Boot 3 后端（Java 源码 + src/test 单测 + uploads）
├─ frontend/                   # Vue 3 前端（src/views、components、styles、api、stores、utils）
├─ data/                       # 3 个 Phase 5 脚本 + 清洗后的 CSV + outputs 图表与指标
├─ sql/                        # init.sql / seed.sql
├─ scripts/                    # start-dev.ps1 / smoke-test.py / frontend-e2e.py / gen_seed_images.py
├─ docs/screenshots/           # E2E 自动截图
├─ docker-compose.yml          # 可选 MySQL 容器
├─ .env.example                # 环境变量示例
└─ 毕设需求总结.md             # 需求规格书
```

## 10. 待办 / 后续

1. **部署到服务器**：按要求暂缓；后续部署时需要把 MySQL 做成服务或容器、配置 `JWT_SECRET/DB_PASSWORD`、构建前端 `dist` 并用 Nginx 托管 + 反代 `/api`、`/uploads`，ai-service 用 systemd/supervisor 守护。
2. **可选增强**：配置真实 VLM（`VLM_BASE_URL/VLM_API_KEY`）与真实 CLIP（`CLIP_MOCK_MODE=false`，需下载模型权重）替换 mock 编码器与规则文案。
3. **后续论文**：可直接引用 `data/outputs/` 的图表与 `experiment_metrics.json` 指标；如扩展商品/行为规模，重跑三个脚本即可刷新图表。