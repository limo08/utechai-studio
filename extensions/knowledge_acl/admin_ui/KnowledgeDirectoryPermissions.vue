<template>
  <n-modal
    :show="show"
    preset="card"
    :title="`目录权限 · ${directoryName || directoryId}`"
    style="width: 960px; max-width: 96vw"
    content-style="max-height: 72vh; overflow-y: auto; padding-right: 4px"
    @update:show="(value: boolean) => emit('update:show', value)"
  >
    <AclPermissionsPanel
      v-if="show"
      resource-type="directory"
      :resource-id="directoryId"
      :resource-name="directoryName"
    />
  </n-modal>
</template>

<script setup lang="ts">
import { NModal } from 'naive-ui'
import AclPermissionsPanel from './AclPermissionsPanel.vue'

defineProps<{
  show: boolean
  directoryId: string
  directoryName?: string
}>()

const emit = defineEmits<{ (event: 'update:show', value: boolean): void }>()
</script>
