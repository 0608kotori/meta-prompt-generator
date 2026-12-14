# meta-prompt-generator

把一条原始需求编译成可以直接使用的下游 System Prompt：强制五字段结构、2~5 组少样本示例，拦截占位符并对空洞形容词告警，校验通过后统一渲染成一个 markdown 代码块。

## 为什么需要它

- 提示词写成散文，模型抓不到边界；
- 通篇“尽可能专业”，没有一个可验证动作；
- 示例缺失或某一类没有示例，输出容易漂移。

这个工具把上述问题变成硬性检查：结构不合格或出现占位符，直接拒绝输出；出现空洞形容词，给出警告由人工判断。

## 目录

```text
meta-prompt-generator/
├── SKILL.md                   # 技能说明：何时追问、怎么写、JSON 格式、怎么调脚本、列假设
├── LICENSE                    # MIT
├── scripts/
│   └── validate_and_render.py # 零依赖校验与渲染脚本
└── tests/
    ├── README.md               # 测试步骤、基线与已知局限
    └── customer_service_cases.json  # 10 条客服留言与标准答案
```

## 用法

```bash
python3 scripts/validate_and_render.py --file prompt.json
python3 scripts/validate_and_render.py --json '{"role": "..."}'
python3 scripts/validate_and_render.py < prompt.json
python3 scripts/validate_and_render.py --file prompt.json --allow-placeholders
```

输入 JSON 需要五个字段，不允许有其他字段：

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
- 校验失败：退出码 `1`，标准输出是 `VALIDATION_FAILED` 和逐条错误清单，按清单修正 JSON 后重跑。
- 警告（如有）写到标准错误，不会混进标准输出的代码块。
- 带 BOM 的 UTF-8 文件三种传入方式都可以直接读取；标准输入固定按 UTF-8 读取，输出固定为 UTF-8，不受中文 Windows 默认 GBK 编码影响。
- 任务本身要处理占位符字面（如“找出文案里的 `[请填写]`”）时，加 `--allow-placeholders` 跳过占位符检查。

## 校验规则

1. 五个字段齐全，`role` 至少 10 个字符，不允许出现其他字段；
2. `workflow_steps`、`guardrails` 非空；
3. `examples` 为 2~5 组，每组 `input`、`output` 都不能为空；
4. 对“尽可能专业、大师级、有灵魂、震撼人心”等空洞说法给出警告，不阻断输出；
5. 拦截 `[待填]`、`【待填】`、`[请填写]`、`（此处填写）`、`<your name>` 等留空占位符；`TODO`、`{{变量}}` 可能本身是任务内容，不拦截；
6. 渲染时外层围栏按正文里的反引号长度自动加长，正文含代码块也不会破坏格式。

脚本不检查以下三项，交付前需要人工自查：分类任务的示例是否符合取舍规则、假设是否合计不超过 3 条、Guardrails 是否写了追问或拒答门禁。

## 效果测试

`tests/` 下有固定的客服留言测试集（10 条，标准答案先于提示词固定）和运行说明。每次修改 `SKILL.md` 或脚本后按 [tests/README.md](tests/README.md) 重跑，并与记录的基线对比：不用技能直接写 9/10，用技能生成（执行者未看测试集）8/10。

## 适用边界

- 只负责提示词模板的结构与质量，不替用户执行业务任务；
- 脚本只能查格式，查不出内容是否敷衍（如“好好做”），内容质量仍需人工复核；
- 结构合格不等于内容正确，事实与领域判断仍需人工复核；
- 效果测试样本只有 10 条，结论仅供回归对比，不代表整体效果；
- 空洞词黑名单是有限列表，遇到新说法需要补进 `HOLLOW_PHRASES` 再重跑，不要绕过脚本手改输出。

## 许可证

MIT，见 [LICENSE](LICENSE)。
