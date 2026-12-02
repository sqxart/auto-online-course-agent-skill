# mooc-agent-skill

## 按课程平台安装

| 你的课程 | 技能 | 用法示例 |
| --- | --- | --- |
| 中国大学 MOOC、学校云 SPOC | [mooc-study](skills/mooc-study/SKILL.md) | “核对这门课的课件目录，列出已完成和待学的小节。” |
| 学习通、超星 | [chaoxing-study](skills/chaoxing-study/SKILL.md) | “把这门课的已批阅测验整理成复习卡，保留平台给出的正确答案。” |

从[平台技能发布页](https://github.com/sqxart/auto-online-course-agent-skill/releases/tag/platform-skills-2026-12-02)下载对应的 ZIP，将其中的同名文件夹放进宿主的技能目录。也可以从本仓库的 `skills/` 复制该文件夹。在使用 `~/.agents/skills` 的宿主中，安装后的入口分别是 `~/.agents/skills/mooc-study/SKILL.md` 和 `~/.agents/skills/chaoxing-study/SKILL.md`。新开会话，按技能名调用即可。在线巡检需要当前宿主提供浏览器通道和自己的课程登录态。已有字幕或已批阅材料可以直接在本地整理。

## 旧版 Runner

> 安全优先、可断点续跑、由 AI agent 监督的 MOOC（超星学习通、中国大学MOOC）任务点完成工具。
> 核心卖点不是"刷得快"，而是"刷得稳"：真实播放、风控感知、异常才叫人；
> **默认无头 Runner，不占用你的电脑；登录自适应（凭据登录前获取、通道自动降级）。**

### 早期独立预览版 course-study-v2

本仓库同时收录 [course-study-v2](course-study-v2/README.md)，版本 **2.0.0-preview.10**。
新版包含 Codex/ZCode/DSH 适配、任务巡检与断点恢复、混淆字体读题、作业取题与交付工具、媒体与弹题守卫、独立安装及隐私导出。
preview.10 更新了 DSH 外部 Chrome/MCP 流程、整包安装校验、单次 OCR 补读和选项证据预检，并精简 Codex 事务请求；真实 token 与整课耗时节省仍待对照验证。
请先读 [使用说明](course-study-v2/README.md) 和 [验证边界](course-study-v2/references/validation.md)，明确调用 `$course-study-v2` 后使用。

新版安装入口是 `course-study-v2/SKILL.md`；仓库根目录的 `SKILL.md` 继续对应下文旧版。
公开包排除私人凭据、姓名、学校、班级、学号、课程实例、截图、浏览器配置和本机运行日志；本机开发 Git 历史不随新版包上传。
现有仓库的公开来源与 MIT 许可保留，旧 Git 历史不会被普通提交改写。

## 定位

GitHub 上刷课工具很多（API 伪造心跳的 CLI、油猴脚本、AI 答题），但几乎全部以
"尽快完成"为导向。本项目的差异化：

1. **安全模式是一等公民** —— 真实 2 倍速播放（官方最高档）、每日任务点上限检测、
   弹题处理、字体混淆题目处理、节奏模拟，而不是把风控当副作用。
2. **Agent skill 形态** —— 确定性工作交给脚本（Runner），LLM agent 只处理异常
   （测验读题、弹窗、验证码）。SKILL.md 是 harness 无关的运行手册，
   任何能跑命令行和截图的 agent（ZCode / Claude Code / Codex / OpenClaw…）都能当监督者。
   Runner 无头运行，**挂机不占用电脑**；登录自适应：**每次登录前先问用户本次账号**
   （密码只由用户本地告知，或扫码），通道自动降级（密码→扫码/短信），
   **不存储不复用任何历史登录信息**，账号数据只保留本地。
3. **页面知识是一等资产** —— `knowledge/` 里沉淀 iframe 结构、选择器、接口知识、
   坑清单，这是最难获得的部分，油猴脚本等其他产品线也从这里生成。

## 当前状态：骨架期（Phase 1–2）

- [x] 仓库骨架与文档
- [x] 知识库 `knowledge/chaoxing.md` + `knowledge/icourse163.md`（实测浏览器侧知识 + 上游接口知识）
- [x] 运行手册 `SKILL.md`（**双平台**：Runner 默认形态 + 凭据获取流程 + 平台路由 +
      分平台 paused 词表处理表，skill 名 `auto-online-course-agent-skill`）
- [x] 保活脚本独立版 `scripts/keepalive.js`（实测 v2.1）+ 监督者变体
      `scripts/keepalive.supervisor.js`（标题信标，供远程低频轮询）
- [x] Runner MVP（icourse163）— `platforms/icourse163/`：自动发现任务 + **自适应登录
      （密码/短信/扫码）** + 真实播放循环
- [x] Runner（chaoxing）— `platforms/chaoxing/`：结构就绪；实测发现学习通风控会切出
      无头会话 → 学习通使用**可见浏览器监督模式**，机制与限制见 field-notes
- [x] 凭据层 — `credentials.example.json` 模板（`credentials.local.json` 已 gitignore，
      多账号 `--account` 选择）；每次登录前监督者询问用户本次账号（安全规则第 11 条）
- [ ] chaoxing Runner 实测收敛 + core/ 引擎提取（等两平台 runner 实测后提炼公共部分）— Phase 2 收尾
- [ ] 模式配置化 / 多账号并发 — Phase 3
- [ ] 油猴脚本产品线 — Phase 4

## 使用

现阶段请阅读 [SKILL.md](SKILL.md)（给 agent 看的运行手册）；
人类读者看 [docs/architecture.md](docs/architecture.md) 了解设计。

## 免责声明

- 本项目仅供学习交流，使用者需自行承担账号风险，并遵守所在学校/平台的规定。
- 本项目**不伪造**学习进度上报、不绕过付费/权限控制；学习进度由平台真实记录的
  真实播放产生。
- 代码以 MIT 协议发布。接口与页面**事实知识**部分学习自
  [Samueli924/chaoxing](https://github.com/Samueli924/chaoxing)（GPL-3.0）等开源项目，
  未搬运其代码；如未来移植其代码，相应文件将遵循 GPL-3.0。

## 致谢

- [Samueli924/chaoxing](https://github.com/Samueli924/chaoxing) — 接口知识的主要参考
- [ocsjs/ocsjs](https://github.com/ocsjs/ocsjs) — 浏览器内脚本路线的多平台参考
