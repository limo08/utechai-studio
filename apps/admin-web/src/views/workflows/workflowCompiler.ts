import type { WorkflowAgentStep, WorkflowGraph, WorkflowStage } from '@/api/dsh-workflows'

export interface WorkflowMetaInput {
  name: string
  description?: string
  whenToUse?: string
}

function js(value: unknown): string {
  return JSON.stringify(value === undefined ? '' : value)
}

function stageVar(index: number): string {
  return `step_${String(index + 1).padStart(2, '0')}`
}

function labelFor(stage: WorkflowStage, index: number): string {
  return stage.title?.trim() || `Stage ${index + 1}`
}

function emitAgent(
  target: string,
  prompt: string | undefined,
  fallback: string | undefined,
  label: string,
  indent: string,
): string[] {
  const lines: string[] = []
  const value = prompt?.trim() || ''
  lines.push(`${indent}${target} = await agent(${js(value)}, { label: ${js(label)} })`)
  if (fallback?.trim()) {
    lines.push(`${indent}if (${target} == null) ${target} = await agent(${js(fallback.trim())}, { label: ${js(`${label} (fallback)`)} })`)
  }
  return lines
}

function compileAgentStage(stage: WorkflowStage, index: number, indent: string): string[] {
  const variable = stageVar(index)
  return emitAgent(variable, stage.prompt, stage.fallbackPrompt, labelFor(stage, index), indent)
}

function compileParallelStage(stage: WorkflowStage, index: number, indent: string): string[] {
  const variable = stageVar(index)
  const agents: WorkflowAgentStep[] = (stage.agents ?? []).filter((agent) =>
    Boolean(String(agent?.prompt ?? '').trim()))
  if (agents.length === 0) {
    return [`${indent}${variable} = []`]
  }
  const lines = [`${indent}${variable} = await parallel([`]
  agents.forEach((agent, agentIndex) => {
    const entryLabel = agent.label?.trim() || `${labelFor(stage, index)} · ${String.fromCharCode(65 + (agentIndex % 26))}`
    lines.push(`${indent}  async () => {`)
    lines.push(`${indent}    let value = await agent(${js(agent.prompt)}, { label: ${js(entryLabel)} })`)
    if (agent.fallbackPrompt?.trim()) {
      lines.push(`${indent}    if (value == null) value = await agent(${js(agent.fallbackPrompt.trim())}, { label: ${js(`${entryLabel} (fallback)`)} })`)
    }
    lines.push(`${indent}    return value`)
    lines.push(`${indent}  },`)
  })
  lines.push(`${indent}])`)
  return lines
}

/**
 * Compile the visual stage graph into a DSH workflow script body.
 *
 * Prompt text is always emitted through JSON.stringify, never as template
 * literals, so arbitrary administrator text cannot break out of the JS string.
 * `runIf` is intentionally raw JavaScript: the admin UI labels it as an
 * expression and only system administrators can save or run definitions.
 */
export function compileWorkflowGraph(graph: WorkflowGraph | null | undefined, meta?: WorkflowMetaInput): string {
  const stages = (graph?.stages ?? []).filter((stage) => stage && stage.kind)
  const lines: string[] = []
  if (meta?.name) lines.push(`// Workflow: ${meta.name}`)
  if (meta?.description) lines.push(`// ${meta.description.replace(/\r?\n/g, ' ')}`)
  if (lines.length) lines.push('')

  stages.forEach((stage, index) => {
    const variable = stageVar(index)
    const title = stage.title?.trim()
    const inner: string[] = []
    if (title) inner.push(`  phase(${js(title)})`)
    if (stage.kind === 'parallel') inner.push(...compileParallelStage(stage, index, '  '))
    else inner.push(...compileAgentStage(stage, index, '  '))
    lines.push(`let ${variable} = null`)
    const runIf = stage.runIf?.trim()
    if (runIf) {
      lines.push(`if (${runIf}) {`)
      lines.push(...inner)
      lines.push('}')
    } else {
      lines.push(...inner.map((line) => line.replace(/^ {2}/, '')))
    }
    lines.push('')
  })

  const mode = graph?.result?.mode ?? 'object'
  const variables = stages.map((_, index) => stageVar(index))
  if (mode === 'array') {
    lines.push(`return [${variables.join(', ')}]`)
  } else if (mode === 'last') {
    lines.push(variables.length ? `return ${variables[variables.length - 1]}` : 'return null')
  } else {
    const entries = stages.map((stage, index) => {
      const key = stage.id?.trim() || `stage_${index + 1}`
      return `  ${js(key)}: ${variables[index]}`
    })
    lines.push(entries.length ? `return {\n${entries.join(',\n')}\n}` : 'return {}')
  }
  return lines.join('\n')
}

export function workflowStageProblems(stage: WorkflowStage): string[] {
  const problems: string[] = []
  if (!stage.title?.trim()) problems.push('stage.titleRequired')
  if (stage.kind === 'agent') {
    if (!stage.prompt?.trim()) problems.push('stage.promptRequired')
  } else if (!(stage.agents ?? []).some((agent) => agent.prompt?.trim())) {
    problems.push('stage.parallelPromptRequired')
  }
  return problems
}
