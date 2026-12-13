# meta-prompt-generator

把一条原始需求编译成可以直接使用的下游 System Prompt：强制五字段结构、至少两组少样本示例、拦截空洞形容词与占位符，校验通过后统一渲染成一个 markdown 代码块。

## 为什么需要它

- 提示词写成散文，模型抓不到边界；
- 通篇“尽可能专业”，没有一个可验证动作；
- 示例缺失或只有一组，输出容易漂移。

这个工具把上述问题变成硬性检查：结构不合格、出现空洞词或占位符，直接拒绝输出。

## 目录

```text
meta-prompt-generator/
├── SKILL.md                   # 技能说明：角色、三阶段流程、约束、示例
└── scripts/
    └── validate_and_render.py # 零依赖校验与渲染脚本
```

## 用法

```bash
python3 scripts/validate_and_render.py --file prompt.json
python3 scripts/validate_and_render.py --json '{"role": "..."}'
python3 scripts/validate_and_render.py < prompt.json
```

输入 JSON 需要五个字段：

```json
{
  "role": "你是一名……，负责……",
  "workflow_steps": ["步骤一", "步骤二"],
  "guardrails": ["红线一"],
  "examples": [
    {"input": "……", "output": "……"},
    {"input": "……", "output": "……"}
  ],
  "output_format": "输出结构与字数约束"
}
```

- 校验通过：退出码 `0`，标准输出是一个完整的 `markdown` 代码块，可直接交付。
- 校验失败：退出码 `1`，输出 `VALIDATION_FAILED` 和逐条错误清单，按清单修正 JSON 后重跑。

## 校验规则

1. 五个字段齐全，`role` 至少 10 个字符；
2. `workflow_steps`、`guardrails` 非空；
3. `examples` 至少 2 组，每组 `input`、`output` 都不能为空；
4. 拦截“尽可能专业、大师级、有灵魂、震撼人心”等空洞说法，要求改写为可验证动作或结构规则；
5. 拦截 `{{...}}`、`[待填]`、`TODO` 一类占位符；
6. 渲染时外层围栏按正文里的反引号长度自动加长，正文含代码块也不会破坏格式。

## 适用边界

- 只负责提示词模板的结构与质量，不替用户执行业务任务；
- 结构合格不等于内容正确，事实与领域判断仍需人工复核；
- 空洞词黑名单是有限列表，遇到新说法需要补进 `HOLLOW_PHRASES` 再重跑，不要绕过脚本手改输出。

## 工作流（见 SKILL.md）

1. 阶段一：补齐目录结构与校验脚本；
2. 阶段二：端到端联调（反问门禁、直出、拦截自愈）；
3. 阶段三：Evals 评估表与减法调优，定型 v1.0。
