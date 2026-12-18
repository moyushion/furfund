# FurFund — 竞赛执行方案（petfinder-ai-fur-good）

## 1. 竞赛性质（关键）
- **不是** CSV 排行榜竞赛，而是 **Hackathon**（$50,000）。
- 提交物 = **Kaggle Writeup（≤1500 词）**，必须包含：
  1. Media Gallery：封面图、产品截图、**≤3 分钟 YouTube 演示视频**
  2. **公开 Kaggle Notebook**（Project Files 附件）
  3. **公开线上项目链接**（+ GitHub 仓库）
  4. Writeup 必须说明：谁付费 / 钱如何到达 PetFinder.my、收容所或个人救助者 / 哪些支付或赞助钩子是模拟的 / Notebook 中的模型验证方法 / 每 1000 活跃用户的月度托管+推理成本 vs 预期筹款额
- 截止：**2027-02-28 23:59 UTC**（当前 2026-12-17，剩余约 2.4 个月）
- 当前 44 支队伍 / 43 份提交 → **竞争极少，只要交付完整就有很大机会**
- 硬性约束：**不得抓取或查询 PetFinder.my 线上站点/APP**；纯数字化；无实物周边；Notebook 与 Writeup 截止后自动公开（不能放密钥）

## 2. 评分权重（决定投入方向）
| 类别 | 权重 | 关键得分点 |
|---|---|---|
| Data Science & Modeling | 30% | ML 真正解决产品问题；Notebook 有严谨验证、合理基线、诚实误差分析 |
| Impact & Viability | 30% | 用户活动→资金的可行路径；用户/宠物主/赞助商付费的合理理由；防机器人/滥用的实用防护 |
| Functionality & UX | 20% | 对新输入可靠运行、交互直观、与 Notebook 模型衔接干净、边界情况不崩 |
| Operating Cost & Margin | 10% | 每 1000 用户成本 vs 预期筹款；静态托管/缓存/客户端推理更优 |
| Writeup & Demo Video | 10% | 讲清问题、方法、成本、验证结果、局限；视频 ≤3 分钟 |

分类奖：Budget Deployment（近零成本）/ Community Engagement（社区参与 + 防刷）/ Premium Feature（宠物主愿意付费几美元的功能）

## 3. 产品：FurFund —— "领养即赞助"的闭环募资系统

### 3.1 一句话
把 PetFinder.my 的领养数据变成**可解释的募资决策引擎**：告诉收容所哪只动物最值得推、该向赞助者要多少钱；告诉赞助者该赞助谁、这份钱买到什么。

### 3.2 用户角色与付费方
| 角色 | 做什么 | 付不付钱 |
|---|---|---|
| 赞助者 Sponsor | 一次性/订阅赞助某只动物，查看资金去向 | **付钱**（模拟支付） |
| 领养人 Adopter | 领养后被邀请转成月度赞助（转化模型决定时机与金额） | **付钱**（订阅） |
| 收容所 Shelter | 管理动物页、募资活动、查看资金部署建议 | **付钱**（Shelter Pro，RM 39/mo） |
| 品牌赞助商 Brand | 冠名某个具体募资活动 | **付钱**（赞助位） |
| 平台 | 收取 5% 平台费，其余流向动物照护 | 收入来自 5% + Shelter Pro |

### 3.3 资金流（模拟钩子，Writeup 中明确声明）
赞助者付款 → 平台记录 → 按比例拆分：85% 动物照护 / 10% 收容所运营 / 5% 平台费 → 生成收据与"这笔钱买到了什么"→ 模拟结算到收容所（demo 中为模拟转账，含流水号）。所有支付均为 **simulated**（沙盒结算页 + 明确标注），无真实扣款、无外部支付 API。

### 3.4 核心功能
1. **宠物主页**：照片、品种、年龄、体型、健康、绝育、疫苗、州、领养费 + 4 个模型输出
2. **Adoption Readiness（领养就绪度 0–100）**：ML 预测的领养速度分布 → 决定"优先推领养还是优先推募资"
3. **每月照护成本估算（RM/月）**：照护成本模型 → 赞助档位的锚点
4. **Funding Gap & Support Priority**：资金缺口与资源投放优先级排序（收容所运营看板）
5. **个性化赞助档位**：RM 10 / 25 / 50 / 100 + "这笔钱买到什么"
6. **模拟结账 → 收据 → 资金分配明细**
7. **订阅式赞助**（adopter → monthly sponsor 转化漏斗 + 模型驱动的挽留/加档建议）
8. **社区排行榜**：积分 + **反滥用信任分**过滤（Community Engagement Award 抓手）
9. **Shelter Pro 控制台**：多动物活动页、预算部署建议、CSV 导出（付费档演示）
10. **成本面板**：每 1000 活跃用户月度成本 vs 预期筹款（rubric 硬要求，且产品内可见更可信）

## 4. ML 建模计划（全部在服务器 GPU 箱训练 + 在 Notebook 复现）

### M1 领养就绪度模型（分类：AdoptionSpeed 0–4）
- 特征：类型、品种(1/2)、性别、成熟体型、疫苗/绝育/健康、年龄(分箱)、领养费、州、照片数、图片数量统计、品种平均成熟度/体重先验
- 基线：多数类 (acc≈0.419) → 逻辑回归 (acc≈0.36) → CatBoost (acc≈0.42–0.45) → +图像 embedding 融合 (acc≈0.45+)
- 验证：5 折分层 CV，报 accuracy / macro-F1 / log-loss + 混淆矩阵；**诚实误差分析**：标签噪声（部分图片非该动物）、长尾品种、类别不平衡

### M2 照护成本 / 定价模型（回归）
- 真实标签用 **Fee**（领养费 RM），可从属性预测（CatBoost regressor，5 折 CV，MAE/RMSE/R² vs 均值基线）
- 赞助金额建议 = f(预测 Fee, 健康标记, 年龄, 体型) → 定价规则 + 敏感性分析
- 诚实说明：Fee 只是经济价值的弱代理，生产系统应由真实赞助数据重训

### M3 赞助者-宠物匹配（排序）
- 宠物分段（species × size × age × health，k-means on embeddings）→ 每段的真实领养速度分布
- 验证：**个性化排序 vs 全局排序** 在 fast-adoption 精确率@10 / NDCG@10 上的对比（CV），证明"按段个性化"真的更准
- 段内排序 = 预测就绪度 + 资金缺口

### M4 反滥用 / bot 过滤（分类）
- 特征：每小时事件数、爆发度、捐赠金额熵、浏览/捐赠比、账号内 IP 数、昼夜画像、账号年龄 vs 活跃度、整数金额偏好、重复金额串
- 标注：用文档化的**合成对抗生成器**（爆发型 bot、脚本农场、袜子马甲、情绪化灌水）+ 合法流量生成器
- 验证：ROC-AUC / PR-AUC / Recall@1%FPR；真实流量无标签 → 明确写明局限与"上线后用真实遥测重训"

### M5 领养人→赞助人转化（诚实定位）
- 无真实标签 → 只做**先验 + 蒙特卡洛漏斗模拟**给出带误差棒的期望值，并写明上线后用真实遥测重训
- 决策规则（金额、渠道、时机）由此推导

## 5. 工程与交付
- 服务器：`192.168.210.199:49156`（GTX 1080Ti 11GB，conda base，kaggle.json 已配）→ 训练与批量预计算
- 产物：`pets.json`（每只动物的模型输出 + 展示字段）、`segments.json`、`donation_tiers.json`、`trust_model.json`（或内联）→ 静态托管，**推理成本 = 0**
- 应用：静态 SPA（无构建步骤）+ 可选轻量后端（Node/Python HTTP）→ 通过「发布为应用」部署公开链接
- Notebook：`notebooks/` 目录，端到端可跑，Kaggle 上公开
- 视频：Playwright 驱动浏览器录制 + ffmpeg 合成 ≤3 分钟
- Writeup：≤1500 词，含成本测算表

## 6. 提交机制（已探明）
- Kaggle CLI / API Key 可读写竞赛数据（已验证）
- **Writeup 写入端点需浏览器会话**，API Key 返回 401：
  - `competitions.HackathonService/CreateHackathonWriteUp` / `UpdateHackathonWriteUp`
  - `discussions.WriteUpsService/CreateWriteUp` / `UpdateWriteUp`
  - `competitions.HackathonService/GetHackathonWriteupChecklist` / `GetHackathonSubmissionRuleSet`
  - → 最终提交走**浏览器自动化**（必要时请用户完成登录）
- Notebook 可用 `kaggle kernels push` 上传；公开性用浏览器或 `kernels.KernelsService` 端点调整
- ⚠️ 用户要求：不要频繁触发验证邮件 → 全程使用已配置的 API Key / 已登录会话，不做重复的账号级操作；如遇验证拦截立即停下并通知用户

## 7. 里程碑
| # | 事项 | 状态 |
|---|---|---|
| 1 | 数据下载 + 核对 | 进行中 |
| 2 | 特征工程 + 表格基线 + CV | 待办 |
| 3 | 图像模型 + 融合 | 待办 |
| 4 | 募资决策层模型（需求指数/定价/匹配/反滥用） | 待办 |
| 5 | Web 应用 | 待办 |
| 6 | 部署 + 成本测算 | 待办 |
| 7 | 公开 Notebook | 待办 |
| 8 | 演示视频 + 素材 | 待办 |
| 9 | Writeup + 提交 | 待办 |
