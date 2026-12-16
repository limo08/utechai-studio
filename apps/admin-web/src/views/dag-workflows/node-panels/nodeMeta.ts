import type { DagNode } from '@/api/dag-workflows';

export type PanelKey =
  | 'start'
  | 'input'
  | 'output'
  | 'llm'
  | 'tool'
  | 'knowledgeWrite'
  | 'knowledgeSearch'
  | 'knowledgeDelete'
  | 'subworkflow'
  | 'code'
  | 'condition'
  | 'intent'
  | 'loop'
  | 'batch'
  | 'break'
  | 'continue'
  | 'variable'
  | 'setvariable'
  | 'asyncTask'
  | 'text'
  | 'jsonStringify'
  | 'jsonParse'
  | 'http'
  | 'dbInsert'
  | 'dbUpdate'
  | 'dbQuery'
  | 'dbDelete'
  | 'dbSql'
  | 'question'
  | 'parallel'
  | 'generic';

export interface NodeVisualMeta {
  key: string;
  label: string;
  description: string;
  color: string;
  tint: string;
  icon: string;
}

const ICON_PATHS: Record<string, string> = {
  start: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zm-4 9h7m-3-3 3 3-3 3',
  input: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zm-4 9h7m-3-3 3 3-3 3',
  output: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zm-4 9h7m-3-3 3 3-3 3',
  llm: 'M12 3l1.9 4.7L18.8 9.6l-4.9 1.9L12 16.3l-1.9-4.8L5.2 9.6l4.9-1.9L12 3zM18.5 15l.8 2 2 .8-2 .8-.8 2-.8-2-2-.8 2-.8.8-2z',
  tool: 'M12 3l8 4.5v9L12 21l-8-4.5v-9L12 3zm-8 4.5 8 4.5 8-4.5M12 12v9',
  subworkflow: 'M5 4h5v5H5zM14 15h5v5h-5zM10 6.5h2a2 2 0 0 1 2 2V15',
  code: 'M8.5 8 4 12l4.5 4M15.5 8 20 12l-4.5 4M13.5 6l-3 12',
  condition: 'M6.5 6h2M7.5 6v12M6.5 18h2M12 6v12M12 6h6M12 12h4',
  intent: 'M9 18h6M10 21h4M12 3a6 6 0 0 0-3.6 10.8c.5.4.9.9 1.1 1.5l.2 1.2h4.6l.2-1.2c.2-.6.6-1.1 1.1-1.5A6 6 0 0 0 12 3z',
  loop: 'M7 7h9a4 4 0 0 1 4 4v1M17 17H8a4 4 0 0 1-4-4v-1M5 9l2-2 2 2M19 15l-2 2-2-2',
  batch: 'M4 7l8-4 8 4-8 4-8-4zm0 5 8 4 8-4M4 17l8 4 8-4',
  break: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM9 9h6v6H9z',
  continue: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM9 8.5l3.5 3.5L9 15.5M13.5 8.5 17 12l-3.5 3.5',
  variable: 'M4 8V5a1 1 0 0 1 1-1h3M16 4h3a1 1 0 0 1 1 1v3M20 16v3a1 1 0 0 1-1 1h-3M8 20H5a1 1 0 0 1-1-1v-3M5 5h14v14H5zM8.5 8.5l7 7M15.5 8.5l-7 7',
  setvariable: 'M5 4h9a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-3M7.5 7l4 4M11.5 7l-4 4M17.5 14.5a2.2 2.2 0 1 0 0 4.4 2.2 2.2 0 0 0 0-4.4zM17.5 15.4v.2M17.5 17.8v.2',
  asyncTask: 'M6 3h9a2 2 0 0 1 2 2v7M6 3a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h7M7 7h6M7 11h5M18 14.5a2.2 2.2 0 1 0 0 4.4 2.2 2.2 0 0 0 0-4.4zM18 15.4v.2M18 17.8v.2',
  text: 'M5 5h14M5 12h9M5 19h14M18 9l2 2-2 2',
  json: 'M9 4C6.5 4 7.5 9 6.5 12c1 3 0 8 2.5 8M15 4c2.5 0 1.5 5 2.5 8-1 3 0 8-2.5 8',
  http: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM3 12h18M12 3c2.5 2.5 2.5 15 0 18M12 3c-2.5 2.5-2.5 15 0 18',
  database: 'M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3zm0 0v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3',
  question: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM9.5 9.3a2.6 2.6 0 1 1 3.8 2.2c-.8.5-1.3 1-1.3 2M12 17h.01',
  knowledge: 'M6 4h9a2 2 0 0 1 2 2v14H8a2 2 0 0 1-2-2V4zM9 8h5M9 12h5M17 8h1a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-1',
  memory: 'M12 4a8 8 0 0 0-8 8v3a2 2 0 0 0 2 2h1V11H5M12 4a8 8 0 0 1 8 8v3a2 2 0 0 1-2 2h-1V11h2M9 20h6',
  image: 'M4 5h16v14H4zM8 10a1.5 1.5 0 1 0 0-3 1.5 1.5 0 0 0 0 3zM4 17l5-5 4 4 3-2 4 4',
  video: 'M4 6h11v12H4zM15 10l5-3v10l-5-3',
  conversation: 'M4 5h16v11H9l-5 4V5z',
  message: 'M5 6h14v10H9l-4 3V6zM8 10h8M8 13h5',
  more: 'M5 12h.01M12 12h.01M19 12h.01',
};

export const NODE_VISUALS: Record<string, NodeVisualMeta> = {
  start: { key: 'start', label: '开始', description: '工作流的起始节点', color: '#5B61FF', tint: '#F1F2FF', icon: ICON_PATHS.start },
  input: { key: 'input', label: '输入', description: '支持中间过程的信息输入', color: '#5B61FF', tint: '#F1F2FF', icon: ICON_PATHS.input },
  output: { key: 'output', label: '输出', description: '节点从“消息”更名为“输出”，支持中间过程的消息输出，支持流式和非流式两种方式', color: '#5B61FF', tint: '#F1F2FF', icon: ICON_PATHS.output },
  llm: { key: 'llm', label: '大模型', description: '调用大语言模型,使用变量和提示词生成回复', color: '#1D2129', tint: '#F3F4F6', icon: ICON_PATHS.llm },
  tool: { key: 'tool', label: '插件', description: '调用插件工具完成特定任务', color: '#7B61FF', tint: '#F3F0FF', icon: ICON_PATHS.tool },
  subworkflow: { key: 'subworkflow', label: '工作流', description: '调用其他工作流', color: '#4FBF63', tint: '#EBF9EE', icon: ICON_PATHS.subworkflow },
  code: { key: 'code', label: '代码', description: '编写代码，处理输入变量来生成返回值', color: '#00B2B2', tint: '#E8F8F8', icon: ICON_PATHS.code },
  condition: { key: 'condition', label: '选择器', description: '连接多个下游分支，若设定的条件成立则仅运行对应的分支，若均不成立则只运行“否则”分支', color: '#00B2B2', tint: '#E8F8F8', icon: ICON_PATHS.condition },
  intent: { key: 'intent', label: '意图识别', description: '用于用户输入的意图识别，并将其与预设意图选项进行匹配。', color: '#00B2B2', tint: '#E8F8F8', icon: ICON_PATHS.intent },
  loop: { key: 'loop', label: '循环', description: '用于通过设定循环次数和逻辑，重复执行一系列任务', color: '#00B2B2', tint: '#E8F8F8', icon: ICON_PATHS.loop },
  batch: { key: 'batch', label: '批处理', description: '通过设定批量运行次数和逻辑，运行批处理体内的任务', color: '#00B2B2', tint: '#E8F8F8', icon: ICON_PATHS.batch },
  break: { key: 'break', label: '终止循环', description: '立即终止当前循环体或批处理体的执行，退出循环后继续执行循环节点后续的流程', color: '#00B2B2', tint: '#E8F8F8', icon: ICON_PATHS.break },
  continue: { key: 'continue', label: '继续循环', description: '跳过当前轮次剩余的节点，直接进入下一次循环或批处理', color: '#00B2B2', tint: '#E8F8F8', icon: ICON_PATHS.continue },
  variable: { key: 'variable', label: '变量聚合', description: '对多个分支的输出进行聚合处理', color: '#00B2B2', tint: '#E8F8F8', icon: ICON_PATHS.variable },
  setvariable: { key: 'setvariable', label: '设置变量', description: '设置指定变量的值', color: '#00B2B2', tint: '#E8F8F8', icon: ICON_PATHS.setvariable },
  asyncTask: { key: 'asyncTask', label: '异步任务', description: '触发在任务中心预定义的异步任务，创建新的任务运行实例。不阻塞主工作流运行，可在任务中心查看对应的实例状态', color: '#00B2B2', tint: '#E8F8F8', icon: ICON_PATHS.asyncTask },
  text: { key: 'text', label: '文本处理', description: '用于处理多个字符串类型变量的格式', color: '#4B85F1', tint: '#EEF4FF', icon: ICON_PATHS.text },
  jsonStringify: { key: 'jsonStringify', label: 'JSON 序列化', description: '用于把变量转化为JSON字符串', color: '#00B2B2', tint: '#E8F8F8', icon: ICON_PATHS.json },
  jsonParse: { key: 'jsonParse', label: 'JSON 反序列化', description: '用于把JSON字符串转化为变量', color: '#00B2B2', tint: '#E8F8F8', icon: ICON_PATHS.json },
  http: { key: 'http', label: 'HTTP 请求', description: '用于发送API请求，从接口返回数据', color: '#3B7BF6', tint: '#EDF3FF', icon: ICON_PATHS.http },
  dbSql: { key: 'dbSql', label: 'SQL自定义', description: '使用自定义 SQL 操作数据库', color: '#FE9F50', tint: '#FFF3E8', icon: ICON_PATHS.database },
  dbInsert: { key: 'dbInsert', label: '新增数据', description: '向表添加新数据记录，用户输入数据内容后插入数据库', color: '#FE9F50', tint: '#FFF3E8', icon: ICON_PATHS.database },
  dbUpdate: { key: 'dbUpdate', label: '更新数据', description: '更新数据表中的数据记录', color: '#FE9F50', tint: '#FFF3E8', icon: ICON_PATHS.database },
  dbQuery: { key: 'dbQuery', label: '查询数据', description: '查询数据表中的数据记录', color: '#FE9F50', tint: '#FFF3E8', icon: ICON_PATHS.database },
  dbDelete: { key: 'dbDelete', label: '删除数据', description: '删除数据表中的数据记录', color: '#FE9F50', tint: '#FFF3E8', icon: ICON_PATHS.database },
  knowledgeWrite: { key: 'knowledgeWrite', label: '知识库写入', description: '写入节点可以添加 文本类型的知识库，仅可以添加一个知识库', color: '#FE9F50', tint: '#FFF3E8', icon: ICON_PATHS.knowledge },
  knowledgeSearch: { key: 'knowledgeSearch', label: '知识库检索', description: '在选定的知识中,根据输入变量召回最匹配的信息,并以列表形式返回', color: '#FE9F50', tint: '#FFF3E8', icon: ICON_PATHS.knowledge },
  knowledgeDelete: { key: 'knowledgeDelete', label: '知识库删除', description: '删除知识库中的文档', color: '#FE9F50', tint: '#FFF3E8', icon: ICON_PATHS.knowledge },
  question: { key: 'question', label: '问答', description: '支持中间向用户提问问题,支持预置选项提问和开放式问题提问两种方式', color: '#3B7BF6', tint: '#EDF3FF', icon: ICON_PATHS.question },
  parallel: { key: 'parallel', label: '并行分支', description: '并行执行后续节点', color: '#00B2B2', tint: '#E8F8F8', icon: ICON_PATHS.asyncTask },
};

const EXTRA_VISUALS: NodeVisualMeta[] = [
  { key: 'sqlCustom', label: 'SQL自定义', description: '使用自定义 SQL 操作数据库', color: '#FE9F50', tint: '#FFF3E8', icon: ICON_PATHS.database },
  { key: 'longTermWrite', label: '长期记忆写入', description: '写入长期记忆', color: '#FE9F50', tint: '#FFF3E8', icon: ICON_PATHS.memory },
  { key: 'longTermSearch', label: '长期记忆检索', description: '检索长期记忆', color: '#FE9F50', tint: '#FFF3E8', icon: ICON_PATHS.memory },
  { key: 'imageGenerate', label: '图像生成', description: '根据提示词生成图像', color: '#EA4C89', tint: '#FFEFF5', icon: ICON_PATHS.image },
  { key: 'canvas', label: '画板', description: '在画板中编辑图像', color: '#EA4C89', tint: '#FFEFF5', icon: ICON_PATHS.image },
  { key: 'cutout', label: '抠图', description: '自动去除图像背景', color: '#EA4C89', tint: '#FFEFF5', icon: ICON_PATHS.image },
  { key: 'promptOptimize', label: '提示词优化', description: '优化图像提示词', color: '#EA4C89', tint: '#FFEFF5', icon: ICON_PATHS.image },
  { key: 'qualityEnhance', label: '画质提升', description: '提升图像清晰度', color: '#EA4C89', tint: '#FFEFF5', icon: ICON_PATHS.image },
  { key: 'videoGenerate', label: '视频生成', description: '根据提示词生成视频', color: '#3B7BF6', tint: '#EDF3FF', icon: ICON_PATHS.video },
  { key: 'videoExtractAudio', label: '视频提取音频', description: '从视频中提取音频', color: '#3B7BF6', tint: '#EDF3FF', icon: ICON_PATHS.video },
  { key: 'videoExtractFrames', label: '视频抽帧', description: '从视频中抽取关键帧', color: '#3B7BF6', tint: '#EDF3FF', icon: ICON_PATHS.video },
  { key: 'conversationCreate', label: '创建会话', description: '创建一个新会话', color: '#E6A23C', tint: '#FFF7E8', icon: ICON_PATHS.conversation },
  { key: 'conversationUpdate', label: '修改会话', description: '修改会话信息', color: '#E6A23C', tint: '#FFF7E8', icon: ICON_PATHS.conversation },
  { key: 'conversationDelete', label: '删除会话', description: '删除指定会话', color: '#E6A23C', tint: '#FFF7E8', icon: ICON_PATHS.conversation },
  { key: 'conversationList', label: '查询会话列表', description: '查询会话列表', color: '#E6A23C', tint: '#FFF7E8', icon: ICON_PATHS.conversation },
  { key: 'conversationHistoryGet', label: '查询会话历史', description: '查询会话历史消息', color: '#E6A23C', tint: '#FFF7E8', icon: ICON_PATHS.conversation },
  { key: 'conversationHistoryClear', label: '清空会话历史', description: '清空会话历史消息', color: '#E6A23C', tint: '#FFF7E8', icon: ICON_PATHS.conversation },
  { key: 'messageCreate', label: '创建消息', description: '创建一条消息', color: '#E6A23C', tint: '#FFF7E8', icon: ICON_PATHS.message },
  { key: 'messageUpdate', label: '修改消息', description: '修改消息内容', color: '#E6A23C', tint: '#FFF7E8', icon: ICON_PATHS.message },
  { key: 'messageDelete', label: '删除消息', description: '删除消息', color: '#E6A23C', tint: '#FFF7E8', icon: ICON_PATHS.message },
  { key: 'messageList', label: '查询消息列表', description: '查询消息列表', color: '#E6A23C', tint: '#FFF7E8', icon: ICON_PATHS.message },
];
for (const item of EXTRA_VISUALS) NODE_VISUALS[item.key] = item;

export function getVisual(key: string): NodeVisualMeta {
  return NODE_VISUALS[key] || NODE_VISUALS.tool;
}

/** Resolve the panel/visual key from a persisted DAG node. */
export function resolvePanelKey(node: { type: string; title?: string; config?: Record<string, any> }): PanelKey {
  const type = String(node.type || '');
  const title = String(node.title || '');
  const cfg = (node.config || {}) as Record<string, any>;
  const uiKind = String(cfg.uiKind || '');
  if (uiKind && NODE_VISUALS[uiKind]) return uiKind as PanelKey;
  if (type === 'input') return 'input';

  const titleText = title.toLowerCase();
  if (/http\s*请求/.test(titleText)) return 'http';
  if (/json.*反序列化|反序列化/.test(titleText)) return 'jsonParse';
  if (/json.*序列化|序列化/.test(titleText)) return 'jsonStringify';
  if (/大模型/.test(titleText)) return 'llm';
  if (/异步执行|异步任务/.test(titleText)) return 'asyncTask';
  if (/循环/.test(titleText) && (/内容页|无限循环|循环次数|使用数据|^循环/.test(titleText))) return 'loop';
  if (/批处理/.test(titleText)) return 'batch';
  if (/终止循环|结束循环/.test(titleText)) return 'break';
  if (/继续循环/.test(titleText)) return 'continue';
  if (/意图识别/.test(titleText)) return 'intent';
  if (/插件内容页/.test(titleText)) return 'tool';
  if (/数据库写入|新增数据/.test(titleText)) return 'dbInsert';
  if (/文本处理/.test(titleText)) return 'text';
  if (/知识库写入/.test(titleText)) return 'knowledgeWrite';
  if (/知识库检索/.test(titleText)) return 'knowledgeSearch';
  if (/聚合变量|变量聚合/.test(titleText)) return 'variable';
  if (/输入节点内容页|^输入$/.test(titleText)) return 'start';
  if (/输出节点内容页|^输出$/.test(titleText)) return 'output';
  if (/选择器/.test(titleText)) return 'condition';
  if (/问答节点|问答/.test(titleText) && /内容页|^问答$/.test(titleText)) return 'question';
  if (/^代码|代码节点/.test(titleText)) return 'code';
  if (/工作流内|工作流节点/.test(titleText)) return 'subworkflow';

  if (type === 'start') return 'start';
  if (type === 'end' || type === 'output') return 'output';
  if (type === 'llm') return 'llm';
  if (type === 'subworkflow') return 'subworkflow';
  if (type === 'code') return 'code';
  if (type === 'condition') return 'condition';
  if (type === 'intent') return 'intent';
  if (type === 'loop') return 'loop';
  if (type === 'batch') return 'batch';
  if (type === 'break') return 'break';
  if (type === 'continue') return 'continue';
  if (type === 'question') return 'question';
  if (type === 'http') return 'http';
  if (type === 'text') return 'text';
  if (type === 'parallel') return 'asyncTask';
  if (type === 'variable') return 'variable';
  if (type === 'setvariable') return 'setvariable';

  if (type === 'json') {
    if (/反序列化|deserialize|parse/i.test(title)) return 'jsonParse';
    if (/序列化|stringify/i.test(title)) return 'jsonStringify';
    if (cfg.mode === 'parse' || cfg.mode === 'deserialize') return 'jsonParse';
    if (cfg.mode === 'stringify' || cfg.mode === 'serialize') return 'jsonStringify';
    return 'jsonParse';
  }

  if (type === 'knowledge') {
    if (/写入/.test(title) || cfg.kind === 'write') return 'knowledgeWrite';
    if (/删除/.test(title) || cfg.kind === 'delete') return 'knowledgeDelete';
    return 'knowledgeSearch';
  }

  if (type === 'database') {
    const op = String(cfg.operation || '');
    const source = `${title} ${op}`;
    if (/sql/i.test(source)) return 'dbSql';
    if (/新增|insert|add|create/i.test(source)) return 'dbInsert';
    if (/更新|update/i.test(source)) return 'dbUpdate';
    if (/删除|delete|remove/i.test(source)) return 'dbDelete';
    return 'dbQuery';
  }

  if (type === 'tool') {
    if (/写入/.test(title) && /记忆/.test(title)) return 'longTermWrite' as PanelKey;
    if (/检索/.test(title) && /记忆/.test(title)) return 'longTermSearch' as PanelKey;
    return 'tool';
  }
  if (type === 'knowledgeSearch') return 'knowledgeSearch';
  if (type === 'knowledgeWrite') return 'knowledgeWrite';
  if (type === 'knowledgeDelete') return 'knowledgeDelete';
  if (type === 'dbInsert') return 'dbInsert';
  if (type === 'dbUpdate') return 'dbUpdate';
  if (type === 'dbQuery') return 'dbQuery';
  if (type === 'dbDelete') return 'dbDelete';
  if (type === 'dbSql') return 'dbSql';
  if (type === 'jsonStringify') return 'jsonStringify';
  if (type === 'jsonParse') return 'jsonParse';
  if (type === 'asyncTask') return 'asyncTask';
  return 'generic';
}

export function visualForNode(node: { type: string; title?: string; config?: Record<string, any> }): NodeVisualMeta {
  return getVisual(resolvePanelKey(node));
}
