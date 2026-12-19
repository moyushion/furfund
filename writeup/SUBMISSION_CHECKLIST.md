# 提交清单 — PetFinder.my "AI Fur Good"

**截止：2027-02-28 23:59 UTC**（还有约 2 个月，不急，但视频和系统要保持在线到评审结束）

规则要点（来自官方 Submission Requirements 与 Eligibility）：
- 提交形式是 **Kaggle Writeup**（≤1500 词），每队一份，可反复修改
- 必须挂载：**公开 Notebook** + **Media Gallery**（封面 + 截图 + ≤3 分钟 YouTube 视频）+ **线上系统链接**
- Writeup 和挂载的 Notebook 在截止后自动公开
- **不要在 Writeup 里放任何 API key、密码或私有凭据**

### 平台自己的规则集（从 `GetHackathonSubmissionRuleSet` 拉的，比官网文档准）

competition id **179593** · 距截止 6,237,091 秒（≈72 天）

| 字段 | 要求 | 我们的状态 |
|---|---|---|
| `coverImages` | **正好 1 张**（min 1 / max 1） | `writeup/media/cover.png` ✅ 1 张 |
| `videos` | **至少 1 个** | `demo/furfund_demo.mp4` 2:14 ⏳ 待传 YouTube |
| `bodyWords` | 正文 ≥ 30 词 | 1446 词 ✅ |
| `legacyRequireLinks` | 需要正文里的外链 | 线上系统 / Notebook / GitHub 三个链接都在正文 ✅ |
| `images` / `notebooks` / `datasets` / `models` | 无数量下限 | 10 张截图 + 公开 Notebook，按需挂 |

---

## ✅ 已经准备好的（不用你做）

| # | 交付物 | 位置 / 链接 | 状态 |
|---|---|---|---|
| 1 | 线上系统 | https://furfund-petfinder.app.workbuddy.host/?sharecode=TLXGEQJSQI | ✅ 评委视角检查 23/23 通过 |
| 2 | 公开仓库 | https://github.com/moyushion/furfund | ✅ public，最新提交 `dc50cde`，克隆后一条命令可跑 |
| 3 | 公开 Notebook | https://www.kaggle.com/code/monyzliang/furfund-analysis | ✅ public，v22 COMPLETE，源码与本地逐字节一致 |
| 4 | Writeup 正文 | `writeup/furfund_writeup.filled.md` | ✅ 1446 词（连标题副标题 1467），20 个数字全部可追溯 |
| 5 | 演示视频 | `demo/furfund_demo.mp4` | ✅ 2:14，H.264，字幕内嵌，用的是 98% 全量照片 |
| 6 | Media Gallery 素材 | `writeup/media/` | ✅ cover.png + 10 张截图（与线上一致） |
| 8 | 照片覆盖 | 竞赛数据全量照片 | ✅ 884 / 900 只动物有真实照片（98%） |
| 9 | 仓库可运行性 | `git ls-tree` + 本地起服务 | ✅ 2419 个文件零缺失，克隆后一条命令可跑 |
| 7 | 视频上传说明 | `writeup/VIDEO_SCRIPT.md` | ✅ 含标题、描述文案 |

---

## ⬜ 需要你做的三件事

### 1️⃣ YouTube 上传视频

1. 打开 https://www.youtube.com/upload
2. 上传 `D:\KAGGLE\PetFinder.my\demo\furfund_demo.mp4`
3. **可见性必须选 Public 或 Unlisted**（规则要求评审期保持在线）
4. 标题用：`FurFund — AI Fur Good: an AI fundraising system for PetFinder.my`
5. 描述用 `writeup/VIDEO_SCRIPT.md` 里的那段
6. 把链接发我

> 附带好处：Kaggle 会自动转录你的视频，转录文本会进入 Writeup 的可搜索内容。

### 2️⃣ 加入 Hackathon + 登录（我需要你的登录态）

**你的账号目前还没加入这个 Hackathon** —— 没接受规则就建不了 Writeup。

1. 打开 https://www.kaggle.com/competitions/petfinder-ai-fur-good/writeups
2. 点 **Join Hackathon**，接受规则（可能需要勾选条款）
3. 如果需要登录，用你的 Kaggle 账号登录
4. 回我一句"好了"

然后我运行 `python scripts/submit_writeup.py`，它会：
- 打开 Writeup 页面（用已保存的浏览器 profile）
- 点 New Writeup
- **填好标题、副标题和 1446 词正文**
- 截图给你确认

剩下三步我们一起做：
- 在 **Project Files** 里挂载公开 Notebook `monyzliang/furfund-analysis`
- 在 **Media Gallery** 上传 `writeup/media/cover.png` 和 10 张截图 + YouTube 链接
- 点 **Submit**

### 3️⃣ 开通 Agent 邮箱（可选，但建议）

WorkBuddy 面板里开通后我就能读你的 QQ 邮箱，Kaggle 的失败通知能第一时间处理。
当前状态：`mcp__agent-mail` 返回 not_bound。

---

## 📋 提交前自查

- [ ] Writeup 正文 ≤1500 词（当前 1446 / 连标题副标题 1467）
- [ ] Writeup 里没有 API key / 密码 / 私有凭据
- [ ] 公开 Notebook 挂在 Project Files 下，且能从零跑通
- [ ] Media Gallery 有封面图、产品截图、YouTube 链接
- [ ] 视频 ≤3 分钟（当前 2:14）且公开可访问
- [ ] 线上系统链接能打开，且在评审期内保持在线
- [ ] GitHub 仓库链接可访问

---

## 🚨 两个容易踩的坑（我已经处理了，但提醒一下）

1. **分享链接后面不要加斜杠** —— `?sharecode=TLXGEQJSQI/` 会返回 403「链接不完整」。
   正确写法：`?sharecode=TLXGEQJSQI`（不带尾斜杠）。
2. **不要在 Writeup 里贴 YouTube 的私有链接** —— 必须是 Public 或 Unlisted。

---

## 📊 这份提交里最值得评委注意的三点

1. **推理成本为零** —— 所有模型输出离线算好、以静态 JSON 发布，反滥用模型在浏览器里跑。
   每千活跃用户的平台运营成本 **RM 1.70/月**；即使把漏斗转化率全部减半，仍是 RM 589 募资对
   RM 1.70 成本（346:1）。
2. **两处诚实的负面结果** —— 分段个性化没过自己的检验，已下线；照片统计没有提升就绪度分数。
   Writeup 里写明了为什么，包括第一版实验设计本身的缺陷。
3. **系统经得起测试** —— `scripts/judge_check.py` 像评委一样走完整套流程，23 项断言全过；
   仓库克隆后一条命令即可运行。
