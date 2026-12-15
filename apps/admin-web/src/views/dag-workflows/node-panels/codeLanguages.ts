export type CodeLanguage = 'javascript' | 'python';

export const CODE_LANGUAGE_LABELS: Record<CodeLanguage, string> = {
  javascript: 'JavaScript',
  python: 'Python',
};

export const CODE_LANGUAGE_OPTIONS: Array<{ label: string; value: CodeLanguage }> = [
  { label: 'JavaScript', value: 'javascript' },
  { label: 'Python', value: 'python' },
];

/** Naive UI dropdown options use `key` for the selected value. */
export const CODE_LANGUAGE_DROPDOWN_OPTIONS = CODE_LANGUAGE_OPTIONS.map((item) => ({
  label: item.label,
  key: item.value,
}));

export function normalizeCodeLanguage(value: unknown): CodeLanguage {
  return String(value ?? '').toLowerCase().includes('java') ? 'javascript' : 'python';
}

export const CODE_TEMPLATES: Record<CodeLanguage, string> = {
  javascript: `// 在这里，您可以通过 'params' 获取节点中的输入变量，并通过 'ret' 输出结果
// 'params' 和 'ret' 已经被正确地注入到环境中
// 下面是一个示例，获取节点输入中参数名为'input'的值：
// const input = params.input;
// 下面是一个示例，输出一个包含多种数据类型的 'ret' 对象：
// const ret = { "name": '小明', "hobbies": ["看书", "旅游"] };

async function main({ params }: Args): Promise<Output> {

    var auto_text = params.auto_text;
    var content = params.content + params.end_content;
    if(auto_text&&auto_text!='无'){
        content = auto_text;
    }

    // 构建输出对象
    const ret = {
        "content": content
    };

    return ret;
}
`,
  python: `# 在这里，您可以通过 'params' 获取节点中的输入变量，并通过 'ret' 输出结果
# 'params' 和 'ret' 已经被正确地注入到环境中
# 下面是一个示例，获取节点输入中参数名为'input'的值：
# def main(params: Args):
#     input = params.input
#     # 下面是一个示例，输出一个包含多种数据类型的字典：
#     ret: Output = { "name": '小明', "hobbies": ["看书", "旅游"] }
#     return ret

async def main(params: Args):
    var_auto_text = params.auto_text
    return { "content": var_auto_text }
`,
};

export function isBundledTemplate(code: string): boolean {
  const text = String(code || '').trim();
  if (!text) return true;
  return (Object.keys(CODE_TEMPLATES) as CodeLanguage[]).some(
    (language) => CODE_TEMPLATES[language].trim() === text,
  );
}

/** Keep custom code; swap bundled/blank sample when the language changes. */
export function codeForLanguage(code: string, next: CodeLanguage): string {
  return isBundledTemplate(code) ? CODE_TEMPLATES[next] : String(code || '');
}
