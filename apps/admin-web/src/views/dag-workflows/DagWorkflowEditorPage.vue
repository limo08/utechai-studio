<template>
  <div ref="editorRef" class="dag-editor">
    <header class="editor-head">
      <div class="head-left">
        <button class="back-button" type="button" :title="t('dagWorkflows.back')" @click="goBack">
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 18l-6-6 6-6" /></svg>
        </button>
        <button
          class="flow-avatar"
          type="button"
          :title="t('dagWorkflows.shareWorkflow')"
          @click="openShareDialog"
        >
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <circle cx="6" cy="6" r="2.4" />
            <circle cx="18" cy="12" r="2.4" />
            <circle cx="6" cy="18" r="2.4" />
            <path d="M8.2 7.2 15.6 11M8.2 16.8 15.6 13" />
          </svg>
        </button>
        <div class="head-title">
          <div class="title-row">
            <span class="title">{{ form.name || t('dagWorkflows.title') }}</span>
            <span class="status-pill" :class="`status-${workflow?.status || 'draft'}`">
              <i class="status-dot" />{{ statusLabel() }}
            </span>
            <span v-if="workflow?.hasDraft" class="soft-tag warning">{{ t('dagWorkflows.hasDraft') }}</span>
            <span v-if="dirty" class="soft-tag info">{{ t('dagWorkflows.unsaved') }}</span>
          </div>
          <div class="subtitle">
            <span>{{ graph.nodes.length }} {{ t('dagWorkflows.nodes') }}</span>
            <span class="subtitle-sep">·</span>
            <span>{{ graph.edges.length }} {{ t('dagWorkflows.edges') }}</span>
            <span class="subtitle-sep">·</span>
            <code class="tool-name">{{ workflow?.toolName || '—' }}</code>
          </div>
        </div>
      </div>
      <n-space :size="8" class="head-actions">
        <n-button type="success" secondary strong :loading="running" :disabled="!workflow" @click="openTestPanel">
          <template #icon>
            <span class="button-icon"><svg viewBox="0 0 24 24"><path d="M8 5l11 7-11 7z" /></svg></span>
          </template>
          {{ t('dagWorkflows.testRun') }}
        </n-button>
        <n-button secondary :loading="saving" :disabled="!workflow" @click="save">{{ t('dagWorkflows.save') }}</n-button>
        <n-button type="primary" strong :loading="publishing" :disabled="!workflow" @click="publish">{{ t('dagWorkflows.publish') }}</n-button>
        <n-button secondary :title="isFullscreen ? t('dagWorkflows.exitFullscreen') : t('dagWorkflows.fullscreen')" @click="toggleFullscreen">
          <template #icon>
            <span class="button-icon">
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <path v-if="!isFullscreen" d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5" />
                <path v-else d="M9 4v5H4M15 4v5h5M9 20v-5H4M15 20v-5h5" />
              </svg>
            </span>
          </template>
        </n-button>
      </n-space>
    </header>

    <n-alert v-if="workflow?.status === 'published' && workflow?.hasDraft" type="warning" :bordered="false" class="draft-alert">
      {{ t('dagWorkflows.draftNotice') }}
    </n-alert>

    <div class="workspace">
      <div v-if="paletteOpen" class="palette-overlay" @pointerdown="closePalette">
        <aside class="node-palette" :style="paletteStyle" @pointerdown.stop>
          <div class="palette-search">
            <n-input v-model:value="paletteKeyword" clearable :placeholder="t('dagWorkflows.searchNodesPlugins')">
              <template #prefix>
                <svg class="palette-search-ico" viewBox="0 0 16 16" aria-hidden="true"><circle cx="7" cy="7" r="4.5" /><path d="m10.5 10.5 3 3" /></svg>
              </template>
            </n-input>
          </div>
          <div class="palette-body">
            <template v-for="group in filteredPaletteGroups" :key="group.key">
              <div v-if="group.label" class="palette-group-title">{{ group.label }}</div>
              <div class="palette-grid">
                <button
                  v-for="item in group.items"
                  :key="item.key"
                  class="palette-item"
                  type="button"
                  draggable="true"
                  :title="`${item.desc || ''} · ${t('dagWorkflows.dragNodeHint')}`"
                  @dragstart="onPaletteDragStart($event, item.type, item)"
                  @dragend="onPaletteDragEnd"
                  @click="addNodeFromPaletteItem(item)"
                >
                  <span class="palette-item-icon" :style="{ background: item.color || '#4e40e5' }">
                    <svg viewBox="0 0 24 24" aria-hidden="true"><path :d="item.icon || 'M12 4v16M4 12h16'" /></svg>
                  </span>
                  <span class="palette-item-title">{{ item.label }}</span>
                  <svg v-if="item.premium" class="palette-premium" viewBox="0 0 12 12" aria-hidden="true"><path d="M6 1.4 10.2 6 6 10.6 1.8 6z" /></svg>
                </button>
              </div>
            </template>
            <div v-if="!filteredPaletteGroups.length" class="palette-empty">{{ t('dagWorkflows.noMatchingNodes') }}</div>
          </div>
        </aside>
      </div>

      <div id="dag-canvas-area" class="canvas-area">
        <div
          ref="viewportRef"
          class="canvas-viewport"
          :class="{ panning, connecting, 'node-dragging': nodeDragging, 'pan-mode': panMode, 'space-pan': spacePressed, marquee: Boolean(marquee) }"
          :style="viewportStyle"
          @pointerdown="onViewportPointerDown"
          @pointermove="onCanvasPointerMove"
          @wheel.prevent="onWheel"
          @dragover.prevent
          @drop.prevent="onPaletteDrop"
        >
        <div class="canvas-stage" :style="stageStyle">
          <svg class="edges" :width="stageWidth" :height="stageHeight">
            <defs>
              <marker
                v-for="marker in edgeMarkers"
                :id="marker.id"
                :key="marker.id"
                viewBox="0 0 10 10"
                refX="9"
                refY="5"
                markerWidth="7"
                markerHeight="7"
                orient="auto-start-reverse"
              >
                <path d="M 0 0 L 10 5 L 0 10 z" :fill="marker.color" />
              </marker>
            </defs>

            <path
              v-for="link in containerLinks"
              :key="link.key"
              :d="link.path"
              class="container-link-line"
            />

            <g
              v-for="(edge, index) in graph.edges"
              :key="edgeKey(edge, index)"
              class="edge-group"
              :class="{ selected: selectedEdge === edge, hovered: hoveredEdge === edgeKey(edge, index), dragging: edgeDragIndex === index }"
              @mouseenter="hoveredEdge = edgeKey(edge, index)"
              @mouseleave="hoveredEdge = ''"
              @pointerdown.stop="onEdgePointerDown($event, edge, index)"
              @click.stop="selectEdge(edge)"
            >
              <path :d="edgePath(edge)" class="edge-hit" />
              <path
                :d="edgePath(edge)"
                class="edge-path"
                :class="edge.sourcePort"
                :marker-end="`url(#dag-arrow-${edge.sourcePort === 'true' ? 'true' : edge.sourcePort === 'false' ? 'false' : 'default'})`"
              />
              <g v-if="edge.sourcePort !== 'default'" class="edge-chip" :class="edge.sourcePort">
                <rect
                  :x="edgeLabel(edge).x - 14"
                  :y="edgeLabel(edge).y - 24"
                  width="28"
                  height="17"
                  rx="8.5"
                />
                <text :x="edgeLabel(edge).x" :y="edgeLabel(edge).y - 12">
                  {{ edge.sourcePort === 'true' ? t('dagWorkflows.portTrueShort') : t('dagWorkflows.portFalseShort') }}
                </text>
              </g>
              <template v-if="selectedEdge === edge">
                <g
                  v-for="handle in edgeHandles(edge)"
                  :key="`${handle.end}-${handle.x}`"
                  class="edge-endpoint"
                  :class="[handle.end, edge.sourcePort]"
                  @pointerdown.stop="onEdgePointerDown($event, edge, index, handle.end)"
                  @click.stop="selectEdge(edge)"
                >
                  <circle class="edge-endpoint-hit" :cx="handle.x" :cy="handle.y" r="19.5" />
                  <circle class="edge-endpoint-dot" :cx="handle.x" :cy="handle.y" r="7.5" />
                </g>
              </template>
              <g
                v-if="showLineAdd(edge, index)"
                class="edge-add"
                :transform="`translate(${edgeLabel(edge).x}, ${edgeLabel(edge).y})`"
                @pointerdown.stop
                @click.stop="openLineAddMenu(edge)"
              >
                <circle r="12" />
                <path d="M-5 0H5M0 -5V5" />
              </g>
              <g
                v-if="hoveredEdge === edgeKey(edge, index) || selectedEdge === edge"
                class="edge-delete"
                :transform="`translate(${edgeLabel(edge).x}, ${edgeLabel(edge).y + lineDeleteOffset(edge, index)})`"
                @pointerdown.stop
                @click.stop="removeEdge(index)"
              >
                <circle r="13.5" />
                <path d="M-4.5 -4.5L4.5 4.5M4.5 -4.5L-4.5 4.5" />
              </g>
            </g>

            <g
              v-for="link in bodyEndLinks"
              :key="link.key"
              class="edge-group body-end-edge"
              @pointerdown.stop
              @click.stop
            >
              <path :d="link.path" class="edge-hit" />
              <path
                :d="link.path"
                class="edge-path"
                :class="link.sourcePort"
                :marker-end="`url(#dag-arrow-${link.sourcePort === 'true' ? 'true' : link.sourcePort === 'false' ? 'false' : 'default'})`"
              />
              <g
                class="edge-delete body-end-delete"
                :transform="`translate(${link.mid.x}, ${link.mid.y})`"
                @pointerdown.stop
                @click.stop="removeBodyEndLink(link)"
              >
                <circle r="13.5" />
                <path d="M-4.5 -4.5L4.5 4.5M4.5 -4.5L-4.5 4.5" />
              </g>
            </g>

            <path v-if="connecting" :d="tempEdgePath" class="edge-temp" :class="{ invalid: connectInvalidId }" />
            <path v-else-if="pendingConnection" :d="pendingEdgePath" class="edge-temp pending" marker-end="url(#dag-arrow-default)" />
          </svg>

          <div
            v-for="frame in containerFrames"
            :key="`frame-${frame.node.id}`"
            class="container-frame"
            :class="[`frame-${frame.node.type}`, { selected: selectedFrameId === frame.node.id, active: selectedFrameId !== frame.node.id && isActiveContainer(frame.node), dragging: draggingFrameId === frame.node.id }]"
            :style="frameStyle(frame)"
            @pointerdown.stop="onFramePointerDown($event, frame.node)"
          >
            <div class="container-frame-head" @pointerdown.stop.prevent="onFramePointerDown($event, frame.node)">
              <span class="container-frame-icon">
                <svg viewBox="0 0 24 24" aria-hidden="true"><path :d="nodeIconForNode(frame.node)" /></svg>
              </span>
              <span class="container-frame-title">{{ frame.label }}</span>
              <span class="container-frame-info" :title="frame.info" @pointerdown.stop>
                <svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="6.2" /><path d="M8 7.4v4M8 4.9h.01" /></svg>
              </span>
              <button class="container-frame-add" type="button" @pointerdown.stop @click.stop="openContainerAdd(frame.node, $event)">＋ {{ t('dagWorkflows.addNode') }}</button>
            </div>
            <div class="container-frame-body" @pointerdown.stop="onFramePointerDown($event, frame.node)">
              <div class="container-frame-paper" />
            </div>
            <span class="container-top-dot" aria-hidden="true" />
            <button
              class="container-body-port start"
              :class="{ linked: hasBodyStartLink(frame.node.id) }"
              type="button"
              :title="t('dagWorkflows.bodyStartPointHint')"
              @pointerdown.stop.prevent="startBodyConnect($event, frame.node)"
              @click.stop
            >
              <svg viewBox="0 0 12 12" aria-hidden="true"><path d="M6 2.2v7.6M2.2 6h7.6" /></svg>
            </button>
            <span
              class="container-body-port end"
              :class="{ linked: hasBodyEndLink(frame.node.id), 'drop-target': connectEndId === frame.node.id }"
              :title="t('dagWorkflows.bodyEndPoint')"
              aria-hidden="true"
              @pointerdown.stop
            />
          </div>

          <div
            v-for="node in graph.nodes"
            :key="node.id"
            class="node-card"
            :class="[nodeClass(node), { active: isNodeSelected(node.id), 'connect-target': connectTargetId === node.id, 'connect-invalid': connectInvalidId === node.id, 'child-node': Boolean(node.config?.parentId), 'container-node-card': isContainerNode(node), 'unified-node-card': !isContainerNode(node), 'node-control-card': node.type === 'break' || node.type === 'continue', 'node-condition-card': node.type === 'condition' }]"
            :style="[nodeStyle(node), nodeAccentStyle(node)]"
            :data-node-id="node.id"
            @pointerdown="onNodePointerDown($event, node)"
          >
            <span v-if="nodeRunStatus[node.id]" class="node-run-bar" :class="`run-${nodeRunStatus[node.id]}`" />
            <template v-if="isContainerNode(node)">
              <div class="cn-head">
                <span class="node-icon cn-icon">
                  <svg viewBox="0 0 24 24" aria-hidden="true"><path :d="nodeIconForNode(node)" /></svg>
                </span>
                <div class="cn-title">{{ node.title || nodeTypeLabel(node.type) }}</div>
                <div class="cn-actions">
                  <button class="node-test cn-icon-btn" type="button" :title="t('dagWorkflows.testNode')" @pointerdown.stop @click.stop="testNode(node)">
                    <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5l11 7-11 7z" /></svg>
                  </button>
                  <n-dropdown
                    trigger="click"
                    placement="bottom-end"
                    :options="nodeCardMenuOptions"
                    @select="(key: string) => onNodeCardMenuSelect(key, node)"
                  >
                    <button class="node-more cn-icon-btn" type="button" :title="t('dagWorkflows.actions')" @pointerdown.stop @click.stop>
                      <svg viewBox="0 0 24 24" aria-hidden="true">
                        <circle cx="5" cy="12" r="1.8" />
                        <circle cx="12" cy="12" r="1.8" />
                        <circle cx="19" cy="12" r="1.8" />
                      </svg>
                    </button>
                  </n-dropdown>
                </div>
              </div>
              <div class="cn-rows">
                <template v-if="node.type === 'loop'">
                  <div class="cn-row">
                    <span class="cn-label">{{ t('dagWorkflows.npLoopVariables') }}</span>
                    <div class="cn-value">
                      <span v-for="name in containerVariableNames(node)" :key="name" class="cn-pill variable">{{ name }}</span>
                      <span v-if="!containerVariableNames(node).length" class="cn-placeholder">{{ t('dagWorkflows.cnUnsetLoopVariables') }}</span>
                    </div>
                  </div>
                  <div class="cn-row">
                    <span class="cn-label">{{ t('dagWorkflows.nodeOutput') }}</span>
                    <div class="cn-value">
                      <span v-for="name in containerOutputNames(node)" :key="name" class="cn-pill variable">
                        <svg viewBox="0 0 12 12" aria-hidden="true"><rect x="1.5" y="2" width="9" height="8" rx="1.4" /><path d="M4 4.7h4M4 7.3h3" /></svg>
                        {{ name }}
                      </span>
                      <span v-if="!containerOutputNames(node).length" class="cn-placeholder">{{ t('dagWorkflows.cnUnsetOutput') }}</span>
                    </div>
                  </div>
                </template>
                <template v-else>
                  <div class="cn-row">
                    <span class="cn-label">{{ t('dagWorkflows.nodeInput') }}</span>
                    <div class="cn-value">
                      <span v-for="name in containerInputNames(node)" :key="name" class="cn-pill input">
                        <svg viewBox="0 0 12 12" aria-hidden="true"><circle cx="6" cy="6" r="4.6" /><path d="M6 5.5v3M6 3.7h.01" /></svg>
                        {{ name }}
                      </span>
                      <span v-if="!containerInputNames(node).length" class="cn-placeholder">{{ t('dagWorkflows.cnUnsetInput') }}</span>
                    </div>
                  </div>
                  <div class="cn-row">
                    <span class="cn-label">{{ t('dagWorkflows.nodeOutput') }}</span>
                    <div class="cn-value">
                      <span v-for="name in containerOutputNames(node)" :key="name" class="cn-pill variable">
                        <svg viewBox="0 0 12 12" aria-hidden="true"><rect x="1.5" y="2" width="9" height="8" rx="1.4" /><path d="M4 4.7h4M4 7.3h3" /></svg>
                        {{ name }}
                      </span>
                      <span v-if="!containerOutputNames(node).length" class="cn-placeholder">{{ t('dagWorkflows.cnUnsetOutput') }}</span>
                    </div>
                  </div>
                </template>
              </div>

              <span v-if="node.type !== 'start'" class="port port-in" :class="{ linked: hasIncoming(node.id) }" :title="t('dagWorkflows.nodeInput')" />
              <template v-if="!isTerminalNode(node)">
                <button
                  v-for="port in outputPorts(node)"
                  :key="port.key"
                  class="port port-out"
                  :class="[port.key, { linked: hasOutgoing(node.id, port.key) }]"
                  :style="{ top: port.top }"
                  :title="port.label"
                  type="button"
                  @pointerdown.stop.prevent="startConnect($event, node, port.key)"
                  @click.stop
                />
              </template>
              <span class="port port-body-link" aria-hidden="true" />
            </template>
            <template v-else>
              <div class="cn-head">
                <span class="node-icon cn-icon">
                  <svg viewBox="0 0 24 24" aria-hidden="true"><path :d="nodeIconForNode(node)" /></svg>
                </span>
                <div class="cn-title">{{ node.title || node.id }}</div>
                <div class="cn-actions">
                  <button class="node-test cn-icon-btn" type="button" :title="t('dagWorkflows.testNode')" @pointerdown.stop @click.stop="testNode(node)">
                    <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5l11 7-11 7z" /></svg>
                  </button>
                  <n-dropdown
                    trigger="click"
                    placement="bottom-end"
                    :options="nodeCardMenuOptions"
                    @select="(key: string) => onNodeCardMenuSelect(key, node)"
                  >
                    <button class="node-more cn-icon-btn" type="button" :title="t('dagWorkflows.actions')" @pointerdown.stop @click.stop>
                      <svg viewBox="0 0 24 24" aria-hidden="true">
                        <circle cx="5" cy="12" r="1.8" />
                        <circle cx="12" cy="12" r="1.8" />
                        <circle cx="19" cy="12" r="1.8" />
                      </svg>
                    </button>
                  </n-dropdown>
                </div>
              </div>
              <div v-if="nodeCardDescription(node)" class="cn-desc">{{ nodeCardDescription(node) }}</div>
              <template v-if="node.type === 'condition'">
                <div class="cn-rows">
                  <div class="cn-row">
                    <span class="cn-label">{{ t('dagWorkflows.npConditionIf') }}</span>
                    <div class="cn-value">
                      <span v-if="conditionCardText(node)" class="cn-pill condition">{{ conditionCardText(node) }}</span>
                      <span v-else class="cn-placeholder">{{ t('dagWorkflows.nodeUnset') }}</span>
                    </div>
                  </div>
                  <div class="cn-row">
                    <span class="cn-label">{{ t('dagWorkflows.npConditionElse') }}</span>
                    <div class="cn-value"><span class="cn-condition-empty" /></div>
                  </div>
                </div>
              </template>
              <div v-else-if="!(node.type === 'break' || node.type === 'continue')" class="cn-rows">
                <div v-if="showCardInputRow(node)" class="cn-row">
                  <span class="cn-label">{{ t('dagWorkflows.nodeInput') }}</span>
                  <div class="cn-value">
                    <span v-for="row in nodeCardInputRows(node)" :key="`in-${row.name}`" class="cn-pill param">
                      <em v-if="cardTypePrefix(row.type)" class="cn-pill-type">{{ cardTypePrefix(row.type) }}</em>{{ row.name }}
                    </span>
                    <span v-if="!nodeCardInputRows(node).length" class="cn-placeholder">{{ t('dagWorkflows.cnUnsetInput') }}</span>
                  </div>
                </div>
                <div v-if="showCardOutputRow(node)" class="cn-row">
                  <span class="cn-label">{{ t('dagWorkflows.nodeOutput') }}</span>
                  <div class="cn-value">
                    <span v-for="row in nodeCardOutputRows(node)" :key="`out-${row.name}`" class="cn-pill param">
                      <em v-if="cardTypePrefix(row.type)" class="cn-pill-type">{{ cardTypePrefix(row.type) }}</em>{{ row.name }}
                    </span>
                    <span v-if="!nodeCardOutputRows(node).length" class="cn-placeholder">{{ t('dagWorkflows.cnUnsetOutput') }}</span>
                  </div>
                </div>
              </div>

              <span v-if="node.type !== 'start'" class="port port-in" :class="{ linked: hasIncoming(node.id) }" :title="t('dagWorkflows.nodeInput')" />
              <template v-if="!isTerminalNode(node)">
                <button
                  v-for="port in outputPorts(node)"
                  :key="port.key"
                  class="port port-out"
                  :class="[port.key, { linked: hasOutgoing(node.id, port.key) }]"
                  :style="{ top: port.top }"
                  :title="port.label"
                  type="button"
                  @pointerdown.stop.prevent="startConnect($event, node, port.key)"
                  @click.stop
                />
              </template>
            </template>
          </div>

          <div
            v-for="frame in containerFrames"
            :key="`frame-overlay-${frame.node.id}`"
            class="container-frame-overlay"
            :class="{ selected: selectedFrameId === frame.node.id }"
            :style="frameStyle(frame)"
          >
            <span
              class="container-resize-edge n"
              @pointerdown.stop.prevent="startFrameResize($event, frame.node, 'n')"
            />
            <span
              class="container-resize-edge e"
              :title="t('dagWorkflows.resizeContainer')"
              @pointerdown.stop.prevent="startFrameResize($event, frame.node, 'e')"
            />
            <span
              class="container-resize-edge s"
              @pointerdown.stop.prevent="startFrameResize($event, frame.node, 's')"
            />
            <span
              class="container-resize-edge w"
              @pointerdown.stop.prevent="startFrameResize($event, frame.node, 'w')"
            />
            <span
              class="container-resize-corner nw"
              @pointerdown.stop.prevent="startFrameResize($event, frame.node, 'nw')"
            />
            <span
              class="container-resize-corner ne"
              @pointerdown.stop.prevent="startFrameResize($event, frame.node, 'ne')"
            />
            <span
              class="container-resize-corner sw"
              @pointerdown.stop.prevent="startFrameResize($event, frame.node, 'sw')"
            />
            <span
              class="container-resize-corner se"
              :title="t('dagWorkflows.resizeContainer')"
              @pointerdown.stop.prevent="startFrameResize($event, frame.node, 'se')"
            />
          </div>

          <div v-if="selectionBoxStyle" class="selection-box" :style="selectionBoxStyle" />
          <svg
            v-if="snapGuides.vertical.length || snapGuides.horizontal.length"
            class="guide-layer"
            :width="stageWidth"
            :height="stageHeight"
          >
            <line v-for="x in snapGuides.vertical" :key="`snap-v-${x}`" :x1="x" y1="0" :x2="x" :y2="stageHeight" />
            <line v-for="y in snapGuides.horizontal" :key="`snap-h-${y}`" x1="0" :y1="y" :x2="stageWidth" :y2="y" />
          </svg>
        </div>
      </div>

      <div v-if="lineAddMenuEdge && lineAddMenuStyle" class="line-add-menu" :style="lineAddMenuStyle" @pointerdown.stop>
        <div class="line-add-title">{{ t('dagWorkflows.insertNodeOnLine') }}</div>
        <button
          v-for="option in lineInsertOptions"
          :key="option.key"
          type="button"
          class="line-add-option"
          @click="insertNodeOnLine(option.key as DagNodeType)"
        >{{ option.label }}</button>
      </div>

      <div v-if="connectAddMenu && connectAddMenuStyle" class="line-add-menu" :style="connectAddMenuStyle" @pointerdown.stop>
        <div class="line-add-title">{{ t('dagWorkflows.addNodeAfterConnection') }}</div>
        <button
          v-for="option in connectAddOptions"
          :key="option.key"
          type="button"
          class="line-add-option"
          @click="insertNodeOnConnect(option.key as DagNodeType)"
        >{{ option.label }}</button>
      </div>

      <div v-if="stickyConnect" class="canvas-hint connect-hint" :class="{ 'with-panel': panelOpen }">
        {{ t('dagWorkflows.clickTargetToConnect') }}
      </div>
      <div v-else-if="selectedNodeIds.length > 1" class="canvas-hint" :class="{ 'with-panel': panelOpen }">{{ t('dagWorkflows.selectedNodes', { count: selectedNodeIds.length }) }}</div>
      <div v-else class="canvas-hint" :class="{ 'with-panel': panelOpen }">{{ t('dagWorkflows.canvasHint') }}</div>

      <div class="canvas-toolbar" :class="{ 'with-panel': panelOpen }" @pointerdown.stop>
        <div class="toolbar-pill">
          <button class="tb-btn" type="button" :title="t('dagWorkflows.undo')" :disabled="!canUndo" @click="undo">
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 14 4 9l5-5" /><path d="M4 9h10a6 6 0 0 1 0 12h-3" /></svg>
          </button>
          <button class="tb-btn" type="button" :title="t('dagWorkflows.redo')" :disabled="!canRedo" @click="redo">
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="m15 14 5-5-5-5" /><path d="M20 9H10a6 6 0 0 0 0 12h3" /></svg>
          </button>
          <span class="tb-divider" />
          <button class="tb-btn" type="button" :title="t('dagWorkflows.zoomOut')" @click="zoomBy(0.9)">−</button>
          <n-dropdown trigger="click" placement="top" :options="zoomMenuOptions" @select="onZoomMenuSelect">
            <button class="tb-zoom" type="button" :title="t('dagWorkflows.resetZoom')">{{ zoomPercent }}%</button>
          </n-dropdown>
          <button class="tb-btn" type="button" :title="t('dagWorkflows.zoomIn')" @click="zoomBy(1.1)">+</button>
          <button class="tb-btn" type="button" :title="t('dagWorkflows.fitView')" @click="fitView">
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5" /></svg>
          </button>
          <span class="tb-divider" />
          <button class="tb-btn" type="button" :title="t('dagWorkflows.autoLayout')" @click="autoArrange">
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <rect x="3" y="3" width="7" height="7" rx="1.5" />
              <rect x="14" y="3" width="7" height="7" rx="1.5" />
              <rect x="8.5" y="14" width="7" height="7" rx="1.5" />
            </svg>
          </button>
          <button class="tb-btn" type="button" :class="{ active: minimapOpen }" :title="t('dagWorkflows.toggleMinimap')" @click="minimapOpen = !minimapOpen">
            <svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="4" width="18" height="16" rx="2" /><path d="m7 15 3-3 2.5 2.5L16 11l1.5 1.5" /></svg>
          </button>
          <button class="tb-btn" type="button" :class="{ active: panMode }" :title="t('dagWorkflows.panMode')" @click="panMode = !panMode">
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3v18M3 12h18M9 6l3-3 3 3M9 18l3 3 3-3M6 9l-3 3 3 3M18 9l3 3-3 3" /></svg>
          </button>
          <button class="tb-btn" type="button" :title="t('dagWorkflows.workflowInfo')" @click="showWorkflowInfo">
            <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9" /><path d="M12 11v5M12 8h.01" /></svg>
          </button>
        </div>
        <div class="toolbar-pill toolbar-actions">
          <button class="tb-primary" type="button" @click="openToolbarPalette">
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v14M5 12h14" /></svg>
            {{ t('dagWorkflows.addNode') }}
          </button>
          <button class="tb-run" type="button" :disabled="!workflow" @click="openTestPanel">
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5l11 7-11 7z" /></svg>
            {{ t('dagWorkflows.testRun') }}
          </button>
        </div>
      </div>

      <div v-if="minimapOpen" class="minimap" @pointerdown.stop>
        <div class="minimap-head">
          <span>{{ t('dagWorkflows.minimap') }}</span>
          <button class="minimap-close" type="button" @click="minimapOpen = false">×</button>
        </div>
        <svg class="minimap-svg" :viewBox="`0 0 ${MINIMAP_WIDTH} ${MINIMAP_HEIGHT}`" @pointerdown.stop.prevent="onMinimapPointerDown">
          <path
            v-for="(edge, index) in minimapView.edges"
            :key="`mm-edge-${index}`"
            :d="edge.path"
            class="minimap-edge"
            :class="edge.port"
          />
          <rect
            v-for="node in minimapView.nodes"
            :key="`mm-node-${node.id}`"
            :x="node.x"
            :y="node.y"
            :width="node.w"
            :height="node.h"
            rx="1.6"
            class="minimap-node"
            :class="node.cls"
          />
          <rect
            :x="minimapView.viewport.x"
            :y="minimapView.viewport.y"
            :width="minimapView.viewport.w"
            :height="minimapView.viewport.h"
            rx="2"
            class="minimap-viewport"
          />
        </svg>
      </div>

      <div v-if="loading" class="canvas-loading">
        <n-spin size="small" />
      </div>
    </div>

    <aside v-if="panelOpen" class="side-panel" :style="{ width: `${panelWidth}px`, flexBasis: `${panelWidth}px` }">
      <div class="side-panel-resize-handle" @pointerdown.stop.prevent="startPanelResize" />
        <div class="side-panel-head" :class="{ 'node-panel-head': selectedNode && panelTab === 'config' }">
          <template v-if="selectedNode && panelTab === 'config'">
            <div
              class="node-head-title-row"
              :style="{ '--node-head-tint': nodeVisual(selectedNode).tint, '--node-tint-dark': darkTintHex(nodeVisual(selectedNode).color) }"
            >
              <span class="panel-head-icon" :style="{ background: nodeVisual(selectedNode).color, color: '#fff' }">
                <svg viewBox="0 0 24 24" aria-hidden="true"><path :d="nodeIconForNode(selectedNode)" /></svg>
              </span>
              <div class="node-head-title-copy">
                <span class="node-title-text">{{ selectedNode.title || selectedNode.id }}</span>
                <span v-if="isSubworkflowNode(selectedNode)" class="node-head-extra-icons" aria-hidden="true">
                  <svg viewBox="0 0 16 16"><ellipse cx="8" cy="4.5" rx="4.4" ry="1.7" /><path d="M3.6 4.5v7c0 .9 2 1.7 4.4 1.7s4.4-.8 4.4-1.7v-7" /></svg>
                  <svg viewBox="0 0 16 16"><circle cx="8" cy="8" r="5.5" /><path d="M8 4.8V8l2.2 1.4" /></svg>
                </span>
              </div>
              <div class="node-head-actions">
                <button
                  v-if="resolvePanelKey(selectedNode) !== 'output'"
                  class="panel-icon-btn"
                  type="button"
                  :title="t('dagWorkflows.testNode')"
                  @click="panelTab = 'test'"
                >
                  <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5l11 7-11 7z" /></svg>
                </button>
                <n-dropdown
                  trigger="click"
                  placement="bottom-end"
                  :options="nodeMenuOptions"
                  @select="onNodeMenuSelect"
                >
                  <button class="panel-icon-btn" type="button" :title="t('dagWorkflows.actions')">
                    <svg viewBox="0 0 24 24" aria-hidden="true">
                      <circle cx="5" cy="12" r="1.8" />
                      <circle cx="12" cy="12" r="1.8" />
                      <circle cx="19" cy="12" r="1.8" />
                    </svg>
                  </button>
                </n-dropdown>
                <button class="panel-close" type="button" :title="t('dagWorkflows.closePanel')" @click="panelOpen = false">
                  <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18" /></svg>
                </button>
              </div>
            </div>
            <div class="node-head-description">
              <textarea
                :value="nodeDescription(selectedNode)"
                class="node-desc-input"
                :rows="descriptionRows(selectedNode)"
                :placeholder="t('dagWorkflows.npAddDescription')"
                @input="setNodeDescription(($event.target as HTMLTextAreaElement).value)"
              />
            </div>
          </template>
          <template v-else>
            <div class="panel-heading">
              <span
                class="panel-head-icon"
                :class="selectedNode ? `node-${selectedNode.type}` : panelTab === 'test' ? 'node-start' : panelTab === 'versions' ? 'node-variable' : 'node-llm'"
              >
                <svg v-if="selectedNode" viewBox="0 0 24 24" aria-hidden="true"><path :d="nodeIconForNode(selectedNode)" /></svg>
                <svg v-else-if="panelTab === 'test'" viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5l11 7-11 7z" /></svg>
                <svg v-else-if="panelTab === 'versions'" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 8v4l3 2M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0z" /></svg>
                <svg v-else viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9" /><path d="M12 11v5M12 8h.01" /></svg>
              </span>
              <div class="panel-head-copy">
                <div class="panel-title">{{ panelTitle }}</div>
                <div class="panel-subtitle">{{ panelSubtitle }}</div>
              </div>
            </div>
            <button class="panel-close" type="button" :title="t('dagWorkflows.closePanel')" @click="panelOpen = false">×</button>
          </template>
        </div>
        <div v-if="!(selectedNode && panelTab === 'config')" class="panel-tabs">
          <button type="button" :class="{ active: panelTab === 'config' }" @click="panelTab = 'config'">{{ t('dagWorkflows.config') }}</button>
          <button type="button" :class="{ active: panelTab === 'test' }" @click="panelTab = 'test'">{{ t('dagWorkflows.testRun') }}</button>
          <button type="button" :class="{ active: panelTab === 'versions' }" @click="panelTab = 'versions'">{{ t('dagWorkflows.versions') }}</button>
        </div>

        <div class="side-panel-body" :class="{ 'is-node-panel': selectedNode && panelTab === 'config' }">
          <template v-if="panelTab === 'config'">
            <template v-if="selectedNode">
              <NodePanelHost :key="selectedNode.id" :node="selectedNode" :graph="graph" />
            </template>


            <template v-else>
              <n-form class="panel-form" label-placement="top" size="small">
                <n-form-item :label="t('dagWorkflows.name')" required>
                  <n-input v-model:value="form.name" maxlength="120" />
                </n-form-item>
                <n-form-item :label="t('dagWorkflows.description')">
                  <n-input v-model:value="form.description" type="textarea" :autosize="{ minRows: 2, maxRows: 4 }" />
                </n-form-item>
                <n-form-item :label="t('dagWorkflows.whenToUse')">
                  <n-input v-model:value="form.whenToUse" type="textarea" :autosize="{ minRows: 2, maxRows: 4 }" />
                </n-form-item>
                <n-form-item :label="t('dagWorkflows.timeout')">
                  <n-input-number v-model:value="form.timeoutMs" :min="1000" :max="1800000" :step="30000" class="full" />
                </n-form-item>
              </n-form>

              <div class="info-stats">
                <div class="info-stat"><span>{{ graph.nodes.length }}</span><em>{{ t('dagWorkflows.nodes') }}</em></div>
                <div class="info-stat"><span>{{ graph.edges.length }}</span><em>{{ t('dagWorkflows.edges') }}</em></div>
                <div class="info-stat"><span>v{{ workflow?.version || 0 }}</span><em>{{ t('dagWorkflows.version') }}</em></div>
              </div>
              <div class="panel-hint">{{ t('dagWorkflows.toolHint', { tool: workflow?.toolName || '—' }) }}</div>
            </template>
          </template>

          <template v-else-if="panelTab === 'test'">
            <div class="test-field">
              <span class="test-label">{{ t('dagWorkflows.testModel') }}</span>
              <n-input v-model:value="testModelInstanceId" size="small" :placeholder="t('dagWorkflows.testModelPlaceholder')" />
            </div>

            <div v-for="input in startInputs" :key="`test-${input.name}`" class="test-field">
              <span class="test-label">{{ input.name }}{{ input.required ? ' *' : '' }}</span>
              <n-input
                v-if="input.type === 'string'"
                v-model:value="testValues[input.name]"
                size="small"
                :placeholder="input.description || input.type"
              />
              <n-input-number v-else-if="input.type === 'number' || input.type === 'integer'" v-model:value="testValues[input.name]" size="small" class="full" />
              <n-switch v-else-if="input.type === 'boolean'" v-model:value="testValues[input.name]" />
              <n-input v-else v-model:value="testValues[input.name]" type="textarea" :autosize="{ minRows: 2, maxRows: 5 }" size="small" placeholder="JSON" />
            </div>

            <div v-if="runResult" class="result-box">
              <div class="section-title">{{ t('dagWorkflows.result') }}</div>
              <pre class="result-json">{{ pretty(runResult.outputs ?? runResult) }}</pre>
              <template v-if="runResult.nodeResults?.length">
                <div class="section-title">{{ t('dagWorkflows.nodeResults') }}</div>
                <div v-for="node in runResult.nodeResults" :key="node.nodeId" class="node-result">
                  <n-tag size="tiny" :type="node.status === 'completed' ? 'success' : 'error'">{{ node.status }}</n-tag>
                  <span class="node-result-title">{{ node.title }}</span>
                  <span class="node-result-duration">{{ node.durationMs }}ms</span>
                </div>
              </template>
            </div>
          </template>

          <template v-else>
            <div v-if="versions.length === 0" class="empty-panel">{{ t('dagWorkflows.noVersions') }}</div>
            <div v-for="version in versions" :key="version.version" class="version-row">
              <n-tag size="small" round>v{{ version.version }}</n-tag>
              <span class="version-name">{{ version.name }}</span>
              <span class="version-time">{{ dateText(version.publishedAt) }}</span>
            </div>
          </template>
        </div>

        <div v-if="panelTab === 'test'" class="panel-footer">
          <n-button type="success" strong class="full" size="large" :loading="running" :disabled="!workflow" @click="runTest">
            <template #icon>
              <span class="button-icon"><svg viewBox="0 0 24 24"><path d="M8 5l11 7-11 7z" /></svg></span>
            </template>
            {{ running ? t('dagWorkflows.running') : t('dagWorkflows.run') }}
          </n-button>
        </div>
      </aside>
    </div>

    <n-modal v-model:show="shareModalOpen" :mask-closable="true">
      <div class="share-dialog" @pointerdown.stop>
        <div class="share-dialog-title">{{ t('dagWorkflows.shareWorkflow') }}</div>
        <div v-if="shareLoading" class="share-dialog-loading">
          <n-spin size="small" />
          <span>{{ t('dagWorkflows.shareCreating') }}</span>
        </div>
        <template v-else-if="shareRecord && shareUrl">
          <div class="share-dialog-hint">{{ t('dagWorkflows.shareWorkflowHint') }}</div>
          <div class="share-dialog-row">
            <n-input :value="shareUrl" size="small" readonly />
            <n-button size="small" type="primary" @click="copyShareLink">{{ t('dagWorkflows.copyShareLink') }}</n-button>
          </div>
          <div v-if="shareRecord.expiresAt" class="share-dialog-meta">
            {{ t('dagWorkflows.shareLinkExpires', { time: dateText(shareRecord.expiresAt) }) }}
          </div>
        </template>
        <div v-else class="share-dialog-hint share-dialog-error">
          {{ shareError || t('dagWorkflows.shareUnavailable') }}
        </div>
        <div class="rename-dialog-actions">
          <n-button size="small" @click="shareModalOpen = false">{{ t('dagWorkflows.close') }}</n-button>
        </div>
      </div>
    </n-modal>

    <n-modal v-model:show="renameModalOpen" :mask-closable="true">
      <div class="rename-dialog" @pointerdown.stop>
        <div class="rename-dialog-title">{{ t('dagWorkflows.renameNode') }}</div>
        <n-input v-model:value="renameValue" size="small" :placeholder="t('dagWorkflows.nodeTitle')" @keyup.enter="confirmRename" />
        <div class="rename-dialog-actions">
          <n-button size="small" @click="renameModalOpen = false">{{ t('dagWorkflows.cancel') }}</n-button>
          <n-button size="small" type="primary" @click="confirmRename">{{ t('dagWorkflows.confirm') }}</n-button>
        </div>
      </div>
    </n-modal>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter, onBeforeRouteLeave } from 'vue-router'
import { useMessage } from 'naive-ui'
import { t } from '@/composables/i18n'
import NodePanelHost from './node-panels/NodePanelHost.vue'
import { NODE_VISUALS, getVisual, resolvePanelKey, visualForNode } from './node-panels/nodeMeta'
import { typePrefix } from './node-panels/constants'
import {
  createDagWorkflowShare,
  getDagWorkflow,
  listDagWorkflowVersions,
  publishDagWorkflow,
  testRunDagWorkflow,
  updateDagWorkflow,
  type DagEdge,
  type DagGraph,
  type DagNode,
  type DagNodeType,
  type DagWorkflow,
  type DagWorkflowShare,
  type DagWorkflowVersion,
} from '@/api/dag-workflows'

interface Point { x: number; y: number }
type PortKey = 'default' | 'true' | 'false'
type PanelTab = 'config' | 'test' | 'versions'

const NODE_WIDTH = 260
const NODE_HEIGHT = 84
const COLUMN_WIDTH = 340
const ROW_HEIGHT = 124
const MIN_ZOOM = 0.2
const MAX_ZOOM = 2
const MINIMAP_WIDTH = 184
const MINIMAP_HEIGHT = 112
const FRAME_HEADER_HEIGHT = 36
const FRAME_DEFAULTS: Record<string, { w: number; h: number; gap: number; padX: number }> = {
  // Loop and batch bodies share the same initial canvas size, centered
  // beneath their node.
  loop: { w: 1300, h: 268, gap: 82, padX: 64 },
  batch: { w: 1300, h: 268, gap: 40, padX: 64 },
}
const FRAME_MIN_SIZES: Record<string, { w: number; h: number }> = {
  loop: { w: 520, h: 180 },
  batch: { w: 260, h: 152 },
}

const route = useRoute()
const router = useRouter()
const message = useMessage()

const loading = ref(false)
const saving = ref(false)
const publishing = ref(false)
const running = ref(false)
const workflow = ref<DagWorkflow | null>(null)
const graph = ref<DagGraph>(defaultGraph())
const versions = ref<DagWorkflowVersion[]>([])
const selectedId = ref('')
const selectedNodeIds = ref<string[]>([])
const savedSnapshot = ref('')

const runResult = ref<any>(null)
const testModelInstanceId = ref('')
const testValues = reactive<Record<string, any>>({})
const form = reactive({ name: '', description: '', whenToUse: '', timeoutMs: 300000 })

const editorRef = ref<HTMLElement | null>(null)
const isFullscreen = ref(false)
const viewportRef = ref<HTMLElement | null>(null)
const positions = ref<Record<string, Point>>({})
interface FrameSize { w: number; h: number; offsetX?: number; offsetY?: number }
const frameSizes = ref<Record<string, FrameSize>>({})
const selectedFrameId = ref('')
const pan = reactive<Point>({ x: 0, y: 0 })
const zoom = ref(1)
const panning = ref(false)
const nodeDragging = ref(false)
const PANEL_MIN_WIDTH = 360
const PANEL_MAX_WIDTH = 546
const PANEL_WIDTH_KEY = 'dag-node-panel-width'
function clampPanelWidth(value: number): number {
  if (!Number.isFinite(value)) return PANEL_MIN_WIDTH
  return Math.max(PANEL_MIN_WIDTH, Math.min(PANEL_MAX_WIDTH, Math.round(value)))
}
const panelWidth = ref(clampPanelWidth(Number(localStorage.getItem(PANEL_WIDTH_KEY) || PANEL_MIN_WIDTH)))
let panelResize: { pointerId: number; startX: number; startWidth: number } | null = null
function onPanelResizeMove(event: PointerEvent) {
  if (!panelResize || event.pointerId !== panelResize.pointerId) return
  panelWidth.value = clampPanelWidth(panelResize.startWidth - (event.clientX - panelResize.startX))
}
function onPanelResizeUp(event: PointerEvent) {
  if (panelResize && event.pointerId !== panelResize.pointerId) return
  panelResize = null
  window.removeEventListener('pointermove', onPanelResizeMove)
  window.removeEventListener('pointerup', onPanelResizeUp)
  window.removeEventListener('pointercancel', onPanelResizeUp)
  try {
    localStorage.setItem(PANEL_WIDTH_KEY, String(panelWidth.value))
  } catch {
    // ignore storage failures
  }
}
function startPanelResize(event: PointerEvent) {
  if (event.button !== 0) return
  panelResize = { pointerId: event.pointerId, startX: event.clientX, startWidth: panelWidth.value }
  window.addEventListener('pointermove', onPanelResizeMove)
  window.addEventListener('pointerup', onPanelResizeUp)
  window.addEventListener('pointercancel', onPanelResizeUp)
}
const panelOpen = ref(false)
const panelTab = ref<PanelTab>('config')
const connecting = ref<{ sourceId: string; sourcePort: PortKey; reverseTargetId?: string; bodyStartId?: string } | null>(null)
const pendingConnection = ref<{ sourceId: string; sourcePort: PortKey; bodyStartId?: string; point: Point } | null>(null)
const connectPointer = ref<Point>({ x: 0, y: 0 })
const connectTargetId = ref('')
const connectEndId = ref('')
const stickyConnect = ref(false)
const hoveredEdge = ref('')
const nodeRunStatus = ref<Record<string, string>>({})
const paletteOpen = ref(false)
const paletteKeyword = ref('')
const paletteDragging = ref(false)
let paletteDragItem: PaletteItem | null = null
const containerAddForId = ref('')
const paletteConnectSource = ref<{ sourceId: string; port: PortKey; bodyStartId?: string } | null>(null)
const paletteAnchorRect = ref<{ left: number; right: number; top: number; bottom: number; width: number; height: number } | null>(null)
const renameModalOpen = ref(false)
const renameTargetId = ref('')
const renameValue = ref('')
const shareModalOpen = ref(false)
const shareLoading = ref(false)
const shareError = ref('')
const shareRecord = ref<DagWorkflowShare | null>(null)
const shareUrl = computed(() => {
  const token = shareRecord.value?.token
  if (!token || typeof window === 'undefined') return ''
  const base = String(import.meta.env.BASE_URL || '/').replace(/\/?$/, '/')
  return `${window.location.origin}${base}dag-workflows/shared/${encodeURIComponent(token)}`
})

async function openShareDialog() {
  shareModalOpen.value = true
  shareRecord.value = null
  shareError.value = ''
  if (!workflow.value) {
    shareError.value = t('dagWorkflows.shareUnavailable')
    return
  }
  shareLoading.value = true
  try {
    if (dirty.value) {
      const saved = await save()
      if (!saved) {
        shareError.value = t('dagWorkflows.shareSaveFailed')
        return
      }
    }
    shareRecord.value = await createDagWorkflowShare(workflow.value.id, 30)
  } catch (error) {
    shareError.value = errorText(error)
  } finally {
    shareLoading.value = false
  }
}

async function copyShareLink() {
  const url = shareUrl.value
  if (!url) return
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(url)
    } else {
      const input = document.createElement('textarea')
      input.value = url
      input.style.position = 'fixed'
      input.style.opacity = '0'
      document.body.appendChild(input)
      input.select()
      document.execCommand('copy')
      input.remove()
    }
    message.success(t('dagWorkflows.shareLinkCopied'))
  } catch {
    message.error(t('dagWorkflows.shareLinkCopyFailed'))
  }
}
const selectedEdge = ref<DagEdge | null>(null)
const minimapOpen = ref(window.innerWidth >= 1280)
const viewportWidth = ref(0)
const viewportHeight = ref(0)
const undoStack = ref<string[]>([])
const redoStack = ref<string[]>([])
const panMode = ref(false)
const spacePressed = ref(false)
const connectInvalidId = ref('')
const lineAddMenuEdge = ref<DagEdge | null>(null)
const connectAddMenu = ref<{ sourceId: string; sourcePort: PortKey; x: number; y: number } | null>(null)
const snapGuides = ref<{ vertical: number[]; horizontal: number[] }>({ vertical: [], horizontal: [] })
const marquee = ref<MarqueeState | null>(null)

type SnapGuides = { vertical: number[]; horizontal: number[] }
type NodeDragState = {
  id: string
  pointerId: number
  origin: Point
  originStage: Point
  startClient: Point
  moved: boolean
  ids: string[]
  origins: Record<string, Point>
  collapseOnClick: boolean
}
type MarqueeState = {
  pointerId: number
  start: Point
  current: Point
  startClient: Point
  additive: boolean
  base: string[]
  moved: boolean
}
type MinimapDragState = {
  pointerId: number
  element: SVGElement
}
type ClipboardNode = {
  type: DagNodeType
  title: string
  config: Record<string, any>
  x: number
  y: number
}
type ClipboardEdge = {
  source: number
  target: number
  sourcePort: PortKey
}
type ClipboardPayload = {
  nodes: ClipboardNode[]
  edges: ClipboardEdge[]
  originX: number
  originY: number
}
type EdgeDragState = {
  edge: DagEdge
  index: number
  pointerId: number
  startClient: Point
  started: boolean
  end: EdgeEnd
}
type PanDragState = {
  pointerId: number
  startX: number
  startY: number
  originX: number
  originY: number
  moved: boolean
  // A plain left click on empty canvas (no drag) should still clear the selection.
  deselectOnClick: boolean
}

let nodeDrag: NodeDragState | null = null
let edgeDrag: EdgeDragState | null = null
let panDrag: PanDragState | null = null
let minimapDrag: MinimapDragState | null = null
let connectPointerId = -1
let connectStartClient: Point | null = null
let connectMoved = false
const edgeDragIndex = ref(-1)
let lastClientPoint: Point | null = null
let hoverClient: Point | null = null
let autoPanFrame: number | undefined
let suppressHistory = false
let historyTimer: number | undefined
let resizeObserver: ResizeObserver | null = null
let nodeClipboard: string | null = null
let pasteCount = 0

const DRAG_THRESHOLD = 3
const AUTOPAN_MARGIN = 64
const AUTOPAN_SPEED = 18

function clamp(value: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, value))
}

function defaultGraph(): DagGraph {
  return {
    version: 1,
    nodes: [
      { id: 'start', type: 'start', title: '开始', config: { inputs: [{ name: 'input', type: 'string', required: false, description: '用户传入的内容', default: '' }] } },
      { id: 'end', type: 'end', title: '结束', config: { outputs: [{ name: 'result', value: '{{start.input}}' }] } },
    ],
    edges: [{ source: 'start', target: 'end', sourcePort: 'default' }],
  }
}

function nodeTypeKey(type: DagNodeType): string {
  return ({
    start: 'nodeStart',
    input: 'nodeInput',
    end: 'nodeEnd',
    llm: 'nodeLlm',
    tool: 'nodeTool',
    knowledge: 'nodeKnowledge',
    subworkflow: 'nodeSubworkflow',
    code: 'nodeCode',
    condition: 'nodeCondition',
    intent: 'nodeIntent',
    loop: 'nodeLoop',
    batch: 'nodeBatch',
    break: 'nodeBreak',
    continue: 'nodeContinue',
    variable: 'nodeVariable',
    setvariable: 'nodeSetvariable',
    parallel: 'nodeParallel',
    text: 'nodeText',
    json: 'nodeJson',
    http: 'nodeHttp',
    database: 'nodeDatabase',
    output: 'nodeOutput',
    question: 'nodeQuestion',
  } as Record<string, string>)[type]
}

function nodeTypeLabel(type: DagNodeType): string {
  return t(`dagWorkflows.${nodeTypeKey(type)}`)
}

function nodeVisual(node: Pick<DagNode, 'type' | 'title' | 'config'>) {
  return visualForNode(node)
}

function nodeClass(node: Pick<DagNode, 'type' | 'title' | 'config'>): string {
  return `node-${resolvePanelKey(node)}`
}

function nodeIconForNode(node: Pick<DagNode, 'type' | 'title' | 'config'>): string {
  return nodeVisual(node).icon
}

function parseHexColor(value: string): [number, number, number] | null {
  const raw = String(value || '').trim().replace('#', '')
  const hex = raw.length === 3 ? raw.split('').map((char) => char + char).join('') : raw
  if (!/^[0-9a-fA-F]{6}$/.test(hex)) return null
  return [0, 2, 4].map((index) => Number.parseInt(hex.slice(index, index + 2), 16)) as [number, number, number]
}

function darkTintHex(color: string, ratio = 0.28): string {
  const accent = parseHexColor(color) || [77, 83, 232]
  const base = [25, 35, 51]
  const mixed = accent.map((channel, index) => Math.round(channel * ratio + base[index] * (1 - ratio)))
  return `#${mixed.map((channel) => channel.toString(16).padStart(2, '0')).join('')}`
}

function nodeAccentStyle(node: Pick<DagNode, 'type' | 'title' | 'config'>): Record<string, string> {
  const visual = nodeVisual(node)
  return {
    '--node-accent': visual.color,
    '--node-tint': visual.tint,
    '--node-tint-dark': darkTintHex(visual.color),
  }
}

const NODE_ICONS: Record<DagNodeType, string> = {
  start: 'M8 5l11 7-11 7z',
  input: 'M8 5l11 7-11 7z',
  end: 'M6 4v16M6 5h12l-2 4 2 4H6',
  llm: 'M12 3l1.8 4.7L18.5 9.5l-4.7 1.8L12 16l-1.8-4.7L5.5 9.5l4.7-1.8L12 3z',
  tool: 'M14.7 6.3a4 4 0 0 0-5.4 5.4L4 17l3 3 5.3-5.3a4 4 0 0 0 5.4-5.4L15.4 11l-2-2 1.3-2.7z',
  knowledge: 'M5 4h6a3 3 0 0 1 3 3v13a3 3 0 0 0-3-3H5zM19 4h-3a3 3 0 0 0-3 3v13a3 3 0 0 1 3-3h3z',
  subworkflow: 'M4 4h6v6H4zM14 14h6v6h-6zM10 7h2a2 2 0 0 1 2 2v5',
  code: 'M8 8l-4 4 4 4M16 8l4 4-4 4M13 6l-2 12',
  condition: 'M5 5v5a4 4 0 0 0 4 4h10M15 10l4 4-4 4',
  intent: 'M12 3a7 7 0 0 0-7 7c0 3 2 5 4 6v3M12 3a7 7 0 0 1 7 7c0 3-2 5-4 6v3M9 21h6',
  loop: 'M20 11a8 8 0 1 0-2.3 5.7M20 5v6h-6',
  batch: 'M4 7h9v9H4zM8 3h12v12M2 11v10h10',
  break: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM9 9h6v6H9z',
  continue: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM9 8.5l3.5 3.5L9 15.5M13.5 8.5 17 12l-3.5 3.5',
  variable: 'M8 4H6a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h2M16 4h2a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-2M9 12h6',
  setvariable: 'M8 4H6a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h2M16 4h2a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-2M8 12h8M12 8v8',
  parallel: 'M6 4v16M12 4v16M18 4v16',
  text: 'M4 5h16M4 12h10M4 19h16',
  json: 'M9 4C6 4 7 9 6 12c1 3 0 8 3 8M15 4c3 0 2 5 3 8-1 3 0 8-3 8',
  http: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM3 12h18M12 3c2.5 2.5 2.5 15 0 18M12 3c-2.5 2.5-2.5 15 0 18',
  database: 'M4 6c0-2 3.6-3 8-3s8 1 8 3-3.6 3-8 3-8-1-8-3zM4 6v12c0 2 3.6 3 8 3s8-1 8-3V6M4 12c0 2 3.6 3 8 3s8-1 8-3',
  output: 'M12 4v10M8 10l4 4 4-4M5 20h14',
  question: 'M9 9a3 3 0 1 1 4.5 2.6c-.9.6-1.5 1.2-1.5 2.4M12 18h.01',
}

function nodeIcon(type: DagNodeType): string {
  return NODE_ICONS[type]
}

function statusLabel(): string {
  const status = workflow.value?.status || 'draft'
  return t(status === 'published' ? 'dagWorkflows.statusPublished' : status === 'disabled' ? 'dagWorkflows.statusDisabled' : 'dagWorkflows.statusDraft')
}

const selectedNode = computed(() => graph.value.nodes.find((node) => node.id === selectedId.value) || null)
const selectedNodeDescription = computed({
  get: () => (selectedNode.value ? nodeDescription(selectedNode.value) : ''),
  set: (value: string) => setNodeDescription(value),
})
const nodeMenuOptions = computed(() => [
  { label: t('dagWorkflows.renameNode'), key: 'rename' },
  { label: t('dagWorkflows.duplicateNode'), key: 'duplicate' },
  { label: t('dagWorkflows.deleteNode'), key: 'delete' },
])
const nodeCardMenuOptions = computed(() => nodeMenuOptions.value)

function openRename(node: DagNode) {
  renameTargetId.value = node.id
  renameValue.value = node.title || node.id
  renameModalOpen.value = true
}
function confirmRename() {
  const node = graph.value.nodes.find((item) => item.id === renameTargetId.value)
  if (node && renameValue.value.trim()) {
    node.title = renameValue.value.trim()
    scheduleHistoryPush()
  }
  renameModalOpen.value = false
}
function testNode(node: DagNode) {
  selectOnlyNode(node.id)
  panelOpen.value = true
  panelTab.value = 'test'
}
function onNodeCardMenuSelect(key: string, node: DagNode) {
  if (key === 'rename') {
    openRename(node)
  } else if (key === 'duplicate') {
    duplicateNode(node)
  } else if (key === 'delete') {
    removeNode(node)
    if (selectedId.value === node.id) panelOpen.value = false
  }
}
function onNodeMenuSelect(key: string) {
  const node = selectedNode.value
  if (!node) return
  if (key === 'rename') {
    openRename(node)
  } else if (key === 'duplicate') {
    duplicateNode(node)
  } else if (key === 'delete') {
    removeNode(node)
    panelOpen.value = false
  }
}

function isSubworkflowNode(node: Pick<DagNode, 'type' | 'title' | 'config'>): boolean {
  return resolvePanelKey(node) === 'subworkflow'
}
function nodeDescription(node: Pick<DagNode, 'type' | 'title' | 'config'>): string {
  return String(node.config?.description || nodeVisual(node).description || '')
}
function setNodeDescription(value: string) {
  if (selectedNode.value) selectedNode.value.config.description = value
}
function descriptionRows(node: Pick<DagNode, 'type' | 'title' | 'config'>): number {
  const text = nodeDescription(node)
  let units = 0
  for (const char of text) units += /[\u0000-\u00ff]/.test(char) ? 0.55 : 1
  return Math.max(1, Math.ceil(units / 28))
}
const selectedNodes = computed(() => graph.value.nodes.filter((node) => selectedNodeIds.value.includes(node.id)))

function isNodeSelected(id: string): boolean {
  return selectedNodeIds.value.includes(id)
}

function selectOnlyNode(id: string): void {
  selectedFrameId.value = ''
  selectedId.value = id
  selectedNodeIds.value = id ? [id] : []
  selectedEdge.value = null
}

function setNodeSelection(ids: string[], primary?: string): void {
  selectedFrameId.value = ''
  const unique = [...new Set(ids.filter((id) => graph.value.nodes.some((node) => node.id === id)))]
  selectedNodeIds.value = unique
  selectedId.value = primary && unique.includes(primary) ? primary : (unique[unique.length - 1] || '')
  selectedEdge.value = null
}

function toggleNodeSelection(id: string): void {
  if (selectedNodeIds.value.includes(id)) {
    const next = selectedNodeIds.value.filter((item) => item !== id)
    setNodeSelection(next, selectedId.value === id ? next[next.length - 1] : selectedId.value)
  } else {
    setNodeSelection([...selectedNodeIds.value, id], id)
  }
}

function selectAllNodes(): void {
  const ids = graph.value.nodes.map((node) => node.id)
  setNodeSelection(ids, ids[ids.length - 1])
  if (panelOpen.value) panelTab.value = 'config'
}

const panelTitle = computed(() => {
  if (panelTab.value === 'test') return t('dagWorkflows.testRun')
  if (panelTab.value === 'versions') return t('dagWorkflows.versions')
  return selectedNode.value ? (selectedNode.value.title || selectedNode.value.id) : t('dagWorkflows.workflowInfo')
})

const panelSubtitle = computed(() => {
  if (panelTab.value === 'test') return t('dagWorkflows.testHint')
  if (panelTab.value === 'versions') return t('dagWorkflows.versionsHint')
  return selectedNode.value
    ? `${nodeTypeLabel(selectedNode.value.type)} · ${t('dagWorkflows.nodeId')} ${selectedNode.value.id}`
    : t('dagWorkflows.infoHint')
})
const startInputs = computed<any[]>(() => {
  const start = graph.value.nodes.find((node) => node.type === 'start')
  if (!start) return []
  if (!Array.isArray(start.config.inputs)) start.config.inputs = []
  return start.config.inputs
})

interface PaletteItem {
  key: string
  label: string
  type: DagNodeType
  title?: string
  config?: Record<string, any>
  color?: string
  icon?: string
  desc?: string
  premium?: boolean
  visualKey?: string
}

interface PaletteGroup {
  key: string
  label: string
  items: PaletteItem[]
}

function makePaletteItem(key: string, label: string, type: DagNodeType, extra: Partial<PaletteItem> = {}): PaletteItem {
  const visual = getVisual(extra.visualKey || key)
  return {
    key,
    label,
    type,
    title: label,
    color: visual.color,
    icon: visual.icon,
    desc: visual.description,
    ...extra,
  }
}

function favoriteItem(key: string, label: string, color: string, premium = false): PaletteItem {
  return {
    key,
    label,
    type: 'tool',
    title: label,
    config: { capabilityRef: `coze.favorite.${key}`, arguments: {} },
    color,
    icon: 'M12 3l7 4v10l-7 4-7-4V7l7-4zm0 4.2L8.2 9.4 12 11.6l3.8-2.2L12 7.2z',
    desc: label,
    premium,
  }
}

function extraItem(key: string, label: string, extra: Partial<PaletteItem> = {}): PaletteItem {
  const visual = getVisual(key)
  return {
    key,
    label,
    type: 'tool',
    title: label,
    config: { capabilityRef: `coze.${key}`, uiKind: key, arguments: {} },
    color: visual.color,
    icon: visual.icon,
    desc: visual.description,
    ...extra,
  }
}

const PALETTE_GROUPS: PaletteGroup[] = [
  {
    key: 'top',
    label: '',
    items: [
      makePaletteItem('llm', '大模型', 'llm'),
      makePaletteItem('tool', '插件', 'tool'),
      makePaletteItem('subworkflow', '工作流', 'subworkflow'),
    ],
  },
  {
    key: 'favorites',
    label: '已收藏插件',
    items: [
      favoriteItem('music_bg', '背景音乐库', '#2f7cf6'),
      favoriteItem('image_format', '图片格式转换', '#3b82f6'),
      favoriteItem('image_understand', '图片理解', '#1f6feb'),
      favoriteItem('dream_video', '即梦视频生成', '#1d4ed8'),
      favoriteItem('voice_synth', '语音合成', '#111827', true),
      favoriteItem('video_tools', '视频工具', '#7c8594', true),
      favoriteItem('video_edit', '视频剪辑工具', '#2563eb', true),
      favoriteItem('jianying', '剪映小助手', '#111827'),
      favoriteItem('dream_image', '即梦图片生成', '#111827'),
    ],
  },
  {
    key: 'logic',
    label: '业务逻辑',
    items: [
      makePaletteItem('code', '代码', 'code'),
      makePaletteItem('condition', '选择器', 'condition'),
      makePaletteItem('intent', '意图识别', 'intent'),
      makePaletteItem('loop', '循环', 'loop'),
      makePaletteItem('setvariable', '设置变量', 'setvariable'),
      makePaletteItem('break', '终止循环', 'break'),
      makePaletteItem('continue', '继续循环', 'continue'),
      makePaletteItem('batch', '批处理', 'batch'),
      makePaletteItem('variable', '变量聚合', 'variable'),
      makePaletteItem('parallel', '异步任务', 'parallel', { visualKey: 'asyncTask' }),
    ],
  },
  {
    key: 'io',
    label: '输入&输出',
    items: [
      makePaletteItem('input', '输入', 'input', { visualKey: 'input' }),
      makePaletteItem('output', '输出', 'output', { visualKey: 'output' }),
    ],
  },
  {
    key: 'database',
    label: '数据库',
    items: [
      makePaletteItem('db_sql', 'SQL自定义', 'database', { visualKey: 'dbSql', config: { operation: 'sql' } }),
      makePaletteItem('db_insert', '新增数据', 'database', { visualKey: 'dbInsert', config: { operation: 'insert' } }),
      makePaletteItem('db_update', '更新数据', 'database', { visualKey: 'dbUpdate', config: { operation: 'update' } }),
      makePaletteItem('db_query', '查询数据', 'database', { visualKey: 'dbQuery', config: { operation: 'query' } }),
      makePaletteItem('db_delete', '删除数据', 'database', { visualKey: 'dbDelete', config: { operation: 'delete' } }),
    ],
  },
  {
    key: 'knowledge',
    label: '知识库',
    items: [
      makePaletteItem('knowledge_write', '知识库写入', 'knowledge', { visualKey: 'knowledgeWrite', config: { kind: 'write' } }),
      makePaletteItem('knowledge_search', '知识库检索', 'knowledge', { visualKey: 'knowledgeSearch', config: { kind: 'search' } }),
      makePaletteItem('knowledge_delete', '知识库删除', 'knowledge', { visualKey: 'knowledgeDelete', config: { kind: 'delete' } }),
      extraItem('longTermWrite', '长期记忆写入', { premium: true }),
      extraItem('longTermSearch', '长期记忆检索', { premium: true }),
    ],
  },
  {
    key: 'image',
    label: '图像处理',
    items: [
      extraItem('imageGenerate', '图像生成', { premium: true }),
      extraItem('canvas', '画板'),
      extraItem('cutout', '抠图', { premium: true }),
      extraItem('promptOptimize', '提示词优化', { premium: true }),
      extraItem('qualityEnhance', '画质提升', { premium: true }),
      {
        key: 'moreImage',
        label: '更多图像插件',
        type: 'tool',
        title: '更多图像插件',
        config: { capabilityRef: 'coze.plugins.more', uiKind: 'tool', arguments: {} },
        color: '#86909c',
        icon: 'M6 12h.01M12 12h.01M18 12h.01',
        desc: '更多图像插件',
      },
    ],
  },
  {
    key: 'media',
    label: '音视频处理',
    items: [
      extraItem('videoGenerate', '视频生成', { premium: true }),
      extraItem('videoExtractAudio', '视频提取音频'),
      extraItem('videoExtractFrames', '视频抽帧'),
    ],
  },
  {
    key: 'components',
    label: '组件',
    items: [
      makePaletteItem('question', '问答', 'question'),
      makePaletteItem('text', '文本处理', 'text'),
      makePaletteItem('http', 'HTTP 请求', 'http'),
      makePaletteItem('json_stringify', 'JSON 序列化', 'json', { visualKey: 'jsonStringify', config: { mode: 'stringify' } }),
      makePaletteItem('json_parse', 'JSON 反序列化', 'json', { visualKey: 'jsonParse', config: { mode: 'parse' } }),
    ],
  },
  {
    key: 'conversation',
    label: '会话管理',
    items: [
      extraItem('conversationCreate', '创建会话'),
      extraItem('conversationUpdate', '修改会话'),
      extraItem('conversationDelete', '删除会话'),
      extraItem('conversationList', '查询会话列表'),
    ],
  },
  {
    key: 'conversationHistory',
    label: '会话历史',
    items: [
      extraItem('conversationHistoryGet', '查询会话历史'),
      extraItem('conversationHistoryClear', '清空会话历史'),
    ],
  },
  {
    key: 'message',
    label: '消息',
    items: [
      extraItem('messageCreate', '创建消息'),
      extraItem('messageUpdate', '修改消息'),
      extraItem('messageDelete', '删除消息'),
      extraItem('messageList', '查询消息列表'),
    ],
  },
]

const HIDDEN_PALETTE_GROUPS = new Set(['favorites', 'conversation', 'conversationHistory', 'message', 'image', 'media'])
const paletteGroups = computed<PaletteGroup[]>(() => PALETTE_GROUPS.filter((group) => !HIDDEN_PALETTE_GROUPS.has(group.key)))

const addNodeOptions = computed(() =>
  paletteGroups.value.flatMap((group) => group.items
    .filter((item, index, list) => list.findIndex((other) => other.label === item.label) === index)
    .map((item) => ({ label: item.label, key: item.key }))),
)

const filteredPaletteGroups = computed<PaletteGroup[]>(() => {
  const keyword = paletteKeyword.value.trim().toLowerCase()
  if (!keyword) return paletteGroups.value
  return paletteGroups.value
    .map((group) => ({
      ...group,
      items: group.items.filter((item) => `${item.label} ${item.desc || ''} ${item.key}`.toLowerCase().includes(keyword)),
    }))
    .filter((group) => group.items.length > 0)
})

const canUndo = computed(() => undoStack.value.length > 1)
const canRedo = computed(() => redoStack.value.length > 0)

function stateSnapshot(): string {
  return JSON.stringify({ graph: graph.value, positions: positions.value })
}

function pushHistory() {
  if (suppressHistory || !workflow.value) return
  const snapshotValue = stateSnapshot()
  if (undoStack.value[undoStack.value.length - 1] === snapshotValue) return
  undoStack.value.push(snapshotValue)
  if (undoStack.value.length > 80) undoStack.value.shift()
  redoStack.value = []
}

function scheduleHistoryPush() {
  if (suppressHistory) return
  if (historyTimer) window.clearTimeout(historyTimer)
  historyTimer = window.setTimeout(() => {
    historyTimer = undefined
    pushHistory()
  }, 250)
}

function applySnapshot(value: string) {
  let parsed: { graph?: DagGraph; positions?: Record<string, Point> } | null = null
  try {
    parsed = JSON.parse(value)
  } catch {
    return
  }
  if (!parsed?.graph) return
  suppressHistory = true
  graph.value = normalizeLoaded(parsed.graph)
  positions.value = { ...(parsed.positions || {}) }
  clearSelection()
  lineAddMenuEdge.value = null
  snapGuides.value = { vertical: [], horizontal: [] }
  nodeRunStatus.value = {}
  ensurePositions()
  window.setTimeout(() => {
    suppressHistory = false
  }, 400)
}

function undo() {
  if (!canUndo.value) return
  redoStack.value.push(stateSnapshot())
  undoStack.value.pop()
  applySnapshot(undoStack.value[undoStack.value.length - 1])
}

function redo() {
  if (!canRedo.value) return
  const value = redoStack.value.pop() as string
  undoStack.value.push(value)
  applySnapshot(value)
}

function onPaletteDragStart(event: DragEvent, type: DagNodeType, item?: PaletteItem) {
  paletteDragging.value = true
  paletteDragItem = item || null
  if (!event.dataTransfer) return
  event.dataTransfer.setData('application/x-dag-node-type', type)
  event.dataTransfer.effectAllowed = 'copy'
}

function onPaletteDragEnd() {
  window.setTimeout(() => {
    paletteDragging.value = false
    paletteDragItem = null
  }, 50)
}

const paletteStyle = computed<Record<string, string>>(() => {
  const rect = paletteAnchorRect.value
  const width = 445
  const margin = 8
  const viewportWidth = typeof window !== 'undefined' ? window.innerWidth : 1280
  const viewportHeight = typeof window !== 'undefined' ? window.innerHeight : 800
  if (!rect) return { left: `${margin}px`, top: `${margin}px`, maxHeight: `${viewportHeight - margin * 2}px` }
  const left = Math.max(margin, Math.min(rect.left, viewportWidth - width - margin))
  const belowTop = rect.bottom + margin
  const availableBelow = viewportHeight - belowTop - margin
  if (availableBelow >= 280) {
    return {
      left: `${left}px`,
      top: `${belowTop}px`,
      maxHeight: `${Math.max(240, availableBelow)}px`,
    }
  }
  const preferredHeight = Math.min(720, viewportHeight - margin * 2)
  const top = Math.max(margin, rect.top - preferredHeight - margin)
  return {
    left: `${left}px`,
    top: `${top}px`,
    maxHeight: `${preferredHeight}px`,
  }
})

function capturePaletteAnchor(target: EventTarget | null): void {
  const element = target instanceof HTMLElement ? target : null
  if (!element) {
    paletteAnchorRect.value = null
    return
  }
  const rect = element.getBoundingClientRect()
  paletteAnchorRect.value = {
    left: rect.left,
    right: rect.right,
    top: rect.top,
    bottom: rect.bottom,
    width: rect.width,
    height: rect.height,
  }
}

function openPaletteFromEvent(
  event: Event,
  options: { connectSource?: { sourceId: string; port: PortKey; bodyStartId?: string }; containerId?: string } = {},
): void {
  capturePaletteAnchor(event.currentTarget)
  pendingConnection.value = null
  paletteConnectSource.value = options.connectSource || null
  containerAddForId.value = options.containerId || ''
  paletteKeyword.value = ''
  paletteOpen.value = true
}

function openPaletteAtPoint(
  clientX: number,
  clientY: number,
  options: { connectSource?: { sourceId: string; port: PortKey; bodyStartId?: string }; containerId?: string } = {},
): void {
  paletteAnchorRect.value = {
    left: clientX,
    right: clientX,
    top: clientY,
    bottom: clientY,
    width: 0,
    height: 0,
  }
  paletteConnectSource.value = options.connectSource || null
  containerAddForId.value = options.containerId || ''
  paletteKeyword.value = ''
  paletteOpen.value = true
}

function openPendingConnectPalette(
  state: { sourceId: string; sourcePort: PortKey; bodyStartId?: string },
  clientPoint: Point,
): void {
  const point = stagePoint(clientPoint.x, clientPoint.y)
  lineAddMenuEdge.value = null
  connectAddMenu.value = null
  pendingConnection.value = {
    sourceId: state.sourceId,
    sourcePort: state.sourcePort,
    bodyStartId: state.bodyStartId,
    point,
  }
  openPaletteAtPoint(clientPoint.x, clientPoint.y, {
    connectSource: { sourceId: state.sourceId, port: state.sourcePort, bodyStartId: state.bodyStartId },
    containerId: state.bodyStartId || undefined,
  })
}

function openToolbarPalette(event: Event): void {
  if (paletteOpen.value) {
    closePalette()
    return
  }
  openPaletteFromEvent(event)
}

function openPortAddPalette(event: Event, sourceId: string, port: PortKey): void {
  openPaletteFromEvent(event, { connectSource: { sourceId, port } })
}

function onPaletteDrop(event: DragEvent) {
  const type = (paletteDragItem?.type || event.dataTransfer?.getData('application/x-dag-node-type')) as DagNodeType | ''
  if (!type) return
  const point = stagePoint(event.clientX, event.clientY)
  const connectSource = paletteConnectSource.value
  if (paletteDragItem) {
    const item = paletteDragItem
    if (connectSource && item.type !== 'start') {
      addNode(item.type, connectSource.sourceId, connectSource.port, point, { title: item.title || item.label, config: item.config })
    } else {
      addNode(item.type, undefined, undefined, point, { title: item.title || item.label, config: item.config })
    }
  } else if (connectSource && type !== 'start') {
    addNode(type, connectSource.sourceId, connectSource.port, point)
  } else {
    addNode(type, undefined, undefined, point)
  }
  closePalette()
}

function closePalette() {
  paletteOpen.value = false
  containerAddForId.value = ''
  paletteConnectSource.value = null
  paletteAnchorRect.value = null
  paletteDragItem = null
  pendingConnection.value = null
}

function togglePalette(event?: Event) {
  if (paletteOpen.value) closePalette()
  else if (event) openPaletteFromEvent(event)
  else paletteOpen.value = true
}

function addNodeFromPaletteItem(item: PaletteItem, dropPoint?: Point) {
  if (paletteDragging.value) return
  const connectSource = paletteConnectSource.value
  const preset = { title: item.title || item.label, config: item.config }
  const point = dropPoint || pendingConnection.value?.point
  if (connectSource) {
    addNode(item.type, connectSource.sourceId, connectSource.port, point, preset)
  } else {
    addNode(item.type, undefined, undefined, point, preset)
  }
  closePalette()
}

function addNodeFromPalette(type: DagNodeType) {
  if (paletteDragging.value) return
  const connectSource = paletteConnectSource.value
  const point = pendingConnection.value?.point
  if (connectSource) addNode(type, connectSource.sourceId, connectSource.port, point)
  else addNode(type, undefined, undefined, point)
  closePalette()
}

function isContainerNode(node: { type?: string } | null | undefined): boolean {
  return node?.type === 'loop' || node?.type === 'batch'
}

function isTerminalNode(node: { type?: string } | null | undefined): boolean {
  return node?.type === 'end' || node?.type === 'break' || node?.type === 'continue'
}

function activeContainerIdForSelection(): string {
  if (containerAddForId.value) return containerAddForId.value
  const nodes = graph.value.nodes
  const findBy = (id: string) => nodes.find((node) => node.id === id)
  if (selectedFrameId.value) {
    const frameNode = findBy(selectedFrameId.value)
    if (frameNode && isContainerNode(frameNode)) return frameNode.id
  }
  const primary = findBy(selectedId.value)
    || selectedNodeIds.value.map(findBy).find((node): node is DagNode => Boolean(node))
  if (!primary) return ''
  if (isContainerNode(primary)) return primary.id
  const parentId = String(primary.config?.parentId || '')
  if (parentId && isContainerNode(findBy(parentId))) return parentId
  return ''
}

function isActiveContainer(node: DagNode): boolean {
  return activeContainerIdForSelection() === node.id
}

interface CardParamRow { name: string; type?: string }

function cardTypePrefix(type?: string): string {
  return type ? typePrefix(type) : ''
}

function cardParamRows(list: unknown): CardParamRow[] {
  if (!Array.isArray(list)) return []
  const rows: CardParamRow[] = []
  for (const item of list) {
    if (typeof item === 'string') {
      if (item.trim()) rows.push({ name: item.trim() })
      continue
    }
    if (!item || typeof item !== 'object') continue
    const source = item as Record<string, any>
    const name = String(source.name ?? source.key ?? '').trim()
    if (!name) continue
    rows.push({ name, type: String(source.type || '') })
  }
  return rows
}

function cardObjectRows(value: unknown): CardParamRow[] {
  if (Array.isArray(value)) return cardParamRows(value)
  if (value && typeof value === 'object') {
    return Object.keys(value as Record<string, unknown>)
      .map((name) => name.trim())
      .filter(Boolean)
      .map((name) => ({ name }))
  }
  return []
}

function dedupeCardRows(rows: CardParamRow[]): CardParamRow[] {
  const seen = new Set<string>()
  const result: CardParamRow[] = []
  for (const row of rows) {
    if (!row.name || seen.has(row.name)) continue
    seen.add(row.name)
    result.push(row)
  }
  return result
}

function nodeCardInputRows(node: DagNode): CardParamRow[] {
  const config = node.config || {}
  if (node.type === 'condition' || node.type === 'break' || node.type === 'continue') return []
  if (node.type === 'start' || node.type === 'input') {
    return dedupeCardRows(cardParamRows(config.inputs)).slice(0, 8)
  }
  if (node.type === 'end' || node.type === 'output') return []
  if (node.type === 'variable') {
    const groups = cardParamRows(config.groups)
    if (groups.length) return groups.slice(0, 6)
    return config.name ? [{ name: String(config.name), type: String(config.valueType || 'string') }] : []
  }
  if (node.type === 'setvariable') {
    const rows = cardParamRows(config.assignments)
    if (rows.length) return rows.slice(0, 6)
    return config.name ? [{ name: String(config.name) }] : []
  }
  if (node.type === 'parallel') {
    const tasks = cardObjectRows(config.tasks)
    if (tasks.length) return tasks.slice(0, 6)
    return []
  }
  if (node.type === 'database') {
    return dedupeCardRows([
      ...cardObjectRows(config.filters),
      ...cardObjectRows(config.data),
    ]).slice(0, 6)
  }
  return dedupeCardRows([
    ...cardParamRows(config.inputParameters),
    ...cardParamRows(config.inputs),
    ...cardObjectRows(config.arguments),
    ...cardObjectRows(config.params),
    ...cardObjectRows(config.headers),
    ...cardObjectRows(config.bodyForm),
  ]).slice(0, 6)
}

function nodeCardOutputRows(node: DagNode): CardParamRow[] {
  const config = node.config || {}
  if (node.type === 'start' || node.type === 'condition' || node.type === 'break' || node.type === 'continue') return []
  const outputs = cardParamRows(config.outputs)
  if (outputs.length) return outputs.slice(0, 6)
  if (node.type === 'end' || node.type === 'output') return []
  if (node.type === 'llm') return [{ name: String(config.outputKey || 'output'), type: config.parseJson ? 'object' : 'string' }]
  if (node.type === 'http') return [{ name: String(config.outputKey || 'response'), type: '' }]
  if (node.type === 'json') {
    return [{ name: String(config.outputKey || 'output'), type: '' }]
  }
  if (node.type === 'text') return [{ name: 'output', type: 'string' }]
  if (node.type === 'intent') return [{ name: 'classificationId', type: 'integer' }]
  if (node.type === 'tool' || node.type === 'knowledge') return [{ name: 'result', type: 'object' }]
  if (node.type === 'subworkflow') return [{ name: 'output', type: 'string' }]
  if (node.type === 'database') return [{ name: 'result', type: 'array' }]
  if (node.type === 'question') return [{ name: String(config.variable || 'answer'), type: 'string' }]
  if (node.type === 'parallel') {
    return [
      { name: 'taskId', type: 'string' },
      { name: 'msg', type: 'string' },
    ]
  }
  if (node.type === 'code') return [{ name: 'content', type: 'string' }]
  if (node.type === 'variable') return [{ name: 'output', type: 'string' }]
  if (node.type === 'setvariable') {
    const names = cardParamRows(config.assignments).map((row) => row.name)
    return names.length ? names.slice(0, 6).map((name) => ({ name, type: 'boolean' })) : [{ name: 'result', type: 'boolean' }]
  }
  return []
}

function showCardInputRow(node: DagNode): boolean {
  return node.type !== 'end' && node.type !== 'output' && node.type !== 'break' && node.type !== 'continue'
}

function showCardOutputRow(node: DagNode): boolean {
  return node.type !== 'start' && node.type !== 'input' && node.type !== 'break' && node.type !== 'continue'
}

function nodeCardDescription(node: DagNode): string {
  const config = node.config || {}
  const description = typeof config.description === 'string' ? config.description.trim() : ''
  if (description) return description
  if (node.type === 'break' || node.type === 'continue') return nodeVisual(node).description
  if (node.type === 'tool' || node.type === 'knowledge') {
    return String(config.capabilityRef || config.kind || '').trim()
  }
  if (node.type === 'subworkflow') return String(config.workflowName || config.workflow || '').trim()
  if (node.type === 'code') return String(config.language || '').trim()
  return ''
}

function conditionOperatorText(operator: string): string {
  const labels: Record<string, string> = {
    equals: '=', not_equals: '!=', contains: '包含', not_contains: '不包含',
    is_empty: '为空', is_not_empty: '不为空', gt: '>', gte: '>=', lt: '<', lte: '<=',
  }
  return labels[operator] || operator || ''
}

function conditionCardText(node: DagNode): string {
  const config = node.config || {}
  if (Array.isArray(config.branches) && config.branches.length) {
    const first = config.branches[0]
    const condition = Array.isArray(first?.conditions) ? first.conditions[0] : null
    if (condition) {
      const left = String(condition.left || '').trim()
      const right = String(condition.right || '').trim()
      return [left, conditionOperatorText(String(condition.operator || '')), right].filter(Boolean).join(' ')
    }
  }
  const left = String(config.left || '').trim()
  const right = String(config.right || '').trim()
  return [left, conditionOperatorText(String(config.operator || '')), right].filter(Boolean).join(' ')
}

function frameSizeKey(id: string): string {
  return `utech:dagflow:frames:${id}`
}

function loadSavedFrameSizes(id: string): Record<string, FrameSize> {
  try {
    const raw = window.localStorage.getItem(frameSizeKey(id))
    if (!raw) return {}
    const parsed = JSON.parse(raw)
    if (!parsed || typeof parsed !== 'object') return {}
    const result: Record<string, FrameSize> = {}
    for (const [nodeId, value] of Object.entries(parsed as Record<string, any>)) {
      if (value && typeof value === 'object' && Number.isFinite(Number(value.w)) && Number.isFinite(Number(value.h))) {
        result[nodeId] = {
          w: Number(value.w),
          h: Number(value.h),
          offsetX: Number.isFinite(Number(value.offsetX)) ? Number(value.offsetX) : 0,
          offsetY: Number.isFinite(Number(value.offsetY)) ? Number(value.offsetY) : 0,
        }
      }
    }
    return result
  } catch {
    return {}
  }
}

function saveFrameSizes() {
  if (!workflow.value) return
  try {
    window.localStorage.setItem(frameSizeKey(workflow.value.id), JSON.stringify(frameSizes.value))
  } catch {
    /* layout persistence is best effort */
  }
}

function frameRectForNode(node: DagNode) {
  const def = FRAME_DEFAULTS[node.type]
  if (!def) return null
  const pos = positions.value[node.id] || { x: 0, y: 0 }
  const saved = frameSizes.value[node.id]
  const min = FRAME_MIN_SIZES[node.type] || { w: 120, h: 120 }
  const w = Math.max(min.w, Number(saved?.w) || def.w)
  const h = Math.max(min.h, Number(saved?.h) || def.h)
  const rawOffset = Number(saved?.offsetY) || 0
  const offsetY = Math.max(8 - def.gap, rawOffset)
  const offsetX = Number(saved?.offsetX) || 0
  const gap = def.gap + offsetY
  return {
    x: pos.x + NODE_WIDTH / 2 - w / 2 + offsetX,
    y: pos.y + NODE_HEIGHT + gap,
    w,
    h,
    gap,
    offsetX,
    offsetY,
  }
}

const containerFrames = computed(() => graph.value.nodes
  .filter((node) => isContainerNode(node))
  .map((node) => {
    const rect = frameRectForNode(node)
    if (!rect) return null
    return {
      node,
      type: node.type,
      x: rect.x,
      y: rect.y,
      w: rect.w,
      h: rect.h,
      gap: rect.gap,
      label: node.type === 'loop' ? t('dagWorkflows.loopBody') : t('dagWorkflows.batchBody'),
      info: node.type === 'loop' ? t('dagWorkflows.loopBodyInfo') : t('dagWorkflows.batchBodyInfo'),
    }
  })
  .filter((frame): frame is NonNullable<typeof frame> => Boolean(frame)))

function frameStyle(frame: { x: number; y: number; w: number; h: number; gap: number }) {
  return {
    transform: `translate3d(${frame.x}px, ${frame.y}px, 0)`,
    width: `${frame.w}px`,
    height: `${frame.h}px`,
    '--frame-gap': `${frame.gap}px`,
    '--node-tint-dark': darkTintHex('#00b2b2'),
  }
}

function frameRectById(containerId: string) {
  const node = graph.value.nodes.find((item) => item.id === containerId)
  if (!node || !isContainerNode(node)) return null
  return frameRectForNode(node)
}

function pointInFrameRect(containerId: string, point: Point): boolean {
  const rect = frameRectById(containerId)
  if (!rect) return false
  return point.x >= rect.x && point.x <= rect.x + rect.w
    && point.y >= rect.y && point.y <= rect.y + rect.h
}

function frameBodyPortPoint(nodeId: string, end: 'start' | 'end'): Point | null {
  const node = graph.value.nodes.find((item) => item.id === nodeId)
  if (!node || !isContainerNode(node)) return null
  const rect = frameRectForNode(node)
  if (!rect) return null
  return {
    x: end === 'start' ? rect.x : rect.x + rect.w,
    y: rect.y + FRAME_HEADER_HEIGHT + (rect.h - FRAME_HEADER_HEIGHT) / 2,
  }
}

function selectContainerFrame(node: DagNode) {
  selectedFrameId.value = node.id
  selectedId.value = ''
  selectedNodeIds.value = []
  selectedEdge.value = null
  lineAddMenuEdge.value = null
}

function hasBodyStartLink(containerId: string): boolean {
  return graph.value.edges.some((edge) => {
    if (edge.source !== containerId) return false
    const target = graph.value.nodes.find((node) => node.id === edge.target)
    return target?.config?.parentId === containerId
  })
}

function hasBodyEndLink(containerId: string): boolean {
  const node = graph.value.nodes.find((item) => item.id === containerId)
  const links = Array.isArray(node?.config?.bodyEndLinks) ? node.config.bodyEndLinks : []
  return links.some((link: any) => (
    link && link.source && canConnectSourceToBodyEnd(String(link.source), containerId)
  ))
}

function isDescendantOfContainer(nodeId: string, containerId: string): boolean {
  let current = graph.value.nodes.find((node) => node.id === nodeId)
  const seen = new Set<string>()
  while (current && !seen.has(current.id)) {
    seen.add(current.id)
    const parentId = String(current.config?.parentId || '')
    if (!parentId) return false
    if (parentId === containerId) return true
    current = graph.value.nodes.find((node) => node.id === parentId)
  }
  return false
}

function canConnectSourceToBodyEnd(sourceId: string, containerId: string): boolean {
  if (!sourceId || sourceId === containerId) return false
  const source = graph.value.nodes.find((node) => node.id === sourceId)
  if (!source || isTerminalNode(source)) return false
  return isDescendantOfContainer(sourceId, containerId)
}

function nearestEndPortAt(clientX: number, clientY: number): string {
  if (!pointInViewport(clientX, clientY)) return ''
  const stage = stagePoint(clientX, clientY)
  const pad = 28 / zoom.value
  let best = ''
  let bestDistance = Infinity
  for (const frame of containerFrames.value) {
    const point = frameBodyPortPoint(frame.node.id, 'end')
    if (!point) continue
    const distance = Math.hypot(stage.x - point.x, stage.y - point.y)
    if (distance <= pad && distance < bestDistance) {
      best = frame.node.id
      bestDistance = distance
    }
  }
  return best
}

function addBodyEndLink(containerId: string, source: string, sourcePort: PortKey) {
  const container = graph.value.nodes.find((node) => node.id === containerId)
  if (!container) return false
  const links = Array.isArray(container.config.bodyEndLinks) ? container.config.bodyEndLinks : []
  const exists = links.some((link: any) => (
    link && String(link.source || '') === source && (link.sourcePort || 'default') === sourcePort
  ))
  if (exists) return false
  container.config.bodyEndLinks = [...links, { source, sourcePort }]
  return true
}

function connectToBodyEnd(containerId: string) {
  const state = connecting.value
  if (!state || state.reverseTargetId) return
  if (!canConnectSourceToBodyEnd(state.sourceId, containerId)) return
  const sourceNode = graph.value.nodes.find((node) => node.id === state.sourceId)
  if (!sourceNode) return
  const port: PortKey = sourceNode.type === 'condition'
    ? (state.sourcePort === 'false' ? 'false' : 'true')
    : 'default'
  addBodyEndLink(containerId, sourceNode.id, port)
}

function moveEdgeToBodyEnd(edge: DagEdge, containerId: string): boolean {
  if (!canConnectSourceToBodyEnd(edge.source, containerId)) return false
  const index = graph.value.edges.indexOf(edge)
  if (index >= 0) graph.value.edges.splice(index, 1)
  if (selectedEdge.value === edge) selectedEdge.value = null
  addBodyEndLink(containerId, edge.source, edge.sourcePort || 'default')
  pushHistory()
  return true
}

function removeBodyEndLink(link: { containerId: string; index: number }) {
  const container = graph.value.nodes.find((node) => node.id === link.containerId)
  const links = Array.isArray(container?.config?.bodyEndLinks) ? container!.config.bodyEndLinks : null
  if (!container || !links) return
  container.config.bodyEndLinks = links.filter((_: any, index: number) => index !== link.index)
}

const bodyEndLinks = computed(() => {
  const result: Array<{
    key: string
    containerId: string
    index: number
    source: string
    sourcePort: PortKey
    path: string
    mid: Point
  }> = []
  for (const frame of containerFrames.value) {
    const rawLinks = Array.isArray(frame.node.config?.bodyEndLinks) ? frame.node.config.bodyEndLinks : []
    rawLinks.forEach((raw: any, index: number) => {
      const source = String(raw?.source || '')
      const sourcePort: PortKey = raw?.sourcePort === 'true'
        ? 'true'
        : raw?.sourcePort === 'false'
          ? 'false'
          : 'default'
      if (!source || !canConnectSourceToBodyEnd(source, frame.node.id)) return
      const from = outputPoint(source, sourcePort)
      const to = frameBodyPortPoint(frame.node.id, 'end')
      if (!from || !to) return
      result.push({
        key: `body-end-${frame.node.id}-${source}-${sourcePort}-${index}`,
        containerId: frame.node.id,
        index,
        source,
        sourcePort,
        path: bezierPath(from, to),
        mid: { x: (from.x + to.x) / 2, y: (from.y + to.y) / 2 },
      })
    })
  }
  return result
})

const containerLinks = computed(() => containerFrames.value.map((frame) => {
  const pos = positions.value[frame.node.id]
  if (!pos) return null
  const from = { x: pos.x + NODE_WIDTH / 2, y: pos.y + NODE_HEIGHT }
  const to = { x: frame.x + frame.w / 2, y: frame.y }
  if (Math.abs(to.x - from.x) < 0.5) {
    return { key: `container-link-${frame.node.id}`, path: `M ${from.x} ${from.y} L ${to.x} ${to.y}` }
  }
  const curve = Math.max(40, Math.max(Math.abs(to.x - from.x), Math.abs(to.y - from.y)) * 0.5)
  return {
    key: `container-link-${frame.node.id}`,
    path: `M ${from.x} ${from.y} C ${from.x} ${from.y + curve}, ${to.x} ${to.y - curve}, ${to.x} ${to.y}`,
  }
}).filter((link): link is NonNullable<typeof link> => Boolean(link)))

function namedEntryNames(list: unknown): string[] {
  if (!Array.isArray(list)) return []
  return list
    .map((item: any) => String(item?.name ?? '').trim())
    .filter((name: string) => Boolean(name))
}

function containerVariableNames(node: DagNode): string[] {
  return namedEntryNames(node.config?.variableParameters)
}

function containerInputNames(node: DagNode): string[] {
  return namedEntryNames(node.config?.inputParameters)
}

function containerOutputNames(node: DagNode): string[] {
  return namedEntryNames(node.config?.outputs)
}

type FrameResizeDir = 'n' | 'e' | 's' | 'w' | 'ne' | 'nw' | 'se' | 'sw'
let frameResize: {
  nodeId: string
  pointerId: number
  startClient: Point
  startW: number
  startH: number
  startOffsetX: number
  startOffsetY: number
  startY: number
  startBottom: number
  dir: FrameResizeDir
} | null = null

function startFrameResize(event: PointerEvent, node: DagNode, dir: FrameResizeDir = 'se') {
  if (event.button !== 0) return
  selectedFrameId.value = node.id
  selectedId.value = ''
  selectedNodeIds.value = []
  selectedEdge.value = null
  const rect = frameRectForNode(node)
  if (!rect) return
  frameResize = {
    nodeId: node.id,
    pointerId: event.pointerId,
    startClient: { x: event.clientX, y: event.clientY },
    startW: rect.w,
    startH: rect.h,
    startOffsetX: rect.offsetX,
    startOffsetY: rect.offsetY,
    startY: rect.y,
    startBottom: rect.y + rect.h,
    dir,
  }
  window.addEventListener('pointermove', onFrameResizeMove)
  window.addEventListener('pointerup', onFrameResizeUp)
  window.addEventListener('pointercancel', onFrameResizeUp)
}

function onFrameResizeMove(event: PointerEvent) {
  if (!frameResize || event.pointerId !== frameResize.pointerId) return
  if (event.buttons === 0) {
    onFrameResizeUp(event)
    return
  }
  const node = graph.value.nodes.find((item) => item.id === frameResize?.nodeId)
  if (!node || !isContainerNode(node)) return
  const min = FRAME_MIN_SIZES[node.type] || { w: 120, h: 120 }
  const def = FRAME_DEFAULTS[node.type] || FRAME_DEFAULTS.loop
  const dx = (event.clientX - frameResize.startClient.x) / zoom.value
  const dy = (event.clientY - frameResize.startClient.y) / zoom.value
  let w = frameResize.startW
  let h = frameResize.startH
  let offsetX = frameResize.startOffsetX
  let offsetY = frameResize.startOffsetY
  // Resize freely along each axis while keeping the opposite corner/edge fixed.
  if (frameResize.dir.includes('e')) w = frameResize.startW + dx
  if (frameResize.dir.includes('w')) w = frameResize.startW - dx
  w = Math.max(min.w, Math.round(w))
  if (frameResize.dir.includes('e')) {
    offsetX = frameResize.startOffsetX + (w - frameResize.startW) / 2
  } else if (frameResize.dir.includes('w')) {
    offsetX = frameResize.startOffsetX + (frameResize.startW - w) / 2
  }
  if (frameResize.dir.includes('s')) h = frameResize.startH + dy
  if (frameResize.dir.includes('n')) {
    const pos = positions.value[node.id] || { x: 0, y: 0 }
    const minGap = 8
    const minTop = pos.y + NODE_HEIGHT + minGap
    const maxTop = frameResize.startBottom - min.h
    const top = Math.min(maxTop, Math.max(minTop, frameResize.startY + dy))
    h = frameResize.startBottom - top
    offsetY = top - (pos.y + NODE_HEIGHT + def.gap)
  }
  h = Math.max(min.h, Math.round(h))
  frameSizes.value = {
    ...frameSizes.value,
    [frameResize.nodeId]: {
      w,
      h,
      offsetX: Math.round(offsetX),
      offsetY: Math.round(offsetY),
    },
  }
}

function onFrameResizeUp(event?: PointerEvent) {
  if (event && frameResize && event.pointerId !== frameResize.pointerId) return
  frameResize = null
  window.removeEventListener('pointermove', onFrameResizeMove)
  window.removeEventListener('pointerup', onFrameResizeUp)
  window.removeEventListener('pointercancel', onFrameResizeUp)
  saveFrameSizes()
}

type FrameDragState = {
  nodeId: string
  pointerId: number
  startClient: Point
  originOffsetX: number
  originOffsetY: number
  startW: number
  startH: number
  origins: Record<string, Point>
  moved: boolean
}
let frameDrag: FrameDragState | null = null
const draggingFrameId = ref('')

function collectBodyDescendantIds(containerId: string): string[] {
  const result: string[] = []
  const queue = [containerId]
  while (queue.length) {
    const parentId = queue.shift() as string
    for (const node of graph.value.nodes) {
      if (node.config?.parentId === parentId && !result.includes(node.id)) {
        result.push(node.id)
        queue.push(node.id)
      }
    }
  }
  return result
}

function onFramePointerDown(event: PointerEvent, node: DagNode) {
  if (event.button !== 0) return
  const target = event.target as Element | null
  if (target?.closest('.container-resize-edge, .container-resize-corner, .container-body-port, .container-top-dot, .container-frame-add')) return
  event.preventDefault()
  event.stopPropagation()
  selectContainerFrame(node)
  const rect = frameRectForNode(node)
  if (!rect) return
  const ids = collectBodyDescendantIds(node.id)
  const origins: Record<string, Point> = {}
  for (const id of ids) {
    const point = positions.value[id]
    if (point) origins[id] = { x: point.x, y: point.y }
  }
  frameDrag = {
    nodeId: node.id,
    pointerId: event.pointerId,
    startClient: { x: event.clientX, y: event.clientY },
    originOffsetX: rect.offsetX,
    originOffsetY: rect.offsetY,
    startW: rect.w,
    startH: rect.h,
    origins,
    moved: false,
  }
  draggingFrameId.value = node.id
  window.addEventListener('pointermove', onFrameDragMove)
  window.addEventListener('pointerup', onFrameDragUp)
  window.addEventListener('pointercancel', onFrameDragUp)
}

function onFrameDragMove(event: PointerEvent) {
  if (!frameDrag || event.pointerId !== frameDrag.pointerId) return
  if (event.buttons === 0) {
    onFrameDragUp(event)
    return
  }
  const clientDx = event.clientX - frameDrag.startClient.x
  const clientDy = event.clientY - frameDrag.startClient.y
  if (!frameDrag.moved && Math.hypot(clientDx, clientDy) < DRAG_THRESHOLD) return
  frameDrag.moved = true
  const node = graph.value.nodes.find((item) => item.id === frameDrag?.nodeId)
  if (!node || !isContainerNode(node)) return
  const def = FRAME_DEFAULTS[node.type] || FRAME_DEFAULTS.loop
  const pos = positions.value[node.id] || { x: 0, y: 0 }
  const dx = clientDx / zoom.value
  const dy = clientDy / zoom.value
  const minOffsetY = 8 - def.gap
  const nextOffsetX = frameDrag.originOffsetX + dx
  const nextOffsetY = Math.max(minOffsetY, frameDrag.originOffsetY + dy)
  const appliedDy = nextOffsetY - frameDrag.originOffsetY
  const nextPositions = { ...positions.value }
  for (const [id, origin] of Object.entries(frameDrag.origins)) {
    nextPositions[id] = { x: origin.x + dx, y: origin.y + appliedDy }
  }
  positions.value = nextPositions
  frameSizes.value = {
    ...frameSizes.value,
    [frameDrag.nodeId]: {
      ...(frameSizes.value[frameDrag.nodeId] || {}),
      w: frameDrag.startW,
      h: frameDrag.startH,
      offsetX: Math.round(nextOffsetX),
      offsetY: Math.round(nextOffsetY),
    },
  }
}

function onFrameDragUp(event?: PointerEvent) {
  if (event && frameDrag && event.pointerId !== frameDrag.pointerId) return
  const drag = frameDrag
  frameDrag = null
  draggingFrameId.value = ''
  window.removeEventListener('pointermove', onFrameDragMove)
  window.removeEventListener('pointerup', onFrameDragUp)
  window.removeEventListener('pointercancel', onFrameDragUp)
  if (drag?.moved) {
    savePositions()
    saveFrameSizes()
    pushHistory()
  }
}

function openContainerAdd(node: DagNode, event?: Event) {
  if (event) {
    openPaletteFromEvent(event, { containerId: node.id })
    return
  }
  containerAddForId.value = node.id
  paletteConnectSource.value = null
  paletteAnchorRect.value = null
  paletteOpen.value = true
}

function selectEdge(edge: DagEdge) {
  selectedFrameId.value = ''
  selectedEdge.value = edge
  selectedId.value = ''
  selectedNodeIds.value = []
  lineAddMenuEdge.value = null
}

function clearSelection() {
  selectedFrameId.value = ''
  selectedId.value = ''
  selectedNodeIds.value = []
  selectedEdge.value = null
}

function removeSelectedEdge() {
  if (!selectedEdge.value) return
  const index = graph.value.edges.indexOf(selectedEdge.value)
  if (index >= 0) removeEdge(index)
}

const edgeMarkers = [
  { id: 'dag-arrow-default', color: '#4d53e8' },
  { id: 'dag-arrow-true', color: '#0f9964' },
  { id: 'dag-arrow-false', color: '#d9860a' },
]

function outputPorts(node: DagNode): Array<{ key: PortKey; top: string; label: string }> {
  if (node.type === 'condition') {
    return [
      { key: 'true', top: '35%', label: t('dagWorkflows.portTrue') },
      { key: 'false', top: '72%', label: t('dagWorkflows.portFalse') },
    ]
  }
  return [{ key: 'default', top: '50%', label: t('dagWorkflows.portDefault') }]
}

function nodeSummary(node: DagNode): string {
  const config = node.config || {}
  if (node.type === 'start' || node.type === 'input') return t('dagWorkflows.nodeSummaryInputs', { count: (config.inputs || []).length })
  if (node.type === 'end' || node.type === 'output') return t('dagWorkflows.nodeSummaryOutputs', { count: (config.outputs || []).length })
  if (node.type === 'llm') {
    const model = config.modelInstanceId || t('dagWorkflows.defaultModel')
    return config.outputKey ? `${config.outputKey} · ${model}` : model
  }
  if (node.type === 'tool' || node.type === 'knowledge') return config.capabilityRef || t('dagWorkflows.nodeUnset')
  if (node.type === 'subworkflow') return config.workflow || t('dagWorkflows.nodeUnset')
  if (node.type === 'code') return config.language || t('dagWorkflows.nodeUnset')
  if (node.type === 'condition') return `${config.left || '—'} ${config.operator || ''} ${config.right || ''}`.trim()
  if (node.type === 'variable') return config.name || t('dagWorkflows.nodeUnset')
  if (node.type === 'setvariable') return config.assignments?.[0]?.name || nodeTypeLabel(node.type)
  if (node.type === 'http') return `${config.method || 'GET'} ${config.url || ''}`.trim()
  if (node.type === 'database') return config.collection || t('dagWorkflows.nodeUnset')
  if (node.type === 'text') return String(config.text || '').slice(0, 24) || nodeTypeLabel(node.type)
  if (node.type === 'json') return config.mode ? String(config.mode) : nodeTypeLabel(node.type)
  if (node.type === 'question') return String(config.question || '').slice(0, 24) || nodeTypeLabel(node.type)
  if (node.type === 'parallel' || node.type === 'intent' || node.type === 'loop' || node.type === 'batch' || node.type === 'break' || node.type === 'continue') {
    return nodeTypeLabel(node.type)
  }
  return node.id
}

function nodeStyle(node: DagNode) {
  const pos = positions.value[node.id] || { x: 80, y: 80 }
  return { transform: `translate3d(${pos.x}px, ${pos.y}px, 0)` }
}

const stageWidth = computed(() => {
  const widths = [1800, ...Object.values(positions.value).map((pos) => pos.x + NODE_WIDTH + 500)]
  for (const frame of containerFrames.value) widths.push(frame.x + frame.w + 300)
  return Math.max(...widths)
})
const stageHeight = computed(() => {
  const heights = [1200, ...Object.values(positions.value).map((pos) => pos.y + NODE_HEIGHT + 400)]
  for (const frame of containerFrames.value) heights.push(frame.y + frame.h + 300)
  return Math.max(...heights)
})
const stageStyle = computed(() => ({
  width: `${stageWidth.value}px`,
  height: `${stageHeight.value}px`,
  transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom.value})`,
}))
const viewportStyle = computed(() => {
  const size = 14 * zoom.value
  return {
    backgroundSize: `${size}px ${size}px`,
    backgroundPosition: `${pan.x}px ${pan.y}px`,
  }
})
const selectionBoxStyle = computed(() => {
  const state = marquee.value
  if (!state || !state.moved) return null
  const left = Math.min(state.start.x, state.current.x)
  const top = Math.min(state.start.y, state.current.y)
  return {
    left: `${left}px`,
    top: `${top}px`,
    width: `${Math.abs(state.current.x - state.start.x)}px`,
    height: `${Math.abs(state.current.y - state.start.y)}px`,
  }
})
const zoomPercent = computed(() => Math.round(zoom.value * 100))
const zoomMenuOptions = computed(() => [
  { label: '50%', key: '50' },
  { label: '75%', key: '75' },
  { label: '100%', key: '100' },
  { label: '125%', key: '125' },
  { label: '150%', key: '150' },
  { label: '200%', key: '200' },
  { type: 'divider' as const, key: 'zoom-divider' },
  { label: t('dagWorkflows.fitView'), key: 'fit' },
])

function onZoomMenuSelect(key: string | number) {
  if (key === 'fit') {
    fitView()
    return
  }
  const percent = Number(key)
  const el = viewportRef.value
  if (!percent || !el) return
  applyZoom(percent / 100, el.clientWidth / 2, el.clientHeight / 2)
}

const minimapView = computed(() => {
  const values = graph.value.nodes
    .map((node) => positions.value[node.id])
    .filter((pos): pos is Point => Boolean(pos))
  if (!values.length) {
    return {
      scale: 1,
      minX: 0,
      minY: 0,
      offsetX: 0,
      offsetY: 0,
      nodes: [] as Array<{ id: string; x: number; y: number; w: number; h: number; cls: string }>,
      edges: [] as Array<{ path: string; port: string }>,
      viewport: { x: 0, y: 0, w: 0, h: 0 },
    }
  }
  const pad = 36
  const frames = containerFrames.value
  const minX = Math.min(...values.map((pos) => pos.x), ...frames.map((frame) => frame.x)) - pad
  const minY = Math.min(...values.map((pos) => pos.y), ...frames.map((frame) => frame.y)) - pad
  const maxX = Math.max(...values.map((pos) => pos.x + NODE_WIDTH), ...frames.map((frame) => frame.x + frame.w)) + pad
  const maxY = Math.max(...values.map((pos) => pos.y + NODE_HEIGHT), ...frames.map((frame) => frame.y + frame.h)) + pad
  const spanX = Math.max(1, maxX - minX)
  const spanY = Math.max(1, maxY - minY)
  const scale = Math.min(MINIMAP_WIDTH / spanX, MINIMAP_HEIGHT / spanY)
  const offsetX = (MINIMAP_WIDTH - spanX * scale) / 2
  const offsetY = (MINIMAP_HEIGHT - spanY * scale) / 2
  const map = (point: Point): Point => ({
    x: (point.x - minX) * scale + offsetX,
    y: (point.y - minY) * scale + offsetY,
  })

  const nodes: Array<{ id: string; x: number; y: number; w: number; h: number; cls: string }> = []
  for (const frame of frames) {
    const point = map({ x: frame.x, y: frame.y })
    nodes.push({
      id: `frame-${frame.node.id}`,
      x: point.x,
      y: point.y,
      w: frame.w * scale,
      h: frame.h * scale,
      cls: 'mm-frame',
    })
  }
  for (const node of graph.value.nodes) {
    const pos = positions.value[node.id]
    if (!pos) continue
    const point = map(pos)
    nodes.push({
      id: node.id,
      x: point.x,
      y: point.y,
      w: NODE_WIDTH * scale,
      h: NODE_HEIGHT * scale,
      cls: `mm-${node.type}`,
    })
  }

  const edges: Array<{ path: string; port: string }> = []
  for (const edge of graph.value.edges) {
    const from = edgeSourcePoint(edge)
    const to = inputPoint(edge.target)
    if (!from || !to) continue
    edges.push({ path: bezierPath(map(from), map(to)), port: edge.sourcePort })
  }

  const viewW = viewportWidth.value || 0
  const viewH = viewportHeight.value || 0
  const viewport = {
    x: (-pan.x / zoom.value - minX) * scale + offsetX,
    y: (-pan.y / zoom.value - minY) * scale + offsetY,
    w: (viewW / zoom.value) * scale,
    h: (viewH / zoom.value) * scale,
  }

  return { scale, minX, minY, offsetX, offsetY, nodes, edges, viewport }
})

function centerPanFromMinimap(event: PointerEvent): void {
  if (!minimapDrag) return
  const rect = minimapDrag.element.getBoundingClientRect()
  if (!rect.width || !rect.height) return
  const mx = ((event.clientX - rect.left) / rect.width) * MINIMAP_WIDTH
  const my = ((event.clientY - rect.top) / rect.height) * MINIMAP_HEIGHT
  const view = minimapView.value
  const stageX = (mx - view.offsetX) / view.scale + view.minX
  const stageY = (my - view.offsetY) / view.scale + view.minY
  pan.x = viewportWidth.value / 2 - stageX * zoom.value
  pan.y = viewportHeight.value / 2 - stageY * zoom.value
}

function onMinimapPointerDown(event: PointerEvent) {
  if (event.button !== 0) return
  const element = event.currentTarget as SVGElement | null
  if (!element) return
  event.preventDefault()
  event.stopPropagation()
  minimapDrag = { pointerId: event.pointerId, element }
  try {
    element.setPointerCapture(event.pointerId)
  } catch {
    /* pointer capture is a progressive enhancement */
  }
  centerPanFromMinimap(event)
  window.addEventListener('pointermove', onMinimapMove)
  window.addEventListener('pointerup', onMinimapUp)
  window.addEventListener('pointercancel', onMinimapUp)
}

function onMinimapMove(event: PointerEvent) {
  if (!minimapDrag || event.pointerId !== minimapDrag.pointerId) return
  if (event.buttons === 0) {
    onMinimapUp(event)
    return
  }
  centerPanFromMinimap(event)
}

function onMinimapUp(event?: PointerEvent) {
  if (event && minimapDrag && event.pointerId !== minimapDrag.pointerId) return
  minimapDrag = null
  window.removeEventListener('pointermove', onMinimapMove)
  window.removeEventListener('pointerup', onMinimapUp)
  window.removeEventListener('pointercancel', onMinimapUp)
}

function computeAutoLayout(): Record<string, Point> {
  const nodes = graph.value.nodes
  if (!nodes.length) return {}
  const indegree = new Map<string, number>(nodes.map((node) => [node.id, 0]))
  const outgoing = new Map<string, string[]>(nodes.map((node) => [node.id, []]))
  for (const edge of graph.value.edges) {
    if (!indegree.has(edge.source) || !indegree.has(edge.target)) continue
    indegree.set(edge.target, (indegree.get(edge.target) || 0) + 1)
    outgoing.get(edge.source)?.push(edge.target)
  }
  const levels = new Map<string, number>()
  const queue = nodes.filter((node) => (indegree.get(node.id) || 0) === 0).map((node) => node.id)
  for (const id of queue) levels.set(id, 0)
  while (queue.length) {
    const id = queue.shift() as string
    for (const target of outgoing.get(id) || []) {
      levels.set(target, Math.max(levels.get(target) || 0, (levels.get(id) || 0) + 1))
      indegree.set(target, (indegree.get(target) || 0) - 1)
      if ((indegree.get(target) || 0) === 0) queue.push(target)
    }
  }
  const groups = new Map<number, string[]>()
  for (const node of nodes) {
    const level = levels.get(node.id) || 0
    if (!groups.has(level)) groups.set(level, [])
    groups.get(level)?.push(node.id)
  }
  const result: Record<string, Point> = {}
  for (const [level, ids] of [...groups.entries()].sort((a, b) => a[0] - b[0])) {
    ids.forEach((id, index) => {
      result[id] = { x: 80 + level * COLUMN_WIDTH, y: 80 + index * ROW_HEIGHT }
    })
  }
  return result
}

function ensurePositions() {
  const auto = computeAutoLayout()
  const merged: Record<string, Point> = {}
  for (const node of graph.value.nodes) {
    merged[node.id] = positions.value[node.id] || auto[node.id] || { x: 80, y: 80 }
  }
  positions.value = merged
}

function positionKey(id: string): string {
  return `utech:dagflow:positions:${id}`
}

function loadSavedPositions(id: string): Record<string, Point> {
  try {
    const raw = window.localStorage.getItem(positionKey(id))
    if (!raw) return {}
    const parsed = JSON.parse(raw)
    if (!parsed || typeof parsed !== 'object') return {}
    const result: Record<string, Point> = {}
    for (const [nodeId, value] of Object.entries(parsed as Record<string, any>)) {
      if (value && typeof value === 'object' && Number.isFinite(value.x) && Number.isFinite(value.y)) {
        result[nodeId] = { x: Number(value.x), y: Number(value.y) }
      }
    }
    return result
  } catch {
    return {}
  }
}

function savePositions() {
  if (!workflow.value) return
  try {
    window.localStorage.setItem(positionKey(workflow.value.id), JSON.stringify(positions.value))
  } catch {
    /* layout persistence is best effort */
  }
}

function freePosition(x: number, y: number): Point {
  const candidate = { x, y }
  let guard = 0
  while (guard < 60 && Object.values(positions.value).some((pos) => (
    Math.abs(pos.x - candidate.x) < NODE_WIDTH && Math.abs(pos.y - candidate.y) < NODE_HEIGHT
  ))) {
    candidate.y += ROW_HEIGHT
    guard += 1
  }
  return candidate
}

const NODE_PLACEMENT_GAP = 24

function visibleStageRect(marginClient = 24) {
  const el = viewportRef.value
  if (!el) {
    return { left: 0, top: 0, right: 1800, bottom: 1200, width: 1800, height: 1200, centerX: 900, centerY: 600 }
  }
  const margin = Math.max(4, marginClient) / zoom.value
  const left = -pan.x / zoom.value + margin
  const top = -pan.y / zoom.value + margin
  const right = (el.clientWidth - pan.x) / zoom.value - margin
  const bottom = (el.clientHeight - pan.y) / zoom.value - margin
  return {
    left,
    top,
    right,
    bottom,
    width: Math.max(0, right - left),
    height: Math.max(0, bottom - top),
    centerX: (left + right) / 2,
    centerY: (top + bottom) / 2,
  }
}

function isPositionFree(x: number, y: number): boolean {
  return !Object.values(positions.value).some((pos) => (
    Math.abs(pos.x - x) < NODE_WIDTH && Math.abs(pos.y - y) < NODE_HEIGHT
  ))
}

function isPositionVisible(x: number, y: number, marginClient = 8): boolean {
  const view = visibleStageRect(marginClient)
  return x >= view.left && y >= view.top && x + NODE_WIDTH <= view.right && y + NODE_HEIGHT <= view.bottom
}

function findGridFreePosition(bounds: { left: number; top: number; right: number; bottom: number }): Point | null {
  const width = bounds.right - bounds.left
  const height = bounds.bottom - bounds.top
  if (width < NODE_WIDTH || height < NODE_HEIGHT) return null
  const cols = Math.max(1, Math.floor((width + NODE_PLACEMENT_GAP) / (NODE_WIDTH + NODE_PLACEMENT_GAP)))
  const rows = Math.max(1, Math.floor((height + NODE_PLACEMENT_GAP) / (NODE_HEIGHT + NODE_PLACEMENT_GAP)))
  const totalWidth = cols * NODE_WIDTH + (cols - 1) * NODE_PLACEMENT_GAP
  const totalHeight = rows * NODE_HEIGHT + (rows - 1) * NODE_PLACEMENT_GAP
  const originX = bounds.left + Math.max(0, (width - totalWidth) / 2)
  const originY = bounds.top + Math.max(0, (height - totalHeight) / 2)
  const centerX = bounds.left + width / 2
  const centerY = bounds.top + height / 2
  const cells: Array<{ x: number; y: number; distance: number }> = []
  for (let row = 0; row < rows; row += 1) {
    for (let col = 0; col < cols; col += 1) {
      const x = originX + col * (NODE_WIDTH + NODE_PLACEMENT_GAP)
      const y = originY + row * (NODE_HEIGHT + NODE_PLACEMENT_GAP)
      cells.push({
        x,
        y,
        distance: Math.hypot(x + NODE_WIDTH / 2 - centerX, y + NODE_HEIGHT / 2 - centerY),
      })
    }
  }
  cells.sort((a, b) => a.distance - b.distance)
  const free = cells.find((cell) => isPositionFree(cell.x, cell.y))
  return free ? { x: free.x, y: free.y } : null
}

function findVisibleFreePosition(): Point {
  const view = visibleStageRect(28)
  const found = findGridFreePosition(view)
  if (found) return found
  return freePosition(view.centerX - NODE_WIDTH / 2, view.centerY - NODE_HEIGHT / 2)
}

function findVisibleContainerPosition(containerId: string): Point | null {
  const rect = frameRectById(containerId)
  if (!rect) return null
  const view = visibleStageRect(24)
  const bounds = {
    left: Math.max(view.left, rect.x + 20),
    top: Math.max(view.top, rect.y + FRAME_HEADER_HEIGHT + 12),
    right: Math.min(view.right, rect.x + rect.w - 20),
    bottom: Math.min(view.bottom, rect.y + rect.h - 12),
  }
  return findGridFreePosition(bounds)
}

function outputPoint(nodeId: string, port: PortKey): Point | null {
  const pos = positions.value[nodeId]
  if (!pos) return null
  const ratio = port === 'true' ? 0.35 : port === 'false' ? 0.72 : 0.5
  return { x: pos.x + NODE_WIDTH, y: pos.y + NODE_HEIGHT * ratio }
}

function inputPoint(nodeId: string): Point | null {
  const pos = positions.value[nodeId]
  if (!pos) return null
  return { x: pos.x, y: pos.y + NODE_HEIGHT / 2 }
}

/**
 * Edges from a loop/batch container into its own child nodes start at the body
 * frame's left "start point" dot instead of the container card's output port.
 */
function edgeSourcePoint(edge: DagEdge): Point | null {
  const sourceNode = graph.value.nodes.find((node) => node.id === edge.source)
  if (sourceNode && isContainerNode(sourceNode)) {
    const targetNode = graph.value.nodes.find((node) => node.id === edge.target)
    if (targetNode?.config?.parentId === sourceNode.id) {
      const start = frameBodyPortPoint(sourceNode.id, 'start')
      if (start) return start
    }
  }
  return outputPoint(edge.source, edge.sourcePort)
}

function bezierPath(from: Point, to: Point): string {
  const dx = Math.max(60, Math.abs(to.x - from.x) * 0.5)
  return `M ${from.x} ${from.y} C ${from.x + dx} ${from.y}, ${to.x - dx} ${to.y}, ${to.x} ${to.y}`
}

function edgePath(edge: DagEdge): string {
  const from = edgeSourcePoint(edge)
  const to = inputPoint(edge.target)
  if (!from || !to) return ''
  return bezierPath(from, to)
}

function edgeLabel(edge: DagEdge): Point {
  const from = edgeSourcePoint(edge)
  const to = inputPoint(edge.target)
  if (!from || !to) return { x: 0, y: 0 }
  return { x: (from.x + to.x) / 2, y: (from.y + to.y) / 2 }
}

type EdgeEnd = 'source' | 'target'

function edgeHandles(edge: DagEdge): Array<{ end: EdgeEnd; x: number; y: number }> {
  const from = edgeSourcePoint(edge)
  const to = inputPoint(edge.target)
  const handles: Array<{ end: EdgeEnd; x: number; y: number }> = []
  // Keep the source grip clear of the node's edge (+ button sits up to 26px out).
  if (from) handles.push({ end: 'source', x: from.x + 34, y: from.y })
  if (to) handles.push({ end: 'target', x: to.x - 12, y: to.y })
  return handles
}

function connectionSourcePoint(sourceId: string, sourcePort: PortKey, bodyStartId?: string): Point | null {
  if (bodyStartId) return frameBodyPortPoint(bodyStartId, 'start')
  return outputPoint(sourceId, sourcePort)
}

const tempEdgePath = computed(() => {
  const state = connecting.value
  if (!state) return ''
  if (state.reverseTargetId) {
    const to = inputPoint(state.reverseTargetId)
    if (!to) return ''
    let from = connectPointer.value
    if (connectTargetId.value) {
      const targetPos = positions.value[connectTargetId.value]
      if (targetPos) {
        const ratio = state.sourcePort === 'true' ? 0.35 : state.sourcePort === 'false' ? 0.72 : 0.5
        from = { x: targetPos.x + NODE_WIDTH, y: targetPos.y + NODE_HEIGHT * ratio }
      }
    }
    return bezierPath(from, to)
  }
  const from = connectionSourcePoint(state.sourceId, state.sourcePort, state.bodyStartId)
  if (!from) return ''
  let to = connectPointer.value
  if (connectTargetId.value) {
    const targetPos = positions.value[connectTargetId.value]
    if (targetPos) to = { x: targetPos.x, y: targetPos.y + NODE_HEIGHT / 2 }
  }
  return bezierPath(from, to)
})

const pendingEdgePath = computed(() => {
  const pending = pendingConnection.value
  if (!pending) return ''
  const from = connectionSourcePoint(pending.sourceId, pending.sourcePort, pending.bodyStartId)
  if (!from) return ''
  return bezierPath(from, pending.point)
})

function edgeKey(edge: DagEdge, index: number): string {
  return `${edge.source}|${edge.target}|${edge.sourcePort}|${index}`
}

const lineInsertOptions = computed(() => addNodeOptions.value.filter((option) => option.key !== 'end'))
const connectAddOptions = computed(() => addNodeOptions.value.filter((option) => option.key !== 'start'))

function showLineAdd(edge: DagEdge, index: number): boolean {
  return hoveredEdge.value === edgeKey(edge, index) && selectedEdge.value !== edge && edgeDragIndex.value < 0
}

function lineDeleteOffset(edge: DagEdge, index: number): number {
  return showLineAdd(edge, index) ? 31 : 16
}

const lineAddMenuStyle = computed(() => {
  const edge = lineAddMenuEdge.value
  if (!edge || !graph.value.edges.includes(edge)) return null
  const mid = edgeLabel(edge)
  return {
    left: `${mid.x * zoom.value + pan.x}px`,
    top: `${mid.y * zoom.value + pan.y + 22}px`,
  }
})

function openLineAddMenu(edge: DagEdge): void {
  connectAddMenu.value = null
  lineAddMenuEdge.value = edge
}

const connectAddMenuStyle = computed(() => {
  const menu = connectAddMenu.value
  if (!menu) return null
  return {
    left: `${menu.x * zoom.value + pan.x}px`,
    top: `${menu.y * zoom.value + pan.y + 16}px`,
  }
})

function openConnectAddMenu(sourceId: string, sourcePort: PortKey, clientX: number, clientY: number): void {
  const point = stagePoint(clientX, clientY)
  lineAddMenuEdge.value = null
  connectAddMenu.value = { sourceId, sourcePort, x: point.x, y: point.y }
}

function insertNodeOnConnect(type: DagNodeType): void {
  const menu = connectAddMenu.value
  if (!menu) return
  connectAddMenu.value = null
  if (!graph.value.nodes.some((node) => node.id === menu.sourceId)) return
  addNode(type, menu.sourceId, menu.sourcePort, { x: menu.x, y: menu.y })
  pushHistory()
}

function insertNodeOnLine(type: DagNodeType): void {
  const edge = lineAddMenuEdge.value
  const index = edge ? graph.value.edges.indexOf(edge) : -1
  if (!edge || index < 0) {
    lineAddMenuEdge.value = null
    return
  }
  const mid = edgeLabel(edge)
  const sourceId = edge.source
  const sourcePort = edge.sourcePort
  const targetId = edge.target
  const sourcePos = positions.value[sourceId]
  const targetPos = positions.value[targetId]
  let position: Point
  if (sourcePos && targetPos && targetPos.x >= sourcePos.x + NODE_WIDTH) {
    // Make room for the new card in the column gap and shift the downstream
    // subtree, so the inserted node sits on the line instead of covering the
    // source or target.
    const gap = targetPos.x - (sourcePos.x + NODE_WIDTH)
    const needed = NODE_WIDTH + 160
    if (gap < needed) {
      const shift = needed - gap
      const subtree = collectDescendants(targetId)
      const next = { ...positions.value }
      for (const id of subtree) {
        const point = next[id]
        if (point) next[id] = { x: point.x + shift, y: point.y }
      }
      positions.value = next
    }
    position = { x: sourcePos.x + NODE_WIDTH + 80, y: mid.y - NODE_HEIGHT / 2 }
  } else {
    position = freePosition(mid.x - NODE_WIDTH / 2, mid.y - NODE_HEIGHT / 2)
  }
  graph.value.edges.splice(index, 1)
  const id = uniqueNodeId(type)
  const newConfig = defaultNodeConfig(type)
  const sourceNode = graph.value.nodes.find((node) => node.id === sourceId)
  const targetNode = graph.value.nodes.find((node) => node.id === targetId)
  const inheritedParent = String(
    sourceNode?.config?.parentId
    || targetNode?.config?.parentId
    || activeContainerIdForSelection()
    || '',
  )
  if (inheritedParent && isContainerNode(graph.value.nodes.find((node) => node.id === inheritedParent))) {
    newConfig.parentId = inheritedParent
  }
  graph.value.nodes.push({ id, type, title: nodeTypeLabel(type), config: newConfig })
  positions.value = { ...positions.value, [id]: position }
  graph.value.edges.push({ source: sourceId, target: id, sourcePort })
  graph.value.edges.push({ source: id, target: targetId, sourcePort: type === 'condition' ? 'true' : 'default' })
  lineAddMenuEdge.value = null
  selectOnlyNode(id)
  panelTab.value = 'config'
  panelOpen.value = true
  savePositions()
  pushHistory()
}

function hasIncoming(nodeId: string): boolean {
  return graph.value.edges.some((edge) => edge.target === nodeId)
}

function hasOutgoing(nodeId: string, port: PortKey): boolean {
  return graph.value.edges.some((edge) => (
    edge.source === nodeId && (edge.sourcePort || 'default') === port
  ))
}

function stagePoint(clientX: number, clientY: number): Point {
  const el = viewportRef.value
  if (!el) return { x: 0, y: 0 }
  const rect = el.getBoundingClientRect()
  return {
    x: (clientX - rect.left - pan.x) / zoom.value,
    y: (clientY - rect.top - pan.y) / zoom.value,
  }
}

function setPointerCaptureSafe(event: PointerEvent): void {
  const element = event.currentTarget as Element | null
  try {
    element?.setPointerCapture(event.pointerId)
  } catch {
    /* pointer capture is a progressive enhancement */
  }
}

function pointInViewport(clientX: number, clientY: number): boolean {
  const el = viewportRef.value
  if (!el) return false
  const rect = el.getBoundingClientRect()
  return clientX >= rect.left && clientX <= rect.right && clientY >= rect.top && clientY <= rect.bottom
}

function autoPanSpeed(distance: number): number {
  return Math.min(AUTOPAN_SPEED, 3 + distance * 0.35)
}

function stopAutoPan(): void {
  if (autoPanFrame !== undefined) window.cancelAnimationFrame(autoPanFrame)
  autoPanFrame = undefined
  lastClientPoint = null
}

function requestAutoPan(): void {
  if (autoPanFrame !== undefined) return
  autoPanFrame = window.requestAnimationFrame(runAutoPan)
}

function runAutoPan(): void {
  autoPanFrame = undefined
  const el = viewportRef.value
  const point = lastClientPoint
  if (!el || !point || (!nodeDrag && !connecting.value && !marquee.value)) return
  if (!pointInViewport(point.x, point.y)) return
  const rect = el.getBoundingClientRect()
  const margin = Math.min(AUTOPAN_MARGIN, rect.width / 3, rect.height / 3)
  let dx = 0
  let dy = 0
  if (point.x < rect.left + margin) dx = -autoPanSpeed(rect.left + margin - point.x)
  else if (point.x > rect.right - margin) dx = autoPanSpeed(point.x - (rect.right - margin))
  if (point.y < rect.top + margin) dy = -autoPanSpeed(rect.top + margin - point.y)
  else if (point.y > rect.bottom - margin) dy = autoPanSpeed(point.y - (rect.bottom - margin))
  if (!dx && !dy) return
  pan.x += dx
  pan.y += dy
  if (nodeDrag) updateNodeDragPosition(point.x, point.y)
  if (marquee.value) updateMarqueeFromClient(point.x, point.y)
  if (connecting.value) {
    connectPointer.value = stagePoint(point.x, point.y)
    updateConnectTarget(point.x, point.y)
  }
  autoPanFrame = window.requestAnimationFrame(runAutoPan)
}

function onCanvasPointerMove(event: PointerEvent) {
  hoverClient = { x: event.clientX, y: event.clientY }
}

function startPanning(event: PointerEvent, deselectOnClick = false): void {
  panDrag = {
    pointerId: event.pointerId,
    startX: event.clientX,
    startY: event.clientY,
    originX: pan.x,
    originY: pan.y,
    moved: false,
    deselectOnClick,
  }
  panning.value = true
  window.addEventListener('pointermove', onPanMove)
  window.addEventListener('pointerup', onPanUp)
  window.addEventListener('pointercancel', onPanUp)
}

function beginMarquee(event: PointerEvent): void {
  const start = stagePoint(event.clientX, event.clientY)
  const additive = event.shiftKey || event.metaKey || event.ctrlKey
  marquee.value = {
    pointerId: event.pointerId,
    start,
    current: start,
    startClient: { x: event.clientX, y: event.clientY },
    additive,
    base: [...selectedNodeIds.value],
    moved: false,
  }
  if (!additive) clearSelection()
  window.addEventListener('pointermove', onMarqueeMove)
  window.addEventListener('pointerup', onMarqueeUp)
  window.addEventListener('pointercancel', onMarqueeUp)
}

function updateMarqueeSelection(): void {
  const state = marquee.value
  if (!state) return
  const left = Math.min(state.start.x, state.current.x)
  const right = Math.max(state.start.x, state.current.x)
  const top = Math.min(state.start.y, state.current.y)
  const bottom = Math.max(state.start.y, state.current.y)
  const hits = graph.value.nodes
    .filter((node) => {
      const pos = positions.value[node.id]
      if (!pos) return false
      return pos.x < right && pos.x + NODE_WIDTH > left && pos.y < bottom && pos.y + NODE_HEIGHT > top
    })
    .map((node) => node.id)
  const ids = state.additive ? [...new Set([...state.base, ...hits])] : hits
  selectedNodeIds.value = ids
  selectedEdge.value = null
  selectedId.value = ids.length === 1 ? ids[0] : ''
}

function updateMarqueeFromClient(clientX: number, clientY: number): void {
  const state = marquee.value
  if (!state) return
  state.current = stagePoint(clientX, clientY)
  updateMarqueeSelection()
}

function onMarqueeMove(event: PointerEvent) {
  const state = marquee.value
  if (!state || event.pointerId !== state.pointerId) return
  if (event.buttons === 0) {
    onMarqueeUp(event)
    return
  }
  if (!state.moved) {
    const distance = Math.hypot(event.clientX - state.startClient.x, event.clientY - state.startClient.y)
    if (distance < DRAG_THRESHOLD) return
    state.moved = true
  }
  lastClientPoint = { x: event.clientX, y: event.clientY }
  updateMarqueeFromClient(event.clientX, event.clientY)
  requestAutoPan()
}

function onMarqueeUp(event?: PointerEvent) {
  const state = marquee.value
  if (event && state && event.pointerId !== state.pointerId) return
  marquee.value = null
  window.removeEventListener('pointermove', onMarqueeMove)
  window.removeEventListener('pointerup', onMarqueeUp)
  window.removeEventListener('pointercancel', onMarqueeUp)
  if (!nodeDrag && !connecting.value) stopAutoPan()
  if (state?.moved) {
    if (selectedNodeIds.value.length && panelOpen.value) panelTab.value = 'config'
    return
  }
  if (!state?.additive) clearSelection()
}

function onViewportPointerDown(event: PointerEvent) {
  if (event.button !== 0 && event.button !== 1) return
  const target = event.target as Element | null
  if (target?.closest('.node-card, .canvas-toolbar, .minimap, .side-panel, .edge-delete, .edge-add, .edge-group, .node-palette, .line-add-menu')) return
  if (lineAddMenuEdge.value) lineAddMenuEdge.value = null
  if (connectAddMenu.value) connectAddMenu.value = null
  if (stickyConnect.value) {
    cancelStickyConnect()
    return
  }
  if (paletteOpen.value) paletteOpen.value = false
  event.preventDefault()
  setPointerCaptureSafe(event)
  // Panning is the default for dragging empty canvas (matches Coze / React Flow).
  // Hold a modifier key to draw a selection box instead.
  const forcePan = event.button === 1 || spacePressed.value || panMode.value
  const wantsMarquee = event.button === 0 && !forcePan && (event.shiftKey || event.metaKey || event.ctrlKey)
  if (wantsMarquee) {
    beginMarquee(event)
    return
  }
  startPanning(event, event.button === 0 && !forcePan)
}

function onPanMove(event: PointerEvent) {
  if (!panDrag || event.pointerId !== panDrag.pointerId) return
  if (event.buttons === 0) {
    onPanUp(event)
    return
  }
  const dx = event.clientX - panDrag.startX
  const dy = event.clientY - panDrag.startY
  if (Math.abs(dx) + Math.abs(dy) > 4) panDrag.moved = true
  pan.x = panDrag.originX + dx
  pan.y = panDrag.originY + dy
}

function onPanUp(event?: PointerEvent) {
  if (event && panDrag && event.pointerId !== panDrag.pointerId) return
  const wasClick = Boolean(panDrag && panDrag.deselectOnClick && !panDrag.moved)
  panDrag = null
  panning.value = false
  window.removeEventListener('pointermove', onPanMove)
  window.removeEventListener('pointerup', onPanUp)
  window.removeEventListener('pointercancel', onPanUp)
  if (wasClick) clearSelection()
}

const SNAP_DISTANCE = 6

function snapPosition(pos: Point, movingIds: string[]): { dx: number; dy: number; guides: SnapGuides } {
  const moving = new Set(movingIds)
  const targets = graph.value.nodes
    .filter((node) => !moving.has(node.id))
    .map((node) => positions.value[node.id])
    .filter((item): item is Point => Boolean(item))
  const guides: SnapGuides = { vertical: [], horizontal: [] }
  if (!targets.length) return { dx: 0, dy: 0, guides }
  const threshold = SNAP_DISTANCE / zoom.value
  let bestX = Infinity
  let dx = 0
  let bestY = Infinity
  let dy = 0
  const xEdges = [pos.x, pos.x + NODE_WIDTH / 2, pos.x + NODE_WIDTH]
  const yEdges = [pos.y, pos.y + NODE_HEIGHT / 2, pos.y + NODE_HEIGHT]
  for (const target of targets) {
    const targetXs = [target.x, target.x + NODE_WIDTH / 2, target.x + NODE_WIDTH]
    const targetYs = [target.y, target.y + NODE_HEIGHT / 2, target.y + NODE_HEIGHT]
    for (const edge of xEdges) {
      for (const targetEdge of targetXs) {
        const distance = Math.abs(targetEdge - edge)
        if (distance <= threshold && distance < bestX) {
          bestX = distance
          dx = targetEdge - edge
          guides.vertical = [targetEdge]
        }
      }
    }
    for (const edge of yEdges) {
      for (const targetEdge of targetYs) {
        const distance = Math.abs(targetEdge - edge)
        if (distance <= threshold && distance < bestY) {
          bestY = distance
          dy = targetEdge - edge
          guides.horizontal = [targetEdge]
        }
      }
    }
  }
  return { dx: Number.isFinite(bestX) ? dx : 0, dy: Number.isFinite(bestY) ? dy : 0, guides }
}

function updateNodeDragPosition(clientX: number, clientY: number): void {
  if (!nodeDrag) return
  const stage = stagePoint(clientX, clientY)
  const rawDx = stage.x - nodeDrag.originStage.x
  const rawDy = stage.y - nodeDrag.originStage.y
  const snap = snapPosition({ x: nodeDrag.origin.x + rawDx, y: nodeDrag.origin.y + rawDy }, nodeDrag.ids)
  const dx = rawDx + snap.dx
  const dy = rawDy + snap.dy
  const next = { ...positions.value }
  for (const id of nodeDrag.ids) {
    const origin = nodeDrag.origins[id]
    if (origin) next[id] = { x: origin.x + dx, y: origin.y + dy }
  }
  positions.value = next
  snapGuides.value = snap.guides
}

function detachNodeDrag(): void {
  window.removeEventListener('pointermove', onNodeDragMove)
  window.removeEventListener('pointerup', onNodeDragUp)
  window.removeEventListener('pointercancel', onNodeDragUp)
}

function onNodePointerDown(event: PointerEvent, node: DagNode) {
  if (event.button !== 0) return
  if (lineAddMenuEdge.value) lineAddMenuEdge.value = null
  if (connectAddMenu.value) connectAddMenu.value = null
  if (stickyConnect.value && connecting.value) {
    event.preventDefault()
    event.stopPropagation()
    if (node.id !== connecting.value.sourceId) finishStickyConnect(node.id)
    else cancelStickyConnect()
    return
  }
  const target = event.target as Element | null
  if (target?.closest('.port, .port-add, .node-test, .node-more')) return
  event.preventDefault()
  event.stopPropagation()
  if (event.shiftKey || event.metaKey || event.ctrlKey) {
    toggleNodeSelection(node.id)
    return
  }
  const collapseOnClick = selectedNodeIds.value.length > 1 && isNodeSelected(node.id)
  if (!isNodeSelected(node.id)) selectOnlyNode(node.id)
  else {
    selectedFrameId.value = ''
    selectedId.value = node.id
    selectedEdge.value = null
  }
  const ids = [...selectedNodeIds.value]
  if (!ids.length) ids.push(node.id)
  if ((node.type === 'loop' || node.type === 'batch') && !event.shiftKey && !event.metaKey && !event.ctrlKey) {
    const queue = [node.id]
    while (queue.length) {
      const parentId = queue.shift() as string
      for (const candidate of graph.value.nodes) {
        if (candidate.config?.parentId === parentId && !ids.includes(candidate.id)) {
          ids.push(candidate.id)
          queue.push(candidate.id)
        }
      }
    }
  }
  const origins: Record<string, Point> = {}
  for (const id of ids) {
    const position = positions.value[id] || { x: 80, y: 80 }
    origins[id] = { x: position.x, y: position.y }
  }
  const pos = origins[node.id] || { x: 80, y: 80 }
  nodeDrag = {
    id: node.id,
    pointerId: event.pointerId,
    origin: { x: pos.x, y: pos.y },
    originStage: stagePoint(event.clientX, event.clientY),
    startClient: { x: event.clientX, y: event.clientY },
    moved: false,
    ids,
    origins,
    collapseOnClick,
  }
  nodeDragging.value = true
  lastClientPoint = { x: event.clientX, y: event.clientY }
  setPointerCaptureSafe(event)
  if (panelOpen.value) panelTab.value = 'config'
  window.addEventListener('pointermove', onNodeDragMove)
  window.addEventListener('pointerup', onNodeDragUp)
  window.addEventListener('pointercancel', onNodeDragUp)
}

function onNodeDragMove(event: PointerEvent) {
  if (!nodeDrag || event.pointerId !== nodeDrag.pointerId) return
  if (event.buttons === 0) {
    onNodeDragUp(event)
    return
  }
  if (!nodeDrag.moved) {
    const distance = Math.hypot(event.clientX - nodeDrag.startClient.x, event.clientY - nodeDrag.startClient.y)
    if (distance < DRAG_THRESHOLD) return
    nodeDrag.moved = true
  }
  lastClientPoint = { x: event.clientX, y: event.clientY }
  updateNodeDragPosition(event.clientX, event.clientY)
  requestAutoPan()
}

function containerIdAtNodeCenter(nodeId: string): string {
  const pos = positions.value[nodeId]
  if (!pos) return ''
  const center = { x: pos.x + NODE_WIDTH / 2, y: pos.y + NODE_HEIGHT / 2 }
  const candidates = containerFrames.value
    .filter((frame) => (
      frame.node.id !== nodeId
      && center.x >= frame.x && center.x <= frame.x + frame.w
      && center.y >= frame.y && center.y <= frame.y + frame.h
    ))
    .sort((a, b) => (a.w * a.h) - (b.w * b.h))
  return candidates[0]?.node.id || ''
}

function syncDraggedNodesContainer(ids: string[]): boolean {
  let changed = false
  for (const id of ids) {
    const node = graph.value.nodes.find((item) => item.id === id)
    if (!node || isContainerNode(node) || node.type === 'start') continue
    const targetParent = containerIdAtNodeCenter(id)
    const currentParent = String(node.config?.parentId || '')
    if (targetParent === currentParent) continue
    if (targetParent) node.config.parentId = targetParent
    else delete node.config.parentId
    changed = true
  }
  return changed
}

function onNodeDragUp(event?: PointerEvent) {
  if (event && nodeDrag && event.pointerId !== nodeDrag.pointerId) return
  const drag = nodeDrag
  nodeDrag = null
  nodeDragging.value = false
  snapGuides.value = { vertical: [], horizontal: [] }
  detachNodeDrag()
  if (!connecting.value) stopAutoPan()
  if (drag?.moved) {
    syncDraggedNodesContainer(drag.ids)
    savePositions()
    pushHistory()
  } else if (drag) {
    if (drag.collapseOnClick) selectOnlyNode(drag.id)
    panelTab.value = 'config'
    panelOpen.value = true
  }
}

function isConnectCandidate(node: DagNode): boolean {
  const state = connecting.value
  if (!state) return false
  if (state.bodyStartId) {
    return node.config?.parentId === state.bodyStartId && node.id !== state.sourceId && node.type !== 'start'
  }
  if (state.reverseTargetId) {
    // Reconnecting the head: the fixed tail cannot be the new source, and an
    // end node has no output port.
    return node.id !== state.reverseTargetId && !isTerminalNode(node)
  }
  return node.id !== state.sourceId && node.type !== 'start'
}

function connectNodeAt(clientX: number, clientY: number): DagNode | null {
  const stack = typeof document.elementsFromPoint === 'function'
    ? document.elementsFromPoint(clientX, clientY)
    : [document.elementFromPoint(clientX, clientY)]
  for (const element of stack) {
    const nodeElement = element?.closest?.('[data-node-id]') as HTMLElement | null
    if (nodeElement) {
      const id = nodeElement.getAttribute('data-node-id') || ''
      return graph.value.nodes.find((item) => item.id === id) || null
    }
  }
  return null
}

function nearestConnectTarget(clientX: number, clientY: number): string {
  if (!pointInViewport(clientX, clientY)) return ''
  const stage = stagePoint(clientX, clientY)
  const pad = 34 / zoom.value
  let best = ''
  let bestDistance = Infinity
  for (const node of graph.value.nodes) {
    if (!isConnectCandidate(node)) continue
    const pos = positions.value[node.id]
    if (!pos) continue
    const dx = Math.max(pos.x - stage.x, 0, stage.x - (pos.x + NODE_WIDTH))
    const dy = Math.max(pos.y - stage.y, 0, stage.y - (pos.y + NODE_HEIGHT))
    const distance = Math.hypot(dx, dy)
    if (distance <= pad && distance < bestDistance) {
      best = node.id
      bestDistance = distance
    }
  }
  return best
}

function updateConnectTarget(clientX: number, clientY: number): void {
  const state = connecting.value
  if (!state) {
    connectTargetId.value = ''
    connectInvalidId.value = ''
    connectEndId.value = ''
    return
  }
  if (!state.reverseTargetId && state.sourceId) {
    const nearEnd = nearestEndPortAt(clientX, clientY)
    if (nearEnd && canConnectSourceToBodyEnd(state.sourceId, nearEnd)) {
      connectEndId.value = nearEnd
      connectTargetId.value = ''
      connectInvalidId.value = ''
      return
    }
  }
  connectEndId.value = ''
  const hovered = connectNodeAt(clientX, clientY)
  let target = ''
  let invalid = ''
  if (hovered) {
    if (isConnectCandidate(hovered)) target = hovered.id
    else invalid = hovered.id
  } else {
    target = nearestConnectTarget(clientX, clientY)
  }
  connectTargetId.value = target
  connectInvalidId.value = invalid
  if (!state.reverseTargetId) return
  const node = target ? graph.value.nodes.find((item) => item.id === target) : null
  if (node?.type === 'condition') {
    const pos = positions.value[node.id]
    const stage = stagePoint(clientX, clientY)
    state.sourcePort = pos && stage.y > pos.y + NODE_HEIGHT / 2 ? 'false' : 'true'
  } else {
    state.sourcePort = 'default'
  }
}

function cancelStickyConnect(): void {
  stickyConnect.value = false
  window.removeEventListener('pointermove', onStickyConnectMove)
  connecting.value = null
  connectTargetId.value = ''
  connectInvalidId.value = ''
  connectEndId.value = ''
  connectPointerId = -1
  connectStartClient = null
  connectMoved = false
  if (!nodeDrag) stopAutoPan()
}

function finishStickyConnect(targetId: string): void {
  if (!connecting.value) return
  connectTo(targetId)
  cancelStickyConnect()
}

function onStickyConnectMove(event: PointerEvent) {
  if (!stickyConnect.value || !connecting.value) return
  connectPointer.value = stagePoint(event.clientX, event.clientY)
  updateConnectTarget(event.clientX, event.clientY)
}

function startConnect(event: PointerEvent, node: DagNode, port: PortKey, bodyStartId?: string) {
  if (event.button !== 0) return
  if (stickyConnect.value) cancelStickyConnect()
  connectAddMenu.value = null
  const from = bodyStartId ? frameBodyPortPoint(bodyStartId, 'start') : outputPoint(node.id, port)
  connectPointer.value = from || { x: 0, y: 0 }
  connecting.value = { sourceId: node.id, sourcePort: port, bodyStartId }
  connectTargetId.value = ''
  connectInvalidId.value = ''
  connectEndId.value = ''
  connectPointerId = event.pointerId
  connectStartClient = { x: event.clientX, y: event.clientY }
  connectMoved = false
  lastClientPoint = { x: event.clientX, y: event.clientY }
  setPointerCaptureSafe(event)
  window.addEventListener('pointermove', onConnectMove)
  window.addEventListener('pointerup', onConnectUp)
  window.addEventListener('pointercancel', onConnectUp)
}

function startBodyConnect(event: PointerEvent, node: DagNode) {
  startConnect(event, node, 'default', node.id)
}

function updateConnectingPointer(clientX: number, clientY: number) {
  lastClientPoint = { x: clientX, y: clientY }
  connectPointer.value = stagePoint(clientX, clientY)
  updateConnectTarget(clientX, clientY)
  requestAutoPan()
}

function onConnectMove(event: PointerEvent) {
  if (!connecting.value || event.pointerId !== connectPointerId) return
  if (event.buttons === 0) {
    onConnectUp(event)
    return
  }
  if (!connectMoved && connectStartClient) {
    const distance = Math.hypot(event.clientX - connectStartClient.x, event.clientY - connectStartClient.y)
    if (distance >= DRAG_THRESHOLD) connectMoved = true
  }
  updateConnectingPointer(event.clientX, event.clientY)
}

function detachConnectDrag(): void {
  window.removeEventListener('pointermove', onConnectMove)
  window.removeEventListener('pointerup', onConnectUp)
  window.removeEventListener('pointercancel', onConnectUp)
}

function onConnectUp(event?: PointerEvent) {
  if (event && event.pointerId !== connectPointerId) return
  const cancelled = event?.type === 'pointercancel'
  if (connecting.value && event && !cancelled) updateConnectTarget(event.clientX, event.clientY)
  const targetId = connectTargetId.value
  const endId = connectEndId.value
  const originState = connecting.value
  if (connecting.value && targetId && !cancelled) {
    connectTo(targetId)
  } else if (connecting.value && endId && !cancelled) {
    connectToBodyEnd(endId)
  } else if (connecting.value && !cancelled && !connectMoved && !stickyConnect.value) {
    // A simple click on a port switches to click-to-connect mode: the next
    // node click completes the link. This is more forgiving than dragging on
    // small ports or trackpads.
    detachConnectDrag()
    stickyConnect.value = true
    connectPointerId = -1
    connectStartClient = null
    connectMoved = false
    window.addEventListener('pointermove', onStickyConnectMove)
    return
  } else if (
    originState && !cancelled && connectMoved && !stickyConnect.value
    && originState.sourceId && !originState.reverseTargetId
    && !connectInvalidId.value
  ) {
    // Dropping a fresh line on empty canvas keeps the line and opens the same
    // node selector as "add node"; picking an item creates the node and edge.
    const point = event ? { x: event.clientX, y: event.clientY } : lastClientPoint
    const rect = viewportRef.value?.getBoundingClientRect()
    if (point && rect && point.x >= rect.left && point.x <= rect.right && point.y >= rect.top && point.y <= rect.bottom) {
      openPendingConnectPalette(originState, point)
    }
  }
  connecting.value = null
  connectTargetId.value = ''
  connectInvalidId.value = ''
  connectEndId.value = ''
  connectPointerId = -1
  connectStartClient = null
  connectMoved = false
  detachConnectDrag()
  if (!nodeDrag) stopAutoPan()
}

function detachEdgeDrag(): void {
  window.removeEventListener('pointermove', onEdgeDragMove)
  window.removeEventListener('pointerup', onEdgeDragUp)
  window.removeEventListener('pointercancel', onEdgeDragUp)
}

function beginEdgeRelink(event: PointerEvent): void {
  if (!edgeDrag) return
  edgeDrag.started = true
  edgeDragIndex.value = edgeDrag.index
  if (edgeDrag.end === 'source') {
    // Grab the line head: the tail stays anchored on its target node.
    connecting.value = {
      sourceId: '',
      sourcePort: edgeDrag.edge.sourcePort,
      reverseTargetId: edgeDrag.edge.target,
    }
  } else {
    // Grab the line tail: the head stays anchored on its source node.
    connecting.value = {
      sourceId: edgeDrag.edge.source,
      sourcePort: edgeDrag.edge.sourcePort,
    }
  }
  connectPointer.value = stagePoint(event.clientX, event.clientY)
  connectTargetId.value = ''
  connectInvalidId.value = ''
  connectEndId.value = ''
  connectPointerId = edgeDrag.pointerId
  selectedEdge.value = edgeDrag.edge
  selectedId.value = ''
  selectedNodeIds.value = []
  lineAddMenuEdge.value = null
  updateConnectTarget(event.clientX, event.clientY)
}

function nearestEdgeEnd(edge: DagEdge, clientX: number, clientY: number): EdgeEnd {
  const point = stagePoint(clientX, clientY)
  const from = edgeSourcePoint(edge)
  const to = inputPoint(edge.target)
  if (!from) return 'target'
  if (!to) return 'source'
  const distanceTo = Math.hypot(point.x - to.x, point.y - to.y)
  const distanceFrom = Math.hypot(point.x - from.x, point.y - from.y)
  // Like Coze's resetLine: grabbing near the tail reconnects the tail,
  // grabbing near the head reconnects the head.
  return distanceTo <= distanceFrom ? 'target' : 'source'
}

function onEdgePointerDown(event: PointerEvent, edge: DagEdge, index: number, end?: EdgeEnd) {
  if (event.button !== 0) return
  if (connectAddMenu.value) connectAddMenu.value = null
  if (stickyConnect.value) {
    event.preventDefault()
    event.stopPropagation()
    cancelStickyConnect()
    return
  }
  const target = event.target as Element | null
  if (target?.closest('.edge-delete')) return
  event.preventDefault()
  event.stopPropagation()
  edgeDrag = {
    edge,
    index,
    pointerId: event.pointerId,
    startClient: { x: event.clientX, y: event.clientY },
    started: false,
    end: end || nearestEdgeEnd(edge, event.clientX, event.clientY),
  }
  setPointerCaptureSafe(event)
  window.addEventListener('pointermove', onEdgeDragMove)
  window.addEventListener('pointerup', onEdgeDragUp)
  window.addEventListener('pointercancel', onEdgeDragUp)
}

function onEdgeDragMove(event: PointerEvent) {
  if (!edgeDrag || event.pointerId !== edgeDrag.pointerId) return
  if (event.buttons === 0) {
    onEdgeDragUp(event)
    return
  }
  if (!edgeDrag.started) {
    const distance = Math.hypot(event.clientX - edgeDrag.startClient.x, event.clientY - edgeDrag.startClient.y)
    if (distance < DRAG_THRESHOLD) return
    beginEdgeRelink(event)
  }
  updateConnectingPointer(event.clientX, event.clientY)
}

function rewireEdge(edge: DagEdge, targetId: string): void {
  const sourceNode = graph.value.nodes.find((node) => node.id === edge.source)
  const targetNode = graph.value.nodes.find((node) => node.id === targetId)
  if (!sourceNode || !targetNode || isTerminalNode(sourceNode) || edge.target === targetId) return
  if (targetNode.type === 'start') {
    message.warning(t('dagWorkflows.connectToStart'))
    return
  }
  if (targetId === edge.source) return
  const duplicated = graph.value.edges.some((item) => (
    item !== edge
    && item.source === edge.source
    && item.target === targetId
    && item.sourcePort === edge.sourcePort
  ))
  if (duplicated) return
  if (createsCycle(edge.source, targetId, edge)) {
    message.warning(t('dagWorkflows.connectCycle'))
    return
  }
  edge.target = targetId
  pushHistory()
}

function rewireEdgeSource(edge: DagEdge, sourceId: string, sourcePort: PortKey): void {
  const sourceNode = graph.value.nodes.find((node) => node.id === sourceId)
  if (!sourceNode || isTerminalNode(sourceNode) || sourceId === edge.target) return
  const port: PortKey = sourceNode.type === 'condition'
    ? (sourcePort === 'false' ? 'false' : 'true')
    : 'default'
  if (edge.source === sourceId && edge.sourcePort === port) return
  const duplicated = graph.value.edges.some((item) => (
    item !== edge
    && item.source === sourceId
    && item.target === edge.target
    && item.sourcePort === port
  ))
  if (duplicated) return
  if (createsCycle(sourceId, edge.target, edge)) {
    message.warning(t('dagWorkflows.connectCycle'))
    return
  }
  edge.source = sourceId
  edge.sourcePort = port
  pushHistory()
}

function onEdgeDragUp(event?: PointerEvent) {
  if (event && edgeDrag && event.pointerId !== edgeDrag.pointerId) return
  const drag = edgeDrag
  edgeDrag = null
  edgeDragIndex.value = -1
  detachEdgeDrag()
  if (!drag) return
  if (!drag.started) {
    selectEdge(drag.edge)
    return
  }
  const cancelled = event?.type === 'pointercancel'
  if (event && !cancelled) updateConnectTarget(event.clientX, event.clientY)
  const targetId = connectTargetId.value
  const endId = connectEndId.value
  const state = connecting.value
  connecting.value = null
  connectTargetId.value = ''
  connectInvalidId.value = ''
  connectEndId.value = ''
  connectPointerId = -1
  if (!nodeDrag) stopAutoPan()
  if (cancelled) return
  if (endId && !state?.reverseTargetId) {
    moveEdgeToBodyEnd(drag.edge, endId)
    return
  }
  if (!targetId) return
  if (state?.reverseTargetId) {
    rewireEdgeSource(drag.edge, targetId, state.sourcePort)
  } else {
    rewireEdge(drag.edge, targetId)
  }
}

function collectDescendants(startId: string): Set<string> {
  const result = new Set<string>()
  const stack = [startId]
  while (stack.length) {
    const id = stack.pop() as string
    if (result.has(id)) continue
    result.add(id)
    for (const edge of graph.value.edges) {
      if (edge.source === id) stack.push(edge.target)
    }
  }
  return result
}

function createsCycle(sourceId: string, targetId: string, ignore?: DagEdge): boolean {
  const adjacency = new Map<string, string[]>()
  for (const edge of graph.value.edges) {
    if (edge === ignore) continue
    if (!adjacency.has(edge.source)) adjacency.set(edge.source, [])
    adjacency.get(edge.source)?.push(edge.target)
  }
  const stack = [targetId]
  const seen = new Set<string>()
  while (stack.length) {
    const id = stack.pop() as string
    if (id === sourceId) return true
    if (seen.has(id)) continue
    seen.add(id)
    stack.push(...(adjacency.get(id) || []))
  }
  return false
}

function connectTo(targetId: string) {
  const state = connecting.value
  if (!state) return
  const sourceNode = graph.value.nodes.find((node) => node.id === state.sourceId)
  const targetNode = graph.value.nodes.find((node) => node.id === targetId)
  if (!sourceNode || !targetNode || isTerminalNode(sourceNode) || targetId === state.sourceId) return
  if (state.bodyStartId && targetNode.config?.parentId !== state.bodyStartId) return
  if (targetNode.type === 'start') {
    message.warning(t('dagWorkflows.connectToStart'))
    return
  }
  if (createsCycle(state.sourceId, targetId)) {
    message.warning(t('dagWorkflows.connectCycle'))
    return
  }
  const port: PortKey = sourceNode.type === 'condition'
    ? (state.sourcePort === 'false' ? 'false' : 'true')
    : 'default'
  const exists = graph.value.edges.some((edge) => (
    edge.source === state.sourceId && edge.target === targetId && edge.sourcePort === port
  ))
  if (!exists) graph.value.edges.push({ source: state.sourceId, target: targetId, sourcePort: port })
}

function removeEdge(index: number) {
  const edge = graph.value.edges[index]
  if (selectedEdge.value === edge) selectedEdge.value = null
  if (lineAddMenuEdge.value === edge) lineAddMenuEdge.value = null
  graph.value.edges.splice(index, 1)
  hoveredEdge.value = ''
}

function onWheel(event: WheelEvent) {
  const el = viewportRef.value
  if (!el) return
  const rect = el.getBoundingClientRect()
  applyZoom(zoom.value * (event.deltaY > 0 ? 0.9 : 1.1), event.clientX - rect.left, event.clientY - rect.top)
}

function applyZoom(next: number, centerX: number, centerY: number) {
  const value = clamp(next, MIN_ZOOM, MAX_ZOOM)
  const ratio = value / zoom.value
  pan.x = centerX - (centerX - pan.x) * ratio
  pan.y = centerY - (centerY - pan.y) * ratio
  zoom.value = value
}

function zoomBy(factor: number) {
  const el = viewportRef.value
  if (!el) return
  applyZoom(zoom.value * factor, el.clientWidth / 2, el.clientHeight / 2)
}

function resetZoom() {
  const el = viewportRef.value
  if (!el) return
  applyZoom(1, el.clientWidth / 2, el.clientHeight / 2)
}

function fitView() {
  const el = viewportRef.value
  const values = Object.values(positions.value)
  if (!el || !values.length) return
  let minX = Math.min(...values.map((pos) => pos.x))
  let minY = Math.min(...values.map((pos) => pos.y))
  let maxX = Math.max(...values.map((pos) => pos.x + NODE_WIDTH))
  let maxY = Math.max(...values.map((pos) => pos.y + NODE_HEIGHT))
  for (const frame of containerFrames.value) {
    minX = Math.min(minX, frame.x)
    minY = Math.min(minY, frame.y)
    maxX = Math.max(maxX, frame.x + frame.w)
    maxY = Math.max(maxY, frame.y + frame.h)
  }
  const width = Math.max(1, maxX - minX)
  const height = Math.max(1, maxY - minY)
  const padding = 90
  const scale = clamp(
    Math.min((el.clientWidth - padding * 2) / width, (el.clientHeight - padding * 2) / height),
    MIN_ZOOM,
    1.15,
  )
  zoom.value = scale
  pan.x = (el.clientWidth - width * scale) / 2 - minX * scale
  pan.y = (el.clientHeight - height * scale) / 2 - minY * scale
}

function autoArrange() {
  positions.value = computeAutoLayout()
  savePositions()
  pushHistory()
  nextTick(() => fitView())
}

function uniqueNodeId(type: DagNodeType): string {
  let index = 1
  const ids = new Set(graph.value.nodes.map((node) => node.id))
  let id = `${type}_${index}`
  while (ids.has(id)) {
    index += 1
    id = `${type}_${index}`
  }
  return id
}

function defaultNodeConfig(type: DagNodeType): Record<string, any> {
  if (type === 'start') return { inputs: [] }
  if (type === 'input') return { inputs: [] }
  if (type === 'end') return { outputs: [{ name: 'result', value: '' }] }
  if (type === 'llm') return { modelInstanceId: '', systemPrompt: '', prompt: '', outputKey: 'output', responseFormat: 'text', temperature: 0.7, maxTokens: 2000, parseJson: false, skills: [], inputParameters: [], outputs: [{ name: 'output', type: 'string', description: '' }], settingOnError: {} }
  if (type === 'tool') return { capabilityRef: 'knowledge.search@v1', arguments: { query: '{{start.input}}' } }
  if (type === 'knowledge') return { capabilityRef: 'knowledge.search@v1', query: '{{start.input}}', topK: 5, scoreThreshold: 0.5 }
  if (type === 'subworkflow') return { workflow: '', arguments: {} }
  if (type === 'code') return { language: 'python', code: '' }
  if (type === 'condition') return { left: '{{start.input}}', operator: 'contains', right: '' }
  if (type === 'intent') return { mode: 'fast', modelInstanceId: '', inputParameters: [{ name: 'query', value: '{{start.input}}', type: 'string' }], intents: [{ name: '' }], outputs: [{ name: 'classificationId', type: 'integer' }] }
  if (type === 'loop') return { loopType: 'array', items: '{{start.input}}', maxIterations: 10, variableParameters: [], outputs: [{ name: 'output', value: '', type: 'string' }] }
  if (type === 'batch') return { items: '{{start.input}}', batchSize: 10, concurrency: 1, inputParameters: [{ name: 'input', value: '{{start.input}}', type: 'string' }], outputs: [] }
  if (type === 'variable') return { strategy: 'first_non_empty', groups: [{ name: 'Group1', value: '', type: 'string' }, { name: 'Group2', value: '', type: 'string' }] }
  if (type === 'setvariable') return { assignments: [{ name: 'var_1', value: '', type: 'string' }] }
  if (type === 'break' || type === 'continue') return {}
  if (type === 'text') return { operation: 'template', text: '{{start.input}}', find: '', replace: '' }
  if (type === 'json') return { mode: 'parse', input: '{{start.input}}', outputKey: 'data' }
  if (type === 'http') return { method: 'GET', url: '', headers: {}, body: '', outputKey: 'response' }
  if (type === 'database') return { operation: 'query', collection: '', filters: {}, data: {} }
  if (type === 'output') return { outputs: [{ name: 'result', value: '' }] }
  if (type === 'question') return { question: '', variable: 'answer', options: [] }
  if (type === 'parallel') return { tasks: [] }
  return {}
}

function addNode(
  type: DagNodeType,
  sourceId?: string,
  sourcePort?: PortKey,
  dropPoint?: Point,
  preset?: { title?: string; config?: Record<string, any> },
) {
  const id = uniqueNodeId(type)
  const title = preset?.title || nodeTypeLabel(type)
  const baseConfig = JSON.parse(JSON.stringify(defaultNodeConfig(type) || {}))
  const config = { ...baseConfig, ...(preset?.config || {}) }
  const isInputStart = type === 'start'
  if (isInputStart && (!Array.isArray(config.inputs) || !config.inputs.length)) {
    const usedNames = new Set<string>()
    for (const node of graph.value.nodes) {
      if (node.type !== 'start') continue
      for (const item of Array.isArray(node.config?.inputs) ? node.config.inputs : []) {
        const name = String(item?.name || '').trim()
        if (name) usedNames.add(name)
      }
    }
    let inputName = 'input'
    let index = 2
    while (usedNames.has(inputName)) {
      inputName = `input_${index}`
      index += 1
    }
    config.inputs = [{ name: inputName, type: 'string', required: false, description: '', default: '' }]
  }
  let containerSource = containerAddForId.value
  if (dropPoint) {
    // Manual drag/drop decides membership purely by where the node lands:
    // inside a body frame -> child of that frame, outside -> not parented.
    const hit = containerFrames.value
      .filter((frame) => (
        dropPoint.x >= frame.x && dropPoint.x <= frame.x + frame.w
        && dropPoint.y >= frame.y && dropPoint.y <= frame.y + frame.h
      ))
      .sort((a, b) => (a.w * a.h) - (b.w * b.h))[0]
    containerSource = hit ? hit.node.id : ''
  } else if (!containerSource) {
    if (sourceId) {
      const sourceCandidate = graph.value.nodes.find((node) => node.id === sourceId)
      if (sourceCandidate && !isContainerNode(sourceCandidate)) {
        const parentId = String(sourceCandidate.config?.parentId || '')
        if (parentId && isContainerNode(graph.value.nodes.find((node) => node.id === parentId))) {
          containerSource = parentId
        }
      }
    } else {
      containerSource = activeContainerIdForSelection()
    }
  }
  if (isInputStart) containerSource = ''
  if (containerSource) config.parentId = containerSource
  graph.value.nodes.push({ id, type, title, config })

  const startId = graph.value.nodes.find((node) => node.type === 'start')?.id || ''
  const onlyStartAndEnd = graph.value.nodes.every((node) => (
    node.type === 'start' || node.type === 'end'
  ))
  let source = isInputStart ? '' : (containerSource || sourceId || selectedId.value || '')
  if (!isInputStart && !sourceId && !containerSource) {
    if (source === startId && !onlyStartAndEnd) source = ''
    if (source && isTerminalNode(graph.value.nodes.find((node) => node.id === source))) {
      source = onlyStartAndEnd ? startId : ''
    }
    if (!source && onlyStartAndEnd && startId) source = startId
  }
  // Input/output nodes added on their own should not be auto-wired from the
  // start node; the user connects them explicitly when needed.
  if ((type === 'input' || type === 'output') && !sourceId && !containerSource && source === startId) {
    source = ''
  }
  if (!isInputStart && containerSource && !sourceId) {
    let siblings = graph.value.nodes.filter((node) => node.id !== id && node.config?.parentId === containerSource)
    if (!siblings.length) {
      // Fallback for legacy/imported body children that were never tagged with
      // parentId: any node visually inside the frame still counts as existing.
      const frameRect = frameRectById(containerSource)
      if (frameRect) {
        siblings = graph.value.nodes.filter((node) => {
          if (node.id === id || node.id === containerSource) return false
          const pos = positions.value[node.id]
          if (!pos) return false
          const centerX = pos.x + NODE_WIDTH / 2
          const centerY = pos.y + NODE_HEIGHT / 2
          return centerX >= frameRect.x && centerX <= frameRect.x + frameRect.w
            && centerY >= frameRect.y && centerY <= frameRect.y + frameRect.h
        })
      }
    }
    if (!siblings.length) {
      // The first node inside a body is automatically wired from its start point.
      source = containerSource
    } else {
      const last = siblings[siblings.length - 1]
      // Once the body already has nodes, never fall back to the body start point.
      source = last && !isTerminalNode(last) && last.type !== 'condition' ? last.id : ''
    }
  }
  // Loop-control nodes dropped into a body must not be auto-wired from the
  // body's start point; they are connected explicitly from a branch/node.
  if ((type === 'break' || type === 'continue') && !sourceId && source === containerSource) {
    source = ''
  }
  const sourceNode = graph.value.nodes.find((node) => node.id === source)
  if (!isInputStart && sourceNode && !isTerminalNode(sourceNode)) {
    const port: PortKey = sourceNode.type === 'condition'
      ? (sourcePort === 'false' ? 'false' : 'true')
      : 'default'
    const exists = graph.value.edges.some((edge) => (
      edge.source === source && edge.target === id && edge.sourcePort === port
    ))
    if (!exists) graph.value.edges.push({ source, target: id, sourcePort: port })
  }

  let position: Point
  const fromPendingArrow = Boolean(pendingConnection.value && dropPoint)
  const useDropPoint = Boolean(
    dropPoint && (fromPendingArrow || !containerSource || pointInFrameRect(containerSource, dropPoint)),
  )
  if (dropPoint && useDropPoint) {
    if (fromPendingArrow) {
      // The pending connection arrow tip becomes the new node's input port so
      // the line stays anchored exactly where the user released it.
      position = freePosition(dropPoint.x, dropPoint.y - NODE_HEIGHT / 2)
    } else {
      position = freePosition(
        dropPoint.x - NODE_WIDTH / 2,
        dropPoint.y - NODE_HEIGHT / 2,
      )
    }
  } else if (containerSource) {
    const containerNode = graph.value.nodes.find((node) => node.id === containerSource)
    const baseRect = containerNode ? frameRectForNode(containerNode) : null
    if (containerNode && baseRect) {
      const existing = graph.value.nodes.filter((node) => node.id !== id && node.config?.parentId === containerSource)
      const def = FRAME_DEFAULTS[containerNode.type] || FRAME_DEFAULTS.loop
      const slotGap = NODE_WIDTH + 40
      const requiredW = Math.max(baseRect.w, def.padX * 2 + existing.length * slotGap + NODE_WIDTH)
      const centerX = baseRect.x + baseRect.w / 2
      const frameX = centerX - requiredW / 2
      if (requiredW > baseRect.w) {
        const deltaX = frameX - baseRect.x
        const nextPositions = { ...positions.value }
        for (const child of existing) {
          const point = nextPositions[child.id]
          if (point) nextPositions[child.id] = { x: point.x + deltaX, y: point.y }
        }
        positions.value = nextPositions
        frameSizes.value = { ...frameSizes.value, [containerSource]: { ...(frameSizes.value[containerSource] || {}), w: requiredW, h: baseRect.h } }
        saveFrameSizes()
      }
      position = {
        x: frameX + def.padX + existing.length * slotGap,
        y: baseRect.y + FRAME_HEADER_HEIGHT + Math.max(6, (baseRect.h - FRAME_HEADER_HEIGHT - NODE_HEIGHT) / 2),
      }
      if (!isPositionVisible(position.x, position.y)) {
        const visibleSpot = findVisibleContainerPosition(containerSource)
        if (visibleSpot) position = visibleSpot
      }
    } else {
      const base = positions.value[containerSource] || { x: 200, y: 200 }
      position = freePosition(base.x + 40, base.y + 140)
    }
  } else {
    position = findVisibleFreePosition()
  }
  positions.value = { ...positions.value, [id]: position }

  selectOnlyNode(id)
  panelTab.value = 'config'
  panelOpen.value = true
  savePositions()
}

function addNodeFromPort(type: string, sourceId: string, port: PortKey) {
  addNode(type as DagNodeType, sourceId, port)
}

function duplicateNode(node: DagNode): void {
  if (node.type === 'start') return
  const id = uniqueNodeId(node.type)
  const base = positions.value[node.id] || { x: 80, y: 80 }
  const proposedX = base.x + 40
  const proposedY = base.y + 40
  const position = isPositionVisible(proposedX, proposedY)
    ? freePosition(proposedX, proposedY)
    : findVisibleFreePosition()
  graph.value.nodes.push({
    id,
    type: node.type,
    title: node.title,
    config: JSON.parse(JSON.stringify(node.config || {})),
  })
  positions.value = { ...positions.value, [id]: position }
  selectOnlyNode(id)
  panelTab.value = 'config'
  panelOpen.value = true
  savePositions()
  pushHistory()
}

function copySelectedNode() {
  const selection = selectedNodes.value.length ? selectedNodes.value : (selectedNode.value ? [selectedNode.value] : [])
  const nodes = selection.filter((node) => node.type !== 'start')
  if (!nodes.length) return
  const minX = Math.min(...nodes.map((node) => positions.value[node.id]?.x ?? 0))
  const minY = Math.min(...nodes.map((node) => positions.value[node.id]?.y ?? 0))
  const indexById = new Map(nodes.map((node, index) => [node.id, index]))
  const nodeSet = new Set(nodes.map((node) => node.id))
  const edges: ClipboardEdge[] = graph.value.edges
    .filter((edge) => nodeSet.has(edge.source) && nodeSet.has(edge.target))
    .map((edge) => ({
      source: indexById.get(edge.source) as number,
      target: indexById.get(edge.target) as number,
      sourcePort: edge.sourcePort || 'default',
    }))
  const payload: ClipboardPayload = {
    nodes: nodes.map((node) => ({
      type: node.type,
      title: node.title,
      config: JSON.parse(JSON.stringify(node.config || {})),
      x: (positions.value[node.id]?.x ?? 0) - minX,
      y: (positions.value[node.id]?.y ?? 0) - minY,
    })),
    edges,
    originX: minX,
    originY: minY,
  }
  nodeClipboard = JSON.stringify(payload)
  pasteCount = 0
}

function ensureNodesVisible(ids: string[]): void {
  const el = viewportRef.value
  const points = ids.map((id) => positions.value[id]).filter((point): point is Point => Boolean(point))
  if (!el || !points.length) return
  const minX = Math.min(...points.map((point) => point.x))
  const minY = Math.min(...points.map((point) => point.y))
  const maxX = Math.max(...points.map((point) => point.x + NODE_WIDTH))
  const maxY = Math.max(...points.map((point) => point.y + NODE_HEIGHT))
  const padding = 64
  const left = pan.x + minX * zoom.value
  const top = pan.y + minY * zoom.value
  const right = pan.x + maxX * zoom.value
  const bottom = pan.y + maxY * zoom.value
  let dx = 0
  let dy = 0
  if (left < padding) dx = padding - left
  else if (right > el.clientWidth - padding) dx = el.clientWidth - padding - right
  if (top < padding) dy = padding - top
  else if (bottom > el.clientHeight - padding) dy = el.clientHeight - padding - bottom
  pan.x += dx
  pan.y += dy
}

function pasteNode() {
  if (!nodeClipboard) return
  let payload: ClipboardPayload | null = null
  try {
    payload = JSON.parse(nodeClipboard)
  } catch {
    return
  }
  if (!payload?.nodes?.length) return
  pasteCount += 1
  const nodes = payload.nodes
  const minX = Math.min(...nodes.map((node) => node.x))
  const minY = Math.min(...nodes.map((node) => node.y))
  const maxX = Math.max(...nodes.map((node) => node.x + NODE_WIDTH))
  const maxY = Math.max(...nodes.map((node) => node.y + NODE_HEIGHT))
  const pointer = hoverClient && pointInViewport(hoverClient.x, hoverClient.y)
    ? stagePoint(hoverClient.x, hoverClient.y)
    : null
  const originX = pointer ? pointer.x - (maxX - minX) / 2 : payload.originX + 40 * pasteCount
  const originY = pointer ? pointer.y - (maxY - minY) / 2 : payload.originY + 40 * pasteCount
  const idMap = new Map<number, string>()
  const createdIds: string[] = []
  nodes.forEach((node, index) => {
    const id = uniqueNodeId(node.type)
    idMap.set(index, id)
    graph.value.nodes.push({
      id,
      type: node.type,
      title: node.title || nodeTypeLabel(node.type),
      config: JSON.parse(JSON.stringify(node.config || {})),
    })
    positions.value = { ...positions.value, [id]: { x: originX + node.x, y: originY + node.y } }
    createdIds.push(id)
  })
  for (const edge of payload.edges || []) {
    const source = idMap.get(edge.source)
    const target = idMap.get(edge.target)
    if (!source || !target) continue
    graph.value.edges.push({ source, target, sourcePort: edge.sourcePort || 'default' })
  }
  setNodeSelection(createdIds, createdIds[createdIds.length - 1])
  panelTab.value = 'config'
  panelOpen.value = createdIds.length === 1
  savePositions()
  pushHistory()
  nextTick(() => ensureNodesVisible(createdIds))
}

function removeNodes(ids: string[]): number {
  const set = new Set(ids.filter((id) => graph.value.nodes.some((node) => node.id === id)))
  if (!set.size) return 0
  let warnedStart = false
  let warnedEnd = false
  for (const node of graph.value.nodes) {
    if (set.has(node.id) && node.type === 'start') {
      set.delete(node.id)
      warnedStart = true
    }
  }
  const endsOutside = graph.value.nodes.filter((node) => node.type === 'end' && !set.has(node.id)).length
  if (endsOutside === 0) {
    const selectedEnds = graph.value.nodes.filter((node) => node.type === 'end' && set.has(node.id))
    if (selectedEnds.length) {
      // Keep one selected end node so the graph never loses every end.
      set.delete(selectedEnds[selectedEnds.length - 1].id)
      warnedEnd = true
    }
  }
  if (!set.size) {
    if (warnedStart) message.warning(t('dagWorkflows.startCannotDelete'))
    if (warnedEnd) message.warning(t('dagWorkflows.endRequired'))
    return 0
  }
  let grew = true
  while (grew) {
    grew = false
    for (const node of graph.value.nodes) {
      if (!set.has(node.id) && node.config?.parentId && set.has(node.config.parentId)) {
        if (node.config.parentId && graph.value.nodes.some((parent) => parent.id === node.config.parentId && set.has(parent.id))) {
          set.add(node.id)
          grew = true
        }
      }
    }
  }
  graph.value.nodes = graph.value.nodes.filter((node) => !set.has(node.id))
  graph.value.edges = graph.value.edges.filter((edge) => !set.has(edge.source) && !set.has(edge.target))
  for (const node of graph.value.nodes) {
    if (!isContainerNode(node) || !Array.isArray(node.config?.bodyEndLinks)) continue
    node.config.bodyEndLinks = node.config.bodyEndLinks.filter((link: any) => (
      link && link.source && !set.has(String(link.source))
      && canConnectSourceToBodyEnd(String(link.source), node.id)
    ))
  }
  const nextPositions: Record<string, Point> = {}
  for (const [id, position] of Object.entries(positions.value)) {
    if (!set.has(id)) nextPositions[id] = position
  }
  positions.value = nextPositions
  selectedNodeIds.value = selectedNodeIds.value.filter((id) => !set.has(id))
  if (set.has(selectedFrameId.value)) selectedFrameId.value = ''
  selectedId.value = selectedNodeIds.value.includes(selectedId.value)
    ? selectedId.value
    : (selectedNodeIds.value[selectedNodeIds.value.length - 1] || '')
  selectedEdge.value = null
  lineAddMenuEdge.value = null
  if (warnedStart) message.warning(t('dagWorkflows.startCannotDelete'))
  if (warnedEnd) message.warning(t('dagWorkflows.endRequired'))
  savePositions()
  pushHistory()
  return set.size
}

function removeNode(node: DagNode) {
  removeNodes([node.id])
}

watch(graph, scheduleHistoryPush, { deep: true })

const payload = computed(() => ({
  name: form.name,
  description: form.description,
  whenToUse: form.whenToUse,
  timeoutMs: form.timeoutMs,
  graph: graph.value,
}))

const dirty = computed(() => Boolean(workflow.value) && JSON.stringify(payload.value) !== savedSnapshot.value)

function snapshot(): string { return JSON.stringify(payload.value) }

function errorText(error: unknown): string {
  const detail = (error as any)?.response?.data?.detail
  return typeof detail === 'string' && detail ? detail : t('dagWorkflows.actionFailed')
}

function hydrate(row: DagWorkflow) {
  suppressHistory = true
  workflow.value = row
  form.name = row.name
  form.description = row.description
  form.whenToUse = row.whenToUse
  form.timeoutMs = row.timeoutMs || 300000
  graph.value = normalizeLoaded(row.editorGraph || row.graph)
  positions.value = { ...computeAutoLayout(), ...loadSavedPositions(row.id) }
  frameSizes.value = loadSavedFrameSizes(row.id)
  ensurePositions()
  clearSelection()
  lineAddMenuEdge.value = null
  nodeRunStatus.value = {}
  hydrateTestValues()
  savedSnapshot.value = snapshot()
  window.setTimeout(() => {
    suppressHistory = false
    undoStack.value = []
    redoStack.value = []
    pushHistory()
  }, 0)
  nextTick(() => fitView())
}

function normalizeLoaded(value: DagGraph | null): DagGraph {
  if (!value || !Array.isArray(value.nodes) || value.nodes.length === 0) return defaultGraph()
  return {
    version: 1,
    nodes: value.nodes.map((node) => ({ ...node, config: { ...(node.config || {}) } })),
    edges: Array.isArray(value.edges) ? value.edges.map((edge) => ({ ...edge })) : [],
  }
}

function hydrateTestValues() {
  for (const key of Object.keys(testValues)) delete testValues[key]
  for (const input of startInputs.value) {
    testValues[input.name] = input.default ?? (input.type === 'boolean' ? false : input.type === 'object' || input.type === 'array' ? '' : '')
  }
}

async function load() {
  loading.value = true
  try {
    const id = String(route.params.id || '')
    const row = await getDagWorkflow(id)
    hydrate(row)
    versions.value = await listDagWorkflowVersions(id)
  } catch (error) {
    message.error(errorText(error))
  } finally {
    loading.value = false
  }
}

async function save(): Promise<boolean> {
  if (!workflow.value) return false
  if (!form.name.trim()) { message.warning(t('dagWorkflows.name')); return false }
  saving.value = true
  try {
    const updated = await updateDagWorkflow(workflow.value.id, payload.value)
    workflow.value = updated
    if (!updated.hasDraft) {
      graph.value = normalizeLoaded(updated.editorGraph || updated.graph)
    }
    ensurePositions()
    savedSnapshot.value = snapshot()
    message.success(t('dagWorkflows.saved'))
    return true
  } catch (error) {
    message.error(errorText(error))
    return false
  } finally {
    saving.value = false
  }
}

async function publish() {
  if (!workflow.value) return
  publishing.value = true
  try {
    if (dirty.value) {
      const ok = await save()
      if (!ok) return
    }
    const updated = await publishDagWorkflow(workflow.value.id)
    hydrate(updated)
    versions.value = await listDagWorkflowVersions(updated.id)
    message.success(t('dagWorkflows.published'))
  } catch (error) {
    message.error(errorText(error))
  } finally {
    publishing.value = false
  }
}

function showWorkflowInfo() {
  clearSelection()
  panelOpen.value = true
  panelTab.value = 'config'
}

function openTestPanel() {
  if (!workflow.value) return
  panelOpen.value = true
  panelTab.value = 'test'
}

async function runTest() {
  if (!workflow.value) return
  if (dirty.value) {
    const ok = await save()
    if (!ok) return
  }
  const inputs: Record<string, any> = {}
  for (const input of startInputs.value) {
    const value = testValues[input.name]
    if (input.type === 'object' || input.type === 'array') {
      try { inputs[input.name] = value ? JSON.parse(value) : (input.type === 'array' ? [] : {}) }
      catch { message.error(t('dagWorkflows.jsonInvalid')); return }
    } else if (input.type === 'integer' || input.type === 'number') {
      inputs[input.name] = value === '' || value === null || value === undefined ? null : Number(value)
    } else {
      inputs[input.name] = value ?? ''
    }
  }
  running.value = true
  runResult.value = null
  nodeRunStatus.value = {}
  try {
    runResult.value = await testRunDagWorkflow(workflow.value.id, inputs, testModelInstanceId.value)
    const statuses: Record<string, string> = {}
    for (const result of runResult.value.nodeResults || []) {
      statuses[result.nodeId] = result.status
    }
    nodeRunStatus.value = statuses
    message.success(t('dagWorkflows.result'))
  } catch (error) {
    message.error(errorText(error))
  } finally {
    running.value = false
  }
}

function pretty(value: unknown): string {
  try { return JSON.stringify(value, null, 2) } catch { return String(value) }
}

function dateText(value: string | null): string {
  if (!value) return '—'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? '—' : date.toLocaleString()
}

async function goBack() {
  await router.push('/dag-workflows')
}

function isEditingTarget(target: EventTarget | null): boolean {
  const el = target as HTMLElement | null
  if (!el) return false
  if (el.isContentEditable) return true
  return el.tagName === 'INPUT' || el.tagName === 'TEXTAREA' || el.tagName === 'SELECT'
}

function onKeydown(event: KeyboardEvent) {
  const mod = event.metaKey || event.ctrlKey
  const key = event.key.toLowerCase()
  const editing = isEditingTarget(event.target)
  if (mod && key === 's') {
    event.preventDefault()
    void save()
    return
  }
  if (!editing && event.code === 'Space') {
    event.preventDefault()
    spacePressed.value = true
    return
  }
  if (!editing && mod && key === 'z') {
    event.preventDefault()
    if (event.shiftKey) redo()
    else undo()
    return
  }
  if (!editing && mod && key === 'y') {
    event.preventDefault()
    redo()
    return
  }
  if (!editing && mod && (key === '=' || key === '+')) {
    event.preventDefault()
    zoomBy(1.1)
    return
  }
  if (!editing && mod && key === '-') {
    event.preventDefault()
    zoomBy(0.9)
    return
  }
  if (!editing && mod && key === '0') {
    event.preventDefault()
    resetZoom()
    return
  }
  if (!editing && event.altKey && event.shiftKey && key === 'f') {
    event.preventDefault()
    autoArrange()
    return
  }
  if (!editing && mod && key === 'a') {
    event.preventDefault()
    selectAllNodes()
    return
  }
  if (!editing && mod && key === 'c') {
    copySelectedNode()
    return
  }
  if (!editing && mod && key === 'v') {
    event.preventDefault()
    pasteNode()
    return
  }
  if (editing) return
  if (event.key === 'Delete' || event.key === 'Backspace') {
    event.preventDefault()
    if (selectedEdge.value) removeSelectedEdge()
    else if (selectedNodeIds.value.length) removeNodes(selectedNodeIds.value)
    return
  }
  if (event.key === 'Escape') {
    if (lineAddMenuEdge.value) lineAddMenuEdge.value = null
    else if (connectAddMenu.value) connectAddMenu.value = null
    else if (stickyConnect.value) cancelStickyConnect()
    else if (paletteOpen.value) paletteOpen.value = false
    else clearSelection()
  }
}

function onKeyup(event: KeyboardEvent) {
  if (event.code === 'Space') spacePressed.value = false
}

function onWindowBlur() {
  spacePressed.value = false
  snapGuides.value = { vertical: [], horizontal: [] }
}

function onDocumentPointerDown(event: PointerEvent) {
  if (!lineAddMenuEdge.value && !connectAddMenu.value) return
  const target = event.target as Element | null
  if (target?.closest('.line-add-menu, .edge-add, .edge-group')) return
  lineAddMenuEdge.value = null
  connectAddMenu.value = null
}

function cleanupPointerListeners() {
  window.removeEventListener('pointermove', onPanMove)
  window.removeEventListener('pointerup', onPanUp)
  window.removeEventListener('pointercancel', onPanUp)
  window.removeEventListener('pointermove', onNodeDragMove)
  window.removeEventListener('pointerup', onNodeDragUp)
  window.removeEventListener('pointercancel', onNodeDragUp)
  window.removeEventListener('pointermove', onConnectMove)
  window.removeEventListener('pointerup', onConnectUp)
  window.removeEventListener('pointercancel', onConnectUp)
  window.removeEventListener('pointermove', onEdgeDragMove)
  window.removeEventListener('pointerup', onEdgeDragUp)
  window.removeEventListener('pointercancel', onEdgeDragUp)
  window.removeEventListener('pointermove', onStickyConnectMove)
  window.removeEventListener('pointermove', onMarqueeMove)
  window.removeEventListener('pointerup', onMarqueeUp)
  window.removeEventListener('pointercancel', onMarqueeUp)
  window.removeEventListener('pointermove', onMinimapMove)
  window.removeEventListener('pointerup', onMinimapUp)
  window.removeEventListener('pointercancel', onMinimapUp)
  window.removeEventListener('keydown', onKeydown)
  window.removeEventListener('keyup', onKeyup)
  window.removeEventListener('blur', onWindowBlur)
  document.removeEventListener('pointerdown', onDocumentPointerDown, true)
  if (autoPanFrame !== undefined) window.cancelAnimationFrame(autoPanFrame)
  autoPanFrame = undefined
  if (historyTimer) window.clearTimeout(historyTimer)
  resizeObserver?.disconnect()
  resizeObserver = null
}

type FullscreenDocument = Document & {
  webkitFullscreenElement?: Element | null
  webkitExitFullscreen?: () => Promise<void>
}

function syncFullscreenState() {
  const doc = document as FullscreenDocument
  isFullscreen.value = Boolean(doc.fullscreenElement || doc.webkitFullscreenElement)
}

async function toggleFullscreen() {
  const doc = document as FullscreenDocument
  try {
    if (doc.fullscreenElement || doc.webkitFullscreenElement) {
      if (doc.exitFullscreen) await doc.exitFullscreen()
      else await doc.webkitExitFullscreen?.()
      return
    }
    const el = editorRef.value as (HTMLElement & { webkitRequestFullscreen?: () => Promise<void> }) | null
    if (!el) return
    if (el.requestFullscreen) await el.requestFullscreen()
    else if (el.webkitRequestFullscreen) await el.webkitRequestFullscreen()
    else message.error(t('dagWorkflows.fullscreenFailed'))
  } catch {
    message.error(t('dagWorkflows.fullscreenFailed'))
  }
}

onBeforeUnmount(() => {
  document.removeEventListener('fullscreenchange', syncFullscreenState)
  document.removeEventListener('webkitfullscreenchange', syncFullscreenState)
  const doc = document as FullscreenDocument
  if (doc.fullscreenElement === editorRef.value || doc.webkitFullscreenElement === editorRef.value) {
    if (doc.exitFullscreen) void doc.exitFullscreen().catch(() => {})
    else void doc.webkitExitFullscreen?.().catch(() => {})
  }
})
onBeforeUnmount(cleanupPointerListeners)

onBeforeRouteLeave(() => {
  if (!dirty.value) return true
  return window.confirm(t('dagWorkflows.leaveConfirm'))
})

onMounted(() => {
  window.addEventListener('keydown', onKeydown)
  window.addEventListener('keyup', onKeyup)
  window.addEventListener('blur', onWindowBlur)
  document.addEventListener('pointerdown', onDocumentPointerDown, true)
  document.addEventListener('fullscreenchange', syncFullscreenState)
  document.addEventListener('webkitfullscreenchange', syncFullscreenState)
  if (viewportRef.value) {
    viewportWidth.value = viewportRef.value.clientWidth
    viewportHeight.value = viewportRef.value.clientHeight
    resizeObserver = new ResizeObserver((entries) => {
      const rect = entries[0]?.contentRect
      if (!rect) return
      viewportWidth.value = rect.width
      viewportHeight.value = rect.height
    })
    resizeObserver.observe(viewportRef.value)
  }
  void load()
})
</script>

<style scoped>
.dag-editor {
  height: calc(100vh - 92px);
  min-height: 0;
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 12px;
  overflow: hidden;
  box-sizing: border-box;
  color: #17233d;
}

.dag-editor:fullscreen,
.dag-editor:-webkit-full-screen {
  width: 100vw;
  height: 100vh;
  padding: 8px;
  background: #f5f7fb;
}

.editor-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex: 0 0 auto;
  padding: 12px 16px;
  border: 1px solid #e6ebf5;
  border-radius: 14px;
  background: #fff;
  box-shadow: 0 6px 20px rgba(16, 38, 84, 0.05);
}

.head-left {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.back-button {
  flex: 0 0 auto;
  width: 32px;
  height: 32px;
  display: grid;
  place-items: center;
  padding: 0;
  border: 1px solid #e6ebf5;
  border-radius: 8px;
  background: #fff;
  color: #5f6f85;
  cursor: pointer;
  box-shadow: 0 2px 8px rgba(16, 38, 84, 0.04);
  transition: border-color 0.15s ease, color 0.15s ease;
}

.back-button:hover {
  border-color: #c8d7f0;
  color: #2d63ff;
}

.back-button svg {
  width: 18px;
  height: 18px;
  fill: none;
  stroke: currentColor;
  stroke-width: 2;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.flow-avatar {
  flex: 0 0 auto;
  width: 36px;
  height: 36px;
  display: grid;
  place-items: center;
  padding: 0;
  border: none;
  border-radius: 10px;
  background: linear-gradient(135deg, #eef0ff, #e9f3ff);
  color: #4d53e8;
  cursor: pointer;
  transition: box-shadow 0.15s ease, filter 0.15s ease;
}

.flow-avatar:hover {
  filter: brightness(0.97);
  box-shadow: 0 0 0 3px rgba(77, 83, 232, 0.12);
}

.flow-avatar svg {
  width: 20px;
  height: 20px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.8;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.head-title {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.title-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.title {
  color: #17233d;
  font-size: 19px;
  font-weight: 600;
  line-height: 1.25;
  max-width: 46vw;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.subtitle {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
  color: #7a8797;
  font-size: 12px;
}

.subtitle-sep {
  color: #c3ccdb;
}

.tool-name {
  padding: 1px 7px;
  border-radius: 5px;
  background: #f4f6fb;
  color: #5f6f85;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 11px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.status-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 22px;
  padding: 0 9px;
  border-radius: 999px;
  font-size: 11.5px;
  font-weight: 600;
  white-space: nowrap;
}

.status-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: currentColor;
}

.status-published { background: #e8f8ef; color: #0f9964; }
.status-draft { background: #fff5e5; color: #c47a06; }
.status-disabled { background: #f1f5f9; color: #64748b; }

.soft-tag {
  display: inline-flex;
  align-items: center;
  height: 22px;
  padding: 0 8px;
  border-radius: 999px;
  font-size: 11.5px;
  font-weight: 500;
  white-space: nowrap;
}

.soft-tag.warning { background: #fff7e8; color: #b26a00; }
.soft-tag.info { background: #eef4ff; color: #2d63ff; }

.head-actions {
  flex-wrap: wrap;
}

.button-icon {
  display: inline-flex;
}

.button-icon svg {
  width: 16px;
  height: 16px;
  fill: none;
  stroke: currentColor;
  stroke-width: 2;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.draft-alert {
  margin: 0;
  flex: 0 0 auto;
}

.workspace {
  position: relative;
  flex: 1;
  min-height: 0;
  display: flex;
  align-items: stretch;
  border: 1px solid #e6ebf5;
  border-radius: 14px;
  background: #fbfcff;
  box-shadow: 0 6px 20px rgba(16, 38, 84, 0.05);
  overflow: hidden;
}

.palette-overlay {
  position: fixed;
  inset: 0;
  z-index: 60;
  background: transparent;
}

.node-palette {
  position: fixed;
  width: 445px;
  display: flex;
  flex-direction: column;
  border-radius: 8px;
  background: #fff;
  box-shadow: 0 12px 40px rgba(16, 38, 84, 0.22);
  overflow: hidden;
}

.palette-search {
  flex: 0 0 auto;
  padding: 12px 12px 8px;
  background: #fff;
}

.palette-search .n-input {
  height: 36px;
  border-radius: 8px;
  background: #fff;
}

.palette-search .n-input .n-input__input-el {
  font-size: 13px;
}

.palette-search-ico {
  width: 15px;
  height: 15px;
  fill: none;
  stroke: #86909c;
  stroke-width: 1.5;
  stroke-linecap: round;
}

.palette-body {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-height: 0;
  overflow: auto;
  padding: 0 12px 14px;
  background: #fff;
  scrollbar-width: thin;
}

.palette-group-title {
  padding: 14px 4px 6px;
  color: #86909c;
  font-size: 12px;
  font-weight: 400;
  line-height: 18px;
}

.palette-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  column-gap: 10px;
  row-gap: 2px;
}

.palette-item {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  height: 38px;
  padding: 0 6px;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: inherit;
  text-align: left;
  cursor: pointer;
  transition: background-color 0.12s ease;
}

.palette-item:hover {
  background: #f2f3f5;
}

.palette-item:active {
  cursor: grabbing;
}

.palette-item-icon {
  display: grid;
  flex: 0 0 auto;
  width: 24px;
  height: 24px;
  place-items: center;
  border-radius: 6px;
  color: #fff;
}

.palette-item-icon svg {
  width: 15px;
  height: 15px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.9;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.palette-item-title {
  flex: 0 1 auto;
  min-width: 0;
  overflow: hidden;
  color: #1d2129;
  font-size: 13px;
  font-weight: 400;
  line-height: 20px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.palette-premium {
  flex: 0 0 auto;
  width: 11px;
  height: 11px;
  fill: rgba(78, 64, 229, 0.25);
  stroke: #5b61ff;
  stroke-width: 1.1;
}

.palette-empty {
  padding: 30px 0;
  color: #98a2b3;
  font-size: 12px;
  text-align: center;
}

.canvas-area {
  position: relative;
  flex: 1;
  min-width: 0;
  min-height: 0;
}

.canvas-viewport {
  position: absolute;
  inset: 0;
  overflow: hidden;
  background-color: #f2f3f5;
  background-image: radial-gradient(#d9dce2 1px, transparent 1.1px);
  cursor: grab;
  touch-action: none;
}

.canvas-viewport.pan-mode,
.canvas-viewport.space-pan {
  cursor: grab;
}

.canvas-viewport.marquee {
  cursor: crosshair;
}

.canvas-viewport.panning,
.canvas-viewport.node-dragging {
  cursor: grabbing;
}

.canvas-viewport.connecting {
  cursor: crosshair;
}

.canvas-stage {
  position: absolute;
  top: 0;
  left: 0;
  transform-origin: 0 0;
}

.edges {
  position: absolute;
  top: 0;
  left: 0;
  z-index: 1;
  overflow: visible;
  pointer-events: none;
}

.edge-hit {
  fill: none;
  stroke: transparent;
  stroke-width: 16;
  pointer-events: stroke;
  cursor: grab;
}

.edge-group.dragging .edge-hit {
  cursor: grabbing;
}

.edge-group.dragging .edge-path,
.edge-group.dragging .edge-chip {
  opacity: 0.18;
}

.edge-group.dragging .edge-endpoint,
.edge-group.dragging .edge-add,
.edge-group.dragging .edge-delete {
  opacity: 0;
  pointer-events: none;
}

.edge-path {
  fill: none;
  stroke: #4d53e8;
  stroke-width: 2;
  pointer-events: none;
}

.edge-path.true { stroke: #0f9964; }
.edge-path.false { stroke: #d9860a; }

.edge-group.hovered .edge-path,
.edge-group.selected .edge-path {
  stroke: #37d0ff;
  stroke-width: 3;
}

.edge-chip {
  pointer-events: none;
}

.edge-chip rect {
  fill: #fff;
  stroke: #e0e5f2;
  stroke-width: 1;
}

.edge-chip text {
  fill: #4d53e8;
  font-size: 10px;
  font-weight: 600;
  text-anchor: middle;
}

.edge-chip.true rect { stroke: #a9e0c2; }
.edge-chip.true text { fill: #0f9964; }
.edge-chip.false rect { stroke: #f2d3a2; }
.edge-chip.false text { fill: #c27907; }

.edge-group.selected .edge-chip rect {
  stroke: #37d0ff;
}

.edge-add {
  cursor: pointer;
  pointer-events: auto;
}

.edge-add circle {
  fill: #fff;
  stroke: #c6d2e8;
  transition: stroke 0.12s ease, fill 0.12s ease;
}

.edge-add path {
  fill: none;
  stroke: #4d53e8;
  stroke-width: 1.8;
  stroke-linecap: round;
}

.edge-add:hover circle {
  fill: #eef6ff;
  stroke: #37d0ff;
}

.edge-delete {
  cursor: pointer;
  pointer-events: auto;
}

.edge-delete circle {
  fill: #fff;
  stroke: #d8e2f2;
}

.edge-delete path {
  fill: none;
  stroke: #e5484d;
  stroke-width: 1.9;
  stroke-linecap: round;
}

.edge-endpoint {
  opacity: 0;
  transition: opacity 0.12s ease;
}

.edge-group:hover .edge-endpoint,
.edge-group.selected .edge-endpoint {
  opacity: 1;
}

.edge-endpoint-hit {
  fill: transparent;
  pointer-events: all;
  cursor: grab;
}

.edge-group.dragging .edge-endpoint-hit {
  cursor: grabbing;
}

.edge-endpoint-dot {
  fill: #fff;
  stroke: #4d53e8;
  stroke-width: 2;
  pointer-events: none;
  transition: fill 0.12s ease;
}

.edge-endpoint.true .edge-endpoint-dot { stroke: #0f9964; }
.edge-endpoint.false .edge-endpoint-dot { stroke: #d9860a; }

.edge-group.selected .edge-endpoint-dot {
  stroke: #37d0ff;
}

.edge-endpoint-hit:hover + .edge-endpoint-dot {
  fill: #eef6ff;
}

.edge-temp {
  fill: none;
  stroke: #5dd6e3;
  stroke-width: 2;
  stroke-dasharray: 6 5;
  pointer-events: none;
}

.edge-temp.invalid {
  stroke: #ff5dc8;
}

.edge-temp.pending {
  stroke: #4d53e8;
  stroke-width: 2;
  stroke-dasharray: none;
}

.selection-box {
  position: absolute;
  z-index: 3;
  border: 1px solid #4d53e8;
  border-radius: 2px;
  background: rgba(77, 83, 232, 0.08);
  pointer-events: none;
}

.guide-layer {
  position: absolute;
  top: 0;
  left: 0;
  z-index: 3;
  overflow: visible;
  pointer-events: none;
}

.guide-layer line {
  stroke: #00b2b2;
  stroke-width: 1;
  stroke-dasharray: 4 4;
}

.node-card {
  position: absolute;
  top: 0;
  left: 0;
  z-index: 2;
  width: 260px;
  height: 84px;
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
  gap: 0;
  padding: 0;
  overflow: hidden;
  border: 1px solid #dfe2ea;
  border-radius: 10px;
  background: linear-gradient(180deg, var(--node-tint, #eef1f7) 0px, var(--node-tint, #eef1f7) 14px, #fcfcff 40px);
  box-shadow: 0 1px 2px rgba(16, 24, 40, 0.04), 0 4px 12px rgba(16, 24, 40, 0.05);
  cursor: grab;
  user-select: none;
  touch-action: none;
  will-change: transform;
  transition: box-shadow 0.15s ease, border-color 0.15s ease;
}

.node-card:active {
  cursor: grabbing;
}

.node-card:hover {
  border-color: #c8d2e6;
  box-shadow: 0 4px 10px rgba(16, 38, 84, 0.07), 0 12px 28px rgba(16, 38, 84, 0.1);
}

.node-card.active {
  border-color: #4d53e8;
  box-shadow: 0 0 0 3px rgba(77, 83, 232, 0.13), 0 12px 28px rgba(77, 83, 232, 0.12);
}

.node-card.connect-target {
  border-color: #0f9964;
  box-shadow: 0 0 0 3px rgba(15, 153, 100, 0.16), 0 10px 24px rgba(15, 153, 100, 0.1);
}

.node-card.connect-invalid {
  border-color: #ff5dc8;
  box-shadow: 0 0 0 3px rgba(255, 93, 200, 0.16), 0 10px 24px rgba(255, 93, 200, 0.1);
}

.node-start { --node-accent: #0f9964; --node-tint: #e8f8ef; }
.node-input { --node-accent: #5b61ff; --node-tint: #f1f2ff; }
.node-end { --node-accent: #e5484d; --node-tint: #fff1f2; }
.node-llm { --node-accent: #4d53e8; --node-tint: #eef0ff; }
.node-tool { --node-accent: #0ea5e9; --node-tint: #e8f6fd; }
.node-knowledge { --node-accent: #0f83a5; --node-tint: #e8f6fd; }
.node-subworkflow { --node-accent: #7c3aed; --node-tint: #f3ecff; }
.node-code { --node-accent: #475569; --node-tint: #eef2f6; }
.node-condition { --node-accent: #d9860a; --node-tint: #fff2df; }
.node-intent { --node-accent: #00b2b2; --node-tint: #e8f8f8; }
.node-loop { --node-accent: #00b2b2; --node-tint: #e8f8f8; }
.node-batch { --node-accent: #00b2b2; --node-tint: #e8f8f8; }
.node-break { --node-accent: #00b2b2; --node-tint: #e8f8f8; }
.node-continue { --node-accent: #00b2b2; --node-tint: #e8f8f8; }
.node-variable { --node-accent: #7456e0; --node-tint: #f0ebff; }
.node-setvariable { --node-accent: #00b2b2; --node-tint: #e8f8f8; }
.node-parallel { --node-accent: #00b2b2; --node-tint: #e8f8f8; }
.node-asyncTask { --node-accent: #00b2b2; --node-tint: #e8f8f8; }
.node-text { --node-accent: #2563eb; --node-tint: #eaf1ff; }
.node-json { --node-accent: #b45309; --node-tint: #fff4e5; }
.node-http { --node-accent: #0284c7; --node-tint: #e6f5fd; }
.node-database { --node-accent: #059669; --node-tint: #e7f8f0; }
.node-output { --node-accent: #0f9964; --node-tint: #e8f8ef; }
.node-question { --node-accent: #d97706; --node-tint: #fff5e6; }

.node-top {
  display: flex;
  align-items: center;
  gap: 9px;
  min-width: 0;
}

.node-icon {
  flex: 0 0 auto;
  width: 28px;
  height: 28px;
  display: grid;
  place-items: center;
  border-radius: 6px;
  background: var(--node-accent, #4d53e8);
  color: #fff;
}

.node-icon svg {
  width: 16px;
  height: 16px;
  fill: none;
  stroke: currentColor;
  stroke-width: 2;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.node-copy {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 1px;
  padding-right: 52px;
}

.node-type-label {
  color: #98a2b3;
  font-size: 10px;
  line-height: 1.2;
}

.node-title {
  color: #17233d;
  font-size: 13.5px;
  font-weight: 600;
  line-height: 1.35;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.node-subtitle {
  margin-top: auto;
  padding-right: 8px;
  color: #7a8797;
  font-size: 11px;
  line-height: 1.35;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.node-test,
.node-more {
  position: absolute;
  top: 5px;
  width: 25px;
  height: 25px;
  display: grid;
  place-items: center;
  padding: 0;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: #6b7280;
  cursor: pointer;
  opacity: 0;
  transition: opacity 0.15s ease, background-color 0.15s ease, color 0.15s ease;
}

.node-test {
  right: 32px;
}

.node-more {
  right: 5px;
}

.node-test svg,
.node-more svg {
  width: 15px;
  height: 15px;
  fill: currentColor;
  stroke: currentColor;
  stroke-width: 1;
}

.node-test svg {
  fill: none;
  stroke-width: 2;
  stroke-linejoin: round;
}

.node-card:hover .node-test,
.node-card.active .node-test,
.node-card:hover .node-more,
.node-card.active .node-more {
  opacity: 1;
}

.node-test:hover {
  background: #eef2ff;
  color: #4d53e8;
}

.node-more:hover {
  background: #f2f3f5;
  color: #1d2129;
}

/* Loop / batch container cards: Coze-style compact card with a tinted header
   and input/output variable rows. */
.node-card.container-node-card {
  gap: 0;
  padding: 0;
  overflow: hidden;
  border: 1px solid #dfe2ea;
  border-radius: 10px;
  background: linear-gradient(180deg, #ecf9fa 0px, #f7fbfc 24px, #fcfcff 40px);
  box-shadow: 0 1px 2px rgba(16, 24, 40, 0.04), 0 4px 12px rgba(16, 24, 40, 0.05);
}

.node-card.container-node-card:hover {
  border-color: #cfd6e2;
  box-shadow: 0 2px 4px rgba(16, 24, 40, 0.06), 0 8px 20px rgba(16, 24, 40, 0.08);
}

.node-card.container-node-card.active {
  border-color: #4d53e8;
  box-shadow: 0 0 0 3px rgba(77, 83, 232, 0.13), 0 10px 24px rgba(77, 83, 232, 0.12);
}

.cn-head {
  display: flex;
  flex: 0 0 36px;
  align-items: center;
  gap: 8px;
  height: 36px;
  padding: 0 8px 0 10px;
}

.cn-head .cn-icon {
  width: 20px;
  height: 20px;
  border-radius: 5px;
  background: var(--node-accent, #00b2b2);
}

.cn-head .cn-icon svg {
  width: 13px;
  height: 13px;
}

.cn-title {
  flex: 1;
  min-width: 0;
  color: #1d2129;
  font-size: 13px;
  font-weight: 600;
  line-height: 1.2;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.cn-actions {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
  gap: 1px;
}

.node-card .cn-icon-btn {
  position: static;
  width: 22px;
  height: 22px;
  border-radius: 5px;
  color: #4b5563;
  opacity: 1;
}

.node-card .cn-icon-btn.node-test svg {
  width: 11px;
  height: 11px;
}

.node-card .cn-icon-btn.node-more svg {
  width: 14px;
  height: 14px;
}

.node-card .cn-icon-btn:hover {
  background: rgba(0, 0, 0, 0.05);
  color: #1d2129;
}

.cn-rows {
  display: flex;
  flex: 1;
  flex-direction: column;
  justify-content: center;
  gap: 2px;
  min-height: 0;
  padding: 0 10px 9px;
}

.cn-row {
  display: flex;
  align-items: center;
  gap: 8px;
  min-height: 18px;
}

.cn-label {
  flex: 0 0 44px;
  color: #86909c;
  font-size: 11px;
  line-height: 16px;
  text-align: right;
  white-space: nowrap;
}

.cn-value {
  display: flex;
  flex: 1;
  align-items: center;
  gap: 4px;
  min-width: 0;
  white-space: nowrap;
  overflow: hidden;
}

.cn-placeholder {
  color: #a9b0bd;
  font-size: 11px;
  line-height: 16px;
}

.cn-pill {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  height: 17px;
  padding: 0 5px;
  border-radius: 3px;
  font-size: 11px;
  line-height: 1;
  white-space: nowrap;
}

.cn-pill svg {
  width: 10px;
  height: 10px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.2;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.cn-pill.variable {
  background: #f0f1f8;
  color: #3b4252;
}

.cn-pill.variable svg {
  color: #8f96a6;
}

.cn-pill.input {
  background: #fff2e8;
  color: #ff7a22;
}

.cn-pill.param {
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  background: #f0f1f8;
  color: #1d2129;
}

.cn-pill-type {
  flex: 0 0 auto;
  color: #86909c;
  font-style: normal;
  font-size: 10px;
  margin-right: 2px;
}

.cn-pill.condition {
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  background: #fff;
  border: 1px solid #e5e7ee;
  color: #1d2129;
}

.cn-condition-empty {
  flex: 1;
  min-width: 80px;
  height: 16px;
  border: 1px solid #e5e7ee;
  border-radius: 3px;
  background: #fff;
}

.cn-desc {
  padding: 0 10px 2px;
  color: #86909c;
  font-size: 10.5px;
  line-height: 13px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

/* Every node uses the loop-node visual language: tinted header, compact
   title row and input/output variable rows. */
.node-card.unified-node-card {
  gap: 0;
  padding: 0;
  overflow: hidden;
  border: 1px solid #dfe2ea;
  border-radius: 10px;
  background: linear-gradient(180deg, var(--node-tint, #eef1f7) 0px, var(--node-tint, #eef1f7) 14px, #fcfcff 40px);
  box-shadow: 0 1px 2px rgba(16, 24, 40, 0.04), 0 4px 12px rgba(16, 24, 40, 0.05);
}

.node-card.unified-node-card:hover {
  border-color: #cfd6e2;
  box-shadow: 0 2px 4px rgba(16, 24, 40, 0.06), 0 8px 20px rgba(16, 24, 40, 0.08);
}

.node-card.unified-node-card.active {
  border-color: #4d53e8;
  box-shadow: 0 0 0 3px rgba(77, 83, 232, 0.13), 0 10px 24px rgba(77, 83, 232, 0.12);
}

.node-card.unified-node-card .cn-head {
  flex: 0 0 30px;
  height: 30px;
  padding: 0 7px 0 10px;
}

.node-card.unified-node-card .cn-rows {
  justify-content: center;
  gap: 1px;
  padding: 0 10px 5px;
}

.node-card.unified-node-card .cn-row {
  min-height: 15px;
}

.node-card.unified-node-card .cn-label {
  flex-basis: 40px;
  font-size: 10.5px;
  line-height: 15px;
}

.node-card.unified-node-card .cn-placeholder {
  font-size: 10.5px;
  line-height: 15px;
}

.node-card.unified-node-card .cn-pill {
  height: 15px;
  padding: 0 4px;
  font-size: 10.5px;
}

.node-card.unified-node-card .cn-pill svg {
  width: 9px;
  height: 9px;
}

.node-control-card .cn-rows {
  display: none;
}

.node-control-card .cn-desc {
  padding-top: 2px;
}

.container-frame {
  position: absolute;
  top: 0;
  left: 0;
  z-index: auto;
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
  border: 1px solid #d5d8e2;
  border-radius: 10px;
  background: #fcfcff;
  box-shadow: 0 1px 3px rgba(16, 24, 40, 0.05), 0 6px 18px rgba(16, 24, 40, 0.04);
}

.container-link-line {
  fill: none;
  stroke: #4d53e8;
  stroke-width: 2;
  pointer-events: none;
}

.container-frame.active {
  border-color: #b9bdf5;
}

.container-frame.selected {
  border-color: #4d53e8;
  box-shadow: 0 0 0 3px rgba(77, 83, 232, 0.13), 0 10px 24px rgba(77, 83, 232, 0.12);
}

.container-frame-head {
  display: flex;
  flex: 0 0 36px;
  align-items: center;
  gap: 8px;
  height: 36px;
  padding: 0 12px;
  border-radius: 10px 10px 0 0;
  background: linear-gradient(180deg, #ebf9f9 0%, #f5fbfc 55%, #fcfcff 100%);
  cursor: grab;
  user-select: none;
}

.container-frame.dragging .container-frame-head,
.container-frame.dragging .container-frame-body {
  cursor: grabbing;
}

.container-frame-icon {
  display: grid;
  flex: 0 0 auto;
  width: 18px;
  height: 18px;
  place-items: center;
  border-radius: 4px;
  background: #00b2b2;
  color: #fff;
}

.container-frame-icon svg {
  width: 12px;
  height: 12px;
  fill: none;
  stroke: currentColor;
  stroke-width: 2.1;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.container-frame-title {
  color: #1d2129;
  font-size: 13px;
  font-weight: 600;
  line-height: 1.2;
}

.container-frame-info {
  display: inline-flex;
  color: #9aa1ae;
  cursor: help;
}

.container-frame-info svg {
  width: 13px;
  height: 13px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.4;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.container-frame-add {
  margin-left: auto;
  height: 22px;
  padding: 0 8px;
  border: 1px solid #d5d8e2;
  border-radius: 5px;
  background: #fff;
  color: #4d53e8;
  font-size: 11px;
  cursor: pointer;
  opacity: 0;
  transition: opacity 0.15s ease, background-color 0.15s ease, border-color 0.15s ease;
}

.container-frame:hover .container-frame-add,
.container-frame:focus-within .container-frame-add {
  opacity: 1;
}

.container-frame-add:hover {
  background: #eef0ff;
  border-color: #c7cbff;
}

.container-frame-body {
  display: flex;
  flex: 1;
  min-height: 0;
  padding: 0 5px 5px;
  cursor: grab;
}

.container-frame-paper {
  flex: 1;
  min-height: 0;
  border: 1px solid #e8eaef;
  border-radius: 6px;
  background-color: #f2f3f5;
  background-image: radial-gradient(#d6d9e0 1px, transparent 1.1px);
  background-size: 14px 14px;
}

.container-top-dot {
  position: absolute;
  left: 50%;
  top: 0;
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #4d53e8;
  transform: translate(-50%, -50%);
  pointer-events: none;
}

.container-body-port {
  position: absolute;
  top: calc(36px + (100% - 36px) / 2);
  z-index: 2;
  box-sizing: border-box;
  width: 7px;
  height: 7px;
  padding: 0;
  border: none;
  border-radius: 50%;
  background: #4d53e8;
  transform: translate(-50%, -50%);
}

.container-body-port.start {
  left: 0;
  display: grid;
  place-items: center;
  cursor: crosshair;
  transition: width 0.12s ease, height 0.12s ease, background-color 0.12s ease, border-color 0.12s ease, box-shadow 0.12s ease, transform 0.12s ease;
}

.container-body-port.start::before {
  content: '';
  position: absolute;
  inset: -9px;
  border-radius: 50%;
}

.container-body-port.start svg {
  width: 10px;
  height: 10px;
  fill: none;
  stroke: #4d53e8;
  stroke-width: 1.8;
  stroke-linecap: round;
  opacity: 0;
  pointer-events: none;
  transition: opacity 0.12s ease;
}

.container-body-port.start:hover {
  width: 18px;
  height: 18px;
  border: 1px solid #c8d7f0;
  background: #fff;
  box-shadow: 0 2px 6px rgba(16, 24, 40, 0.14);
  transform: translate(-50%, -50%);
}

.container-body-port.start:hover svg {
  opacity: 1;
}

.container-body-port.end {
  left: 100%;
  cursor: default;
  transition: transform 0.12s ease, box-shadow 0.12s ease;
}

.container-body-port.end.linked {
  box-shadow: 0 0 0 3px rgba(77, 83, 232, 0.18);
}

.container-body-port.end.drop-target {
  background: #4d53e8;
  box-shadow: 0 0 0 5px rgba(77, 83, 232, 0.22);
  transform: translate(-50%, -50%) scale(1.55);
}

.body-end-edge .edge-delete {
  opacity: 0;
  pointer-events: none;
  transition: opacity 0.12s ease;
}

.body-end-edge:hover .edge-delete {
  opacity: 1;
  pointer-events: auto;
}

.container-resize-edge {
  position: absolute;
  z-index: 4;
}

.container-resize-edge.n {
  top: -4px;
  right: 18px;
  left: 18px;
  height: 8px;
  cursor: ns-resize;
}

.container-resize-edge.e {
  top: 18px;
  right: -4px;
  bottom: 18px;
  width: 8px;
  cursor: ew-resize;
}

.container-resize-edge.s {
  right: 18px;
  bottom: -4px;
  left: 18px;
  height: 8px;
  cursor: ns-resize;
}

.container-resize-edge.w {
  top: 18px;
  bottom: 18px;
  left: -4px;
  width: 8px;
  cursor: ew-resize;
}

.container-resize-corner {
  position: absolute;
  z-index: 6;
  width: 22px;
  height: 22px;
  pointer-events: auto;
  touch-action: none;
}

.container-resize-corner.nw {
  top: -5px;
  left: -5px;
  cursor: nwse-resize;
}

.container-resize-corner.ne {
  top: -5px;
  right: -5px;
  cursor: nesw-resize;
}

.container-resize-corner.se {
  right: -5px;
  bottom: -5px;
  cursor: nwse-resize;
}

.container-resize-corner.sw {
  bottom: -5px;
  left: -5px;
  cursor: nesw-resize;
}

.container-resize-corner::after {
  content: '';
  position: absolute;
  width: 9px;
  height: 9px;
  opacity: 0;
  transition: opacity 0.15s ease, border-color 0.15s ease;
}

.container-resize-corner.nw::after {
  top: 4px;
  left: 4px;
  border-top: 2px solid #98a2b3;
  border-left: 2px solid #98a2b3;
  border-radius: 3px 0 0 0;
}

.container-resize-corner.ne::after {
  top: 4px;
  right: 4px;
  border-top: 2px solid #98a2b3;
  border-right: 2px solid #98a2b3;
  border-radius: 0 3px 0 0;
}

.container-resize-corner.se::after {
  right: 4px;
  bottom: 4px;
  border-right: 2px solid #98a2b3;
  border-bottom: 2px solid #98a2b3;
  border-radius: 0 0 3px 0;
}

.container-resize-corner.sw::after {
  bottom: 4px;
  left: 4px;
  border-bottom: 2px solid #98a2b3;
  border-left: 2px solid #98a2b3;
  border-radius: 0 0 0 3px;
}

.container-frame-overlay {
  position: absolute;
  top: 0;
  left: 0;
  z-index: 5;
  pointer-events: none;
}

.container-frame-overlay .container-resize-edge,
.container-frame-overlay .container-resize-corner {
  pointer-events: auto;
}

.container-frame-overlay.selected .container-resize-corner::after,
.container-frame-overlay .container-resize-corner:hover::after {
  border-color: #4d53e8;
  opacity: 1;
}

.node-run-bar {
  position: absolute;
  top: 0;
  left: 12px;
  right: 12px;
  height: 2px;
  border-radius: 0 0 2px 2px;
}

.node-run-bar.run-completed { background: #0f9964; }
.node-run-bar.run-failed { background: #e5484d; }
.node-run-bar.run-cancelled { background: #94a3b8; }

.port {
  position: absolute;
  z-index: 3;
  box-sizing: border-box;
  width: 7px;
  height: 7px;
  padding: 0;
  border: none;
  border-radius: 50%;
  background: #4d53e8;
  touch-action: none;
}

.port::before {
  content: '';
  position: absolute;
  inset: -9px;
  border-radius: 50%;
}

.port-in {
  left: 0;
  top: 50%;
  transform: translate(-50%, -50%);
  pointer-events: none;
}

.port-out {
  --port-color: #4d53e8;
  right: 0;
  background: var(--port-color);
  transform: translate(50%, -50%);
  cursor: crosshair;
  transition: width 0.12s ease, height 0.12s ease, background-color 0.15s ease, border-color 0.15s ease, transform 0.12s ease, box-shadow 0.12s ease;
}

.port-out::after {
  content: '+';
  position: absolute;
  inset: 0;
  display: grid;
  place-items: center;
  color: var(--port-color);
  font-size: 12px;
  font-weight: 600;
  line-height: 1;
  opacity: 0;
  pointer-events: none;
  transition: opacity 0.12s ease;
}

.port-out.true { --port-color: #0f9964; }
.port-out.false { --port-color: #d9860a; }

.port-out:hover {
  width: 16px;
  height: 16px;
  border: 1px solid var(--port-color);
  background: #fff;
  box-shadow: 0 2px 6px rgba(16, 24, 40, 0.14);
  transform: translate(50%, -50%);
}

.port-out:hover::after {
  opacity: 1;
}

.canvas-viewport.connecting .port-out {
  box-shadow: 0 0 0 4px rgba(77, 83, 232, 0.14);
  transform: translate(50%, -50%);
}

.port-in.linked {
  border-color: #4d53e8;
  background: #4d53e8;
}

.port-out.linked {
  background: var(--port-color);
}
.port-out.linked.true {
  --port-color: #0f9964;
}
.port-out.linked.false {
  --port-color: #d9860a;
}

.port-body-link {
  left: 50%;
  bottom: 0;
  top: auto;
  transform: translate(-50%, 50%);
  pointer-events: none;
}

.node-card:hover .port-out {
  box-shadow: 0 0 0 4px rgba(77, 83, 232, 0.1);
}

.node-card:hover .port-out:hover {
  transform: translate(50%, -50%);
  box-shadow: 0 2px 6px rgba(16, 24, 40, 0.14);
}

.port-add {
  position: absolute;
  right: -26px;
  z-index: 4;
  width: 18px;
  height: 18px;
  display: grid;
  place-items: center;
  padding: 0;
  border: 1px solid #c8d7f0;
  border-radius: 50%;
  background: #fff;
  color: #4d53e8;
  font-size: 14px;
  line-height: 1;
  cursor: pointer;
  opacity: 0;
  pointer-events: none;
  transform: translateY(-50%);
  transition: opacity 0.15s ease, background-color 0.15s ease, border-color 0.15s ease, width 0.15s ease, height 0.15s ease, right 0.15s ease, font-size 0.15s ease;
}

.node-card:hover .port-add {
  opacity: 1;
  pointer-events: auto;
}

/* Selected node: enlarge the add-node handle by 1/3 (18px → 24px). */
.node-card.active .port-add {
  width: 24px;
  height: 24px;
  right: -32px;
  font-size: calc(14px * 4 / 3);
}

.port-add:hover {
  border-color: #4d53e8;
  background: #eef0ff;
}

.port-add.true { color: #0f9964; border-color: #9edcbc; }
.port-add.false { color: #d9860a; border-color: #f2cf9a; }

.canvas-toolbar {
  position: absolute;
  bottom: 16px;
  left: 50%;
  z-index: 6;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: center;
  gap: 8px;
  max-width: calc(100% - 24px);
  transform: translateX(-50%);
  pointer-events: none;
}

.toolbar-pill {
  pointer-events: auto;
  display: flex;
  align-items: center;
  gap: 1px;
  height: 40px;
  padding: 0 5px;
  border: 1px solid #e6ebf5;
  border-radius: 10px;
  background: #fff;
  box-shadow: 0 8px 24px rgba(16, 38, 84, 0.1);
}

.toolbar-actions {
  gap: 4px;
}

.tb-btn {
  width: 30px;
  height: 30px;
  display: grid;
  place-items: center;
  padding: 0;
  border: none;
  border-radius: 7px;
  background: transparent;
  color: #5f6f85;
  font-size: 16px;
  line-height: 1;
  cursor: pointer;
  transition: background-color 0.12s ease, color 0.12s ease;
}

.tb-btn svg {
  width: 16px;
  height: 16px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.9;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.tb-btn:hover:not(:disabled) {
  background: #f2f5fb;
  color: #17233d;
}

.tb-btn:disabled {
  opacity: 0.32;
  cursor: not-allowed;
}

.tb-btn.active {
  background: #eef0ff;
  color: #4d53e8;
}

.tb-divider {
  width: 1px;
  height: 18px;
  margin: 0 4px;
  background: #edf1f7;
}

.tb-zoom {
  min-width: 48px;
  height: 30px;
  padding: 0 2px;
  border: none;
  border-radius: 7px;
  background: transparent;
  color: #17233d;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
}

.tb-zoom:hover {
  background: #f2f5fb;
}

.tb-primary,
.tb-run {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 30px;
  padding: 0 12px;
  border: none;
  border-radius: 7px;
  font-size: 13px;
  font-weight: 600;
  white-space: nowrap;
  cursor: pointer;
  transition: filter 0.12s ease;
}

.tb-primary svg,
.tb-run svg {
  width: 14px;
  height: 14px;
  fill: none;
  stroke: currentColor;
  stroke-width: 2;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.tb-primary {
  background: #eef0ff;
  color: #4d53e8;
}

.tb-primary:hover {
  background: #e3e6ff;
}

.tb-run {
  background: #12b76a;
  color: #fff;
}

.tb-run:hover:not(:disabled) {
  filter: brightness(0.95);
}

.tb-run:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.line-add-menu {
  position: absolute;
  z-index: 8;
  width: 150px;
  max-height: min(420px, 60vh);
  overflow-y: auto;
  padding: 6px;
  border: 1px solid #e3e9f4;
  border-radius: 10px;
  background: #fff;
  box-shadow: 0 10px 30px rgba(16, 38, 84, 0.14);
  transform: translateX(-50%);
}

.line-add-title {
  padding: 4px 8px 6px;
  color: #8a94a6;
  font-size: 11px;
  font-weight: 600;
}

.line-add-option {
  width: 100%;
  padding: 6px 8px;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: #24324a;
  font-size: 12px;
  text-align: left;
  cursor: pointer;
}

.line-add-option:hover {
  background: #eef2ff;
  color: #4d53e8;
}

.canvas-hint {
  position: absolute;
  top: 14px;
  left: 50%;
  z-index: 4;
  max-width: 44%;
  padding: 5px 12px;
  overflow: hidden;
  border: 1px solid rgba(230, 235, 245, 0.9);
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.9);
  color: #8a94a6;
  font-size: 11.5px;
  text-overflow: ellipsis;
  white-space: nowrap;
  pointer-events: none;
  transform: translateX(-50%);
}

.canvas-hint.connect-hint {
  border-color: rgba(77, 83, 232, 0.28);
  background: #eef0ff;
  color: #4d53e8;
  font-weight: 600;
}

.canvas-loading {
  position: absolute;
  inset: 0;
  z-index: 9;
  display: grid;
  place-items: center;
  background: rgba(251, 252, 255, 0.72);
  backdrop-filter: blur(2px);
}

.minimap {
  position: absolute;
  top: 16px;
  right: 16px;
  z-index: 6;
  width: 196px;
  overflow: hidden;
  border: 1px solid #e6ebf5;
  border-radius: 10px;
  background: #fff;
  box-shadow: 0 8px 24px rgba(16, 38, 84, 0.1);
}

.minimap-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  height: 30px;
  padding: 0 6px 0 10px;
  border-bottom: 1px solid #f0f3f9;
  color: #7a8797;
  font-size: 11px;
  font-weight: 600;
}

.minimap-close {
  width: 20px;
  height: 20px;
  display: grid;
  place-items: center;
  padding: 0;
  border: none;
  border-radius: 5px;
  background: transparent;
  color: #98a2b3;
  font-size: 15px;
  line-height: 1;
  cursor: pointer;
}

.minimap-close:hover {
  background: #f2f5fb;
  color: #17233d;
}

.minimap-svg {
  display: block;
  width: 184px;
  height: 112px;
  margin: 6px;
  cursor: grab;
  touch-action: none;
}

.minimap-svg:active {
  cursor: grabbing;
}

.minimap-edge {
  fill: none;
  stroke: #b9bdf1;
  stroke-width: 1;
}

.minimap-edge.true { stroke: #9edcbc; }
.minimap-edge.false { stroke: #f2cf9a; }

.minimap-node {
  fill: #c9cdf7;
}

.minimap-node.mm-start, .minimap-node.mm-input { fill: #a9e0c2; }
.minimap-node.mm-end { fill: #f6b7bb; }
.minimap-node.mm-llm { fill: #b9bdf1; }
.minimap-node.mm-tool { fill: #a9def6; }
.minimap-node.mm-condition { fill: #f3d19a; }
.minimap-node.mm-variable { fill: #cfc2f5; }
.minimap-node.mm-parallel { fill: #a9e6df; }
.minimap-node.mm-break, .minimap-node.mm-continue { fill: #a9e6df; }
.minimap-node.mm-frame {
  fill: rgba(0, 178, 178, 0.1);
  stroke: rgba(0, 178, 178, 0.4);
  stroke-width: 0.5;
}

.minimap-viewport {
  fill: rgba(77, 83, 232, 0.08);
  stroke: #4d53e8;
  stroke-width: 1.2;
}

.side-panel {
  position: relative;
  flex: 0 0 360px;
  width: 360px;
  min-width: 360px;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  border-left: 1px solid rgba(6, 7, 9, 0.12);
  background: #fcfcff;
}

.side-panel-head {
  flex: 0 0 auto;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  min-height: 64px;
  padding: 0 14px 0 16px;
  border-bottom: 1px solid rgba(6, 7, 9, 0.08);
  background: #fcfcff;
}

.side-panel-resize-handle {
  position: absolute;
  top: 0;
  bottom: 0;
  left: 0;
  z-index: 8;
  width: 5px;
  cursor: col-resize;
}

.side-panel-resize-handle:hover {
  background: rgba(81, 71, 255, 0.12);
}

.side-panel-head.node-panel-head {
  flex-direction: column;
  align-items: stretch;
  gap: 0;
  min-height: 0;
  height: auto;
  padding: 0;
  border-bottom: 1px solid #e5e6eb;
  background: #fcfcff;
}

.node-head-title-row {
  display: flex;
  align-items: center;
  padding: 12px 10px 8px 12px;
  background: linear-gradient(180deg, var(--node-head-tint, #fcfcff) 0%, #fcfcff 100%);
}

.node-head-title-row .panel-head-icon {
  flex: 0 0 auto;
  width: 24px;
  height: 24px;
  margin-right: 8px;
  border-radius: 4px;
}

.node-head-title-copy {
  display: flex;
  align-items: center;
  gap: 8px;
  flex: 1;
  min-width: 0;
}

.node-title-text {
  min-width: 0;
  overflow: hidden;
  color: #1d2129;
  font-size: 16px;
  font-weight: 500;
  line-height: 22px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.node-head-extra-icons {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: #86909c;
}

.node-head-extra-icons svg {
  width: 14px;
  height: 14px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.3;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.node-head-title-row .panel-head-icon svg {
  width: 14px;
  height: 14px;
}

.node-title-input {
  flex: 1;
  min-width: 0;
  height: 22px;
  padding: 0;
  border: none;
  outline: none;
  background: transparent;
  color: #000;
  font-size: 16px;
  font-weight: 500;
  line-height: 22px;
}

.node-title-input::placeholder {
  color: rgba(28, 29, 35, 0.35);
}

.node-head-actions {
  display: flex;
  align-items: center;
  gap: 4px;
  flex: 0 0 auto;
  margin-left: 8px;
}

.panel-icon-btn {
  width: 24px;
  height: 24px;
  display: grid;
  place-items: center;
  padding: 0;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: rgba(6, 7, 9, 0.5);
  cursor: pointer;
}

.panel-icon-btn:hover {
  background: rgba(6, 7, 9, 0.04);
  color: rgba(6, 7, 9, 0.82);
}

.panel-icon-btn svg {
  width: 16px;
  height: 16px;
  fill: currentColor;
}

.node-head-description {
  padding: 0 12px 10px;
  background: #fcfcff;
}

.node-desc-input {
  display: block;
  width: 100%;
  min-height: 18px;
  padding: 0;
  border: none;
  outline: none;
  resize: none;
  background: transparent;
  color: rgba(6, 7, 9, 0.55);
  font-family: inherit;
  font-size: 12px;
  line-height: 18px;
  overflow: hidden;
  field-sizing: content;
}

.node-desc-input:hover {
  color: rgba(6, 7, 9, 0.82);
}

.node-desc-input:focus {
  color: rgba(6, 7, 9, 0.82);
}

.node-desc-input::placeholder {
  color: transparent;
}

.node-desc-input:hover::placeholder,
.node-desc-input:focus::placeholder {
  color: rgba(28, 29, 35, 0.35);
}

.panel-heading {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.panel-head-icon {
  flex: 0 0 auto;
  width: 34px;
  height: 34px;
  display: grid;
  place-items: center;
  border-radius: 9px;
  background: var(--node-tint, #eef0ff);
  color: var(--node-accent, #4d53e8);
}

.panel-head-icon svg {
  width: 17px;
  height: 17px;
  fill: none;
  stroke: currentColor;
  stroke-width: 2;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.panel-head-copy {
  min-width: 0;
}

.panel-close {
  flex: 0 0 auto;
  width: 24px;
  height: 24px;
  display: grid;
  place-items: center;
  padding: 0;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: rgba(6, 7, 9, 0.65);
  font-size: 18px;
  line-height: 1;
  cursor: pointer;
}

.panel-close svg {
  width: 16px;
  height: 16px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.6;
  stroke-linecap: round;
}

.panel-close:hover {
  background: rgba(6, 7, 9, 0.04);
  color: rgba(6, 7, 9, 0.82);
}

.panel-tabs {
  flex: 0 0 auto;
  display: flex;
  align-items: center;
  gap: 16px;
  height: 38px;
  padding: 0 12px;
  border-bottom: 1px solid rgba(6, 7, 9, 0.08);
  background: #fcfcff;
}

.panel-tabs button {
  height: 38px;
  padding: 0;
  border: none;
  border-bottom: 2px solid transparent;
  background: transparent;
  color: rgba(6, 7, 9, 0.5);
  font-size: 12px;
  font-weight: 400;
  cursor: pointer;
}

.panel-tabs button:hover {
  color: rgba(6, 7, 9, 0.82);
}

.panel-tabs button.active {
  border-bottom-color: #4e40e5;
  color: #4e40e5;
  font-weight: 500;
}

.side-panel-body {
  flex: 1;
  min-height: 0;
  overflow: auto;
  padding: 16px;
  scrollbar-width: thin;
  scrollbar-color: #c8d7f0 transparent;
}

.side-panel-body.is-node-panel {
  padding: 0;
  background: #fcfcff;
}

.panel-footer {
  flex: 0 0 auto;
  padding: 12px 16px;
  border-top: 1px solid #f0f3f9;
  background: #fff;
}

.panel-title {
  overflow: hidden;
  color: #17233d;
  font-size: 15px;
  font-weight: 600;
  line-height: 1.3;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.panel-subtitle {
  margin-top: 2px;
  overflow: hidden;
  color: #98a2b3;
  font-size: 11.5px;
  line-height: 1.4;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.panel-form :deep(.n-form-item) {
  margin-bottom: 12px;
}

.panel-actions {
  margin-top: 16px;
}

.section-title {
  margin: 12px 0 6px;
  color: #5f6f85;
  font-size: 12px;
  font-weight: 600;
}

.config-block {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-bottom: 8px;
  padding: 8px;
  border: 1px solid #edf1f7;
  border-radius: 8px;
}

.inline-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.option-row { margin-bottom: 6px; }

.flex-1 { flex: 1; }
.full { width: 100%; }

.info-stats {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
  margin-top: 6px;
}

.info-stat {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 10px;
  border: 1px solid #edf1f7;
  border-radius: 8px;
  background: #fbfcff;
}

.info-stat span {
  color: #17233d;
  font-size: 18px;
  font-weight: 600;
  line-height: 1.2;
}

.info-stat em {
  color: #7a8797;
  font-size: 11px;
  font-style: normal;
}

.panel-hint {
  margin-top: 12px;
  padding: 10px;
  border-radius: 8px;
  background: #f6f9ff;
  color: #5f6f85;
  font-size: 12px;
  line-height: 1.55;
  word-break: break-all;
}

.test-field {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin-bottom: 10px;
}

.test-label {
  color: #475467;
  font-size: 12px;
}

.result-box {
  margin-top: 12px;
  border-top: 1px solid #edf1f7;
  padding-top: 8px;
}

.result-json {
  margin: 0;
  max-height: 260px;
  overflow: auto;
  padding: 10px;
  border-radius: 8px;
  background: #0f1f45;
  color: #e2e8f0;
  font-size: 11px;
  line-height: 1.5;
}

.node-result {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 4px 0;
  font-size: 12px;
}

.node-result-title { flex: 1; }
.node-result-duration { color: #94a3b8; }

.version-row {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 0;
  border-bottom: 1px solid #f3f6fb;
  font-size: 12px;
}

.version-name { flex: 1; }
.version-time { color: #94a3b8; font-size: 11px; }

.empty-panel {
  padding: 24px 0;
  color: #8692aa;
  font-size: 13px;
  text-align: center;
}

@media (max-width: 1180px) {
  .canvas-hint {
    display: none;
  }
}

@media (max-width: 900px) {
  .editor-head {
    flex-wrap: wrap;
  }

  .node-palette {
    top: 12px;
    left: 12px;
    bottom: 12px;
    width: 240px;
    max-height: none;
    border-radius: 12px;
  }

  .minimap {
    display: none;
  }

  .side-panel {
    position: absolute;
    top: 12px;
    right: 12px;
    bottom: 12px;
    z-index: 9;
    width: 360px;
    max-width: calc(100% - 24px);
    border: 1px solid #e6ebf5;
    border-radius: 12px;
    box-shadow: 0 18px 50px rgba(16, 38, 84, 0.16);
  }

  .canvas-toolbar {
    bottom: 12px;
  }
}

@media (max-width: 640px) {
  .dag-editor {
    height: auto;
    overflow: visible;
  }

  .workspace {
    min-height: 620px;
  }

  .head-actions {
    width: 100%;
  }

  .title {
    max-width: 58vw;
  }

  .canvas-toolbar {
    width: calc(100% - 24px);
  }

  .toolbar-pill {
    height: 38px;
  }

  .side-panel {
    top: auto;
    left: 12px;
    right: 12px;
    bottom: 12px;
    width: auto;
    max-height: 74%;
  }
}
.rename-dialog {
  width: 360px;
  max-width: calc(100vw - 32px);
  padding: 20px;
  border-radius: 10px;
  background: #fff;
  box-shadow: 0 18px 50px rgba(16, 38, 84, 0.2);
}
.rename-dialog-title {
  margin-bottom: 12px;
  color: #1d2129;
  font-size: 15px;
  font-weight: 600;
}
.rename-dialog-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 14px;
}

.share-dialog {
  width: 460px;
  max-width: calc(100vw - 32px);
  padding: 20px;
  border-radius: 10px;
  background: #fff;
  box-shadow: 0 18px 50px rgba(16, 38, 84, 0.2);
}

.share-dialog-title {
  margin-bottom: 8px;
  color: #1d2129;
  font-size: 15px;
  font-weight: 600;
}

.share-dialog-hint {
  margin-bottom: 12px;
  color: #86909c;
  font-size: 12px;
  line-height: 18px;
}

.share-dialog-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.share-dialog-row .n-input {
  flex: 1;
  min-width: 0;
}

.share-dialog-loading {
  display: flex;
  align-items: center;
  gap: 10px;
  min-height: 64px;
  color: #86909c;
  font-size: 12px;
}

.share-dialog-meta {
  margin-top: 8px;
  color: #86909c;
  font-size: 11px;
}

.share-dialog-error {
  color: #d03050;
}

/* ---- Dark theme node styling ----
   Light pastel/--node-tint values are meant for the light canvas. In dark
   mode derive header gradients from each node's accent so cards, frames and
   side-panel headers keep readable contrast instead of showing pale strips. */
html.dark .node-card,
html.dark .node-card.unified-node-card,
html.dark .node-card.container-node-card {
  border-color: #354359;
  background: linear-gradient(180deg, var(--node-tint-dark, #26364a) 0px, var(--node-tint-dark, #26364a) 14px, #192333 40px);
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.28), 0 6px 16px rgba(0, 0, 0, 0.24);
}

html.dark .node-card:hover,
html.dark .node-card.unified-node-card:hover,
html.dark .node-card.container-node-card:hover {
  border-color: #4a5a72;
  box-shadow: 0 2px 6px rgba(0, 0, 0, 0.35), 0 10px 24px rgba(0, 0, 0, 0.3);
}

html.dark .node-card.active,
html.dark .node-card.unified-node-card.active,
html.dark .node-card.container-node-card.active {
  border-color: #6f77ff;
  box-shadow: 0 0 0 3px rgba(111, 119, 255, 0.22), 0 10px 24px rgba(0, 0, 0, 0.32);
}

html.dark .node-card.node-llm .cn-icon {
  background: #4b5563;
}

html.dark .cn-title {
  color: #e7edf7;
}

html.dark .cn-label,
html.dark .cn-placeholder,
html.dark .cn-desc {
  color: #aebdd1;
}

html.dark .cn-pill.param,
html.dark .cn-pill.variable,
html.dark .cn-pill.input {
  background: #1e2b3d;
  color: #e7edf7;
}

html.dark .cn-pill.input {
  color: #ffb286;
}

html.dark .cn-pill.variable svg,
html.dark .cn-pill.input svg {
  color: #aebdd1;
}

html.dark .cn-pill-type {
  color: #8b9bb2;
}

html.dark .cn-pill.condition {
  border-color: #354359;
  background: #1e2b3d;
  color: #e7edf7;
}

html.dark .cn-condition-empty {
  border-color: #354359;
  background: #1e2b3d;
}

html.dark .node-card .cn-icon-btn {
  color: #aebdd1;
}

html.dark .node-card .cn-icon-btn:hover {
  background: rgba(255, 255, 255, 0.08);
  color: #e7edf7;
}

html.dark .container-frame {
  border-color: #354359;
  background: #192333;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.3), 0 8px 20px rgba(0, 0, 0, 0.24);
}

html.dark .container-frame.active {
  border-color: #6f77ff;
}

html.dark .container-frame.selected {
  border-color: #6f77ff;
  box-shadow: 0 0 0 3px rgba(111, 119, 255, 0.24), 0 10px 24px rgba(0, 0, 0, 0.32);
}

html.dark .container-frame-head {
  background: linear-gradient(180deg, var(--node-tint-dark, #123d4f) 0%, #192333 100%);
}

html.dark .container-frame-title {
  color: #e7edf7;
}

html.dark .container-frame-info {
  color: #aebdd1;
}

html.dark .container-frame-add {
  border-color: #354359;
  background: #1e2b3d;
  color: #9ab9ff;
}

html.dark .container-frame-add:hover {
  border-color: #4a5a72;
  background: #26364a;
}

html.dark .container-frame-paper {
  border-color: #2a3a52;
  background-color: #1e2b3d;
  background-image: radial-gradient(#2f4259 1px, transparent 1.1px);
}

html.dark .container-body-port.start:hover {
  border-color: #4d53e8;
  background: #26364a;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.35);
}

html.dark .container-body-port.start svg {
  stroke: #9ab9ff;
}

html.dark .node-head-title-row {
  background: linear-gradient(180deg, var(--node-tint-dark, #26364a) 0%, #192333 100%);
}

html.dark .panel-head-icon {
  background: #26364a;
  color: #e7edf7;
}

html.dark .node-head-description {
  background: #192333;
}

</style>
