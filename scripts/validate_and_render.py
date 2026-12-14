#!/usr/bin/env python3
"""meta-prompt-generator 的结构校验与渲染脚本（仅用 Python 标准库）。

用法：
    python3 validate_and_render.py --file prompt.json
    python3 validate_and_render.py --json '{"role": "..."}'
    python3 validate_and_render.py < prompt.json

退出码：
    0  校验通过，stdout 为可直接交付的单个 markdown 代码块
       若有 [空洞词] 警告，写到 stderr，不混入 stdout
    1  校验失败，stdout 以 VALIDATION_FAILED 开头并逐条列出问题

可选参数：
    --allow-placeholders  任务本身要处理占位符字面时，跳过占位符检查
"""

import argparse
import json
import re
import sys

REQUIRED_FIELDS = ("role", "workflow_steps", "guardrails", "examples", "output_format")
MIN_EXAMPLES = 2
MAX_EXAMPLES = 5

HOLLOW_PHRASES = (
    "尽可能专业",
    "尽可能高质量",
    "尽可能有深度",
    "尽可能完美",
    "大师级",
    "顶级",
    "顶尖",
    "极致",
    "匠心",
    "史诗级",
    "有灵魂",
    "有温度",
    "震撼人心",
    "令人惊艳",
    "完美呈现",
    "尽善尽美",
    "高质量",
    "高水准",
    "专业水准",
    "有深度",
    "深刻",
    "全方位",
    "一站式",
    "世界级",
    "行业领先",
    "world-class",
    "best-in-class",
    "state-of-the-art",
    "cutting-edge",
)

# 只拦截明确的留空占位符；TODO、{{变量}}、“（填写邮箱）”等可能本身是任务内容，不拦截。
# 任务本身要处理这些字面（如“找出文中的占位符”）时，用 --allow-placeholders 放行。
PLACEHOLDER_PATTERNS = (
    re.compile(r"[\[【<](?:待填|待补充|占位|请填写|请补填)[^\]】>]*[\]】>]"),
    re.compile(r"[（(](?:待填|待补充|占位|此处填写|请填写)[^）)]*[）)]"),
    re.compile(r"<[^<>\n]{0,16}(?:待填|待补充|占位)[^<>\n]{0,16}>"),
    re.compile(r"<[^<>\n]{1,40}\s+name>"),
    re.compile(r"\[(?:your|the)\s+[^\]\n]{1,30}\]", re.I),
)


def is_filled(value):
    """字段必须是含实际内容的字符串。"""
    return isinstance(value, str) and value.strip() != ""


def iter_strings(node, path="root"):
    """递归遍历 JSON 中所有字符串值，便于统一扫描空洞词与占位符。"""
    if isinstance(node, str):
        yield path, node
    elif isinstance(node, list):
        for index, item in enumerate(node):
            yield from iter_strings(item, f"{path}[{index}]")
    elif isinstance(node, dict):
        for key, value in node.items():
            yield from iter_strings(value, f"{path}.{key}")


def validate(payload, allow_placeholders=False):
    """返回 (errors, warnings)；errors 为空列表代表校验通过。"""
    errors = []
    warnings = []

    if not isinstance(payload, dict):
        return (
            [
                "根节点必须是 JSON 对象，且包含 role / workflow_steps / "
                "guardrails / examples / output_format 五个字段"
            ],
            [],
        )

    for field in REQUIRED_FIELDS:
        if field not in payload:
            errors.append(f"缺少必填字段 `{field}`")

    extra_fields = sorted(set(payload) - set(REQUIRED_FIELDS))
    if extra_fields:
        errors.append(
            "存在多余字段 " + "、".join(f"`{name}`" for name in extra_fields)
            + "，只允许 role / workflow_steps / guardrails / examples / output_format"
        )

    role = payload.get("role")
    if not is_filled(role):
        errors.append("`role` 必须是非空字符串，写清下游模型的身份与核心目标")
    elif len(role.strip()) < 10:
        errors.append("`role` 少于 10 个字符，角色定位过于单薄")

    steps = payload.get("workflow_steps")
    if not isinstance(steps, list) or not steps:
        errors.append("`workflow_steps` 必须是非空数组，至少 1 个执行步骤")
    elif not all(is_filled(step) for step in steps):
        errors.append("`workflow_steps` 中存在空步骤或非字符串步骤")

    guardrails = payload.get("guardrails")
    if not isinstance(guardrails, list) or not guardrails:
        errors.append("`guardrails` 必须是非空数组，至少 1 条负向红线")
    elif not all(is_filled(item) for item in guardrails):
        errors.append("`guardrails` 中存在空条目或非字符串条目")

    examples = payload.get("examples")
    if not isinstance(examples, list):
        errors.append("`examples` 必须是数组")
    elif len(examples) < MIN_EXAMPLES:
        errors.append(
            f"`examples` 仅 {len(examples)} 组，至少需要 {MIN_EXAMPLES} 组少样本示例"
        )
    elif len(examples) > MAX_EXAMPLES:
        errors.append(
            f"`examples` 有 {len(examples)} 组，最多 {MAX_EXAMPLES} 组；请删减或合并同类示例"
        )
    else:
        for index, example in enumerate(examples):
            if not isinstance(example, dict):
                errors.append(
                    f"`examples[{index}]` 必须是包含 input 与 output 的对象"
                )
                continue
            if not is_filled(example.get("input")):
                errors.append(f"`examples[{index}].input` 缺失或为空")
            if not is_filled(example.get("output")):
                errors.append(f"`examples[{index}].output` 缺失或为空")

    output_format = payload.get("output_format")
    if not is_filled(output_format):
        errors.append("`output_format` 必须是非空字符串，写清输出结构与约束")

    for path, text in iter_strings(payload):
        for phrase in HOLLOW_PHRASES:
            if phrase in text:
                warnings.append(
                    f"[空洞词] {path} 含“{phrase}”，若非任务内容请改写为可验证的具体动作"
                )
        for pattern in () if allow_placeholders else PLACEHOLDER_PATTERNS:
            match = pattern.search(text)
            if match:
                errors.append(
                    f"[占位符] {path} 含“{match.group(0)}”，请填入真实内容"
                )

    return errors, warnings


def render(payload):
    """把通过校验的 JSON 渲染为单个 markdown 代码块。"""
    lines = ["# Role", payload["role"].strip(), ""]

    lines.append("# Workflow & Rules")
    for index, step in enumerate(payload["workflow_steps"], 1):
        lines.append(f"{index}. {step.strip()}")
    lines.append("")

    lines.append("# Guardrails")
    for item in payload["guardrails"]:
        lines.append(f"- {item.strip()}")
    lines.append("")

    lines.append("# Examples")
    for example in payload["examples"]:
        lines.extend(
            [
                "<example>",
                "<input>",
                example["input"].strip(),
                "</input>",
                "<output>",
                example["output"].strip(),
                "</output>",
                "</example>",
                "",
            ]
        )
    while lines and lines[-1] == "":
        lines.pop()

    lines.extend(["", "# Output Format", payload["output_format"].strip()])
    body = "\n".join(lines).strip()

    longest_run = max((len(match) for match in re.findall(r"`+", body)), default=0)
    fence = "`" * max(3, longest_run + 1)
    return f"{fence}markdown\n{body}\n{fence}"


def read_payload(args):
    """按 --file / --json / 标准输入三种方式取回 JSON。"""
    if args.file and args.json_text:
        raise ValueError("--file 与 --json 不能同时使用")
    if args.file:
        with open(args.file, encoding="utf-8-sig") as handle:
            return json.load(handle)
    if args.json_text:
        return json.loads(args.json_text.lstrip("\ufeff"))
    if sys.stdin.isatty():
        raise ValueError("未收到 JSON：请用 --file、--json 传入，或通过标准输入提供")
    return json.loads(sys.stdin.buffer.read().decode("utf-8-sig"))


def fail(errors):
    print("VALIDATION_FAILED")
    for error in errors:
        print(f"- {error}")
    return 1


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="校验下游提示词 JSON，通过后渲染为单个 markdown 代码块"
    )
    parser.add_argument("--file", help="JSON 文件路径")
    parser.add_argument("--json", dest="json_text", help="直接传入 JSON 字符串")
    parser.add_argument(
        "--allow-placeholders",
        action="store_true",
        help="任务本身要处理占位符字面时使用，跳过占位符检查",
    )
    args = parser.parse_args(argv)
    # 固定输出编码，避免中文 Windows 上按 GBK 写出时遇到无法编码的字符而崩溃
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

    try:
        payload = read_payload(args)
    except (OSError, ValueError) as error:
        return fail([f"读取 JSON 失败：{error}"])

    errors, warnings = validate(payload, allow_placeholders=args.allow_placeholders)
    if errors:
        return fail(errors)

    for warning in warnings:
        print(warning, file=sys.stderr)
    print(render(payload))
    return 0


if __name__ == "__main__":
    sys.exit(main())
