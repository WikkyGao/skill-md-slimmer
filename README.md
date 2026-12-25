# skill-md-slimmer · skill 精简师

对单个已有个人技能的 `SKILL.md` 做正文瘦身（「删一半」方法）：**量基线 → 找重复与超载 → 合并为单一权威表述 → 每条强规则配 1 正例 + 1 反例 → 细节下沉 references → 验证并产出前后对比报告**。

## 与 darwin-skill 的分工

| | skill-md-slimmer（本技能） | darwin-skill |
|---|---|---|
| 目标 | 正文更短、规则不重复、门禁不丢 | 技能在真实任务上表现更好 |
| 手段 | 基线度量、去重合并、强规则表、正反例、下沉 references | 9 维 rubric 评分、对照实跑、盲评、棘轮式保留或回滚 |
| 判据 | 行数/字符/引用/触发词/正反例覆盖可核对 | 实跑产出与基线盲评对比 |
| 不做什么 | 不评分、不做实跑进化、不改技能行为 | 不负责把长正文系统性删一半 |

需要「给技能打分、优化到实跑更好」用 darwin-skill；需要「把一份太长的 SKILL.md 删去重复、保留门禁」用本技能。二者可先后衔接：先瘦身，再评分或实跑验证。

## 使用

把目标技能目录交给本技能，自然语言触发即可，例如「帮我精简 `some-skill` 的 SKILL.md」「skill 瘦身，正文删一半」。

```bash
# 1) 改前基线
python3 scripts/skill_metrics.py <技能目录> --out /tmp/skill-before.json
# 2) 按 SKILL.md 六步精简并迁移 references
# 3) 改后对比与验证（引用/触发词/正反例/行数）
python3 scripts/skill_metrics.py <技能目录> --compare /tmp/skill-before.json
```

默认只改被点名的技能，留在本地工作区；不 git push、不发布 skillhub、不安装到 Agent 目录、不更新技能清单，除非用户明确要求。

## 目录结构

```
skill-md-slimmer/
├── SKILL.md                        # 8 条硬规则 + 六步流程 + 停止条件
├── references/
│   ├── checklist.md                # 可复用检查清单（基线/冗余信号/五类保留/验证/反模式）
│   └── report-template.md          # 前后对比报告模板与改写示例
├── scripts/
│   └── skill_metrics.py            # 基线统计、相对引用检查、触发词与正反例覆盖、前后对比
├── trigger-tests.json              # 触发与反触发用例（与 darwin-skill/其他任务区分）
├── README.md
└── LICENSE
```

## 触发测试

`trigger-tests.json` 覆盖正例（精简 SKILL.md、skill 瘦身、删一半、合并重复规则）与反例（darwin-skill 评分优化、新建技能、精简代码/文章），用于后续触发词评估。

## 许可

MIT License，见 `LICENSE`。
