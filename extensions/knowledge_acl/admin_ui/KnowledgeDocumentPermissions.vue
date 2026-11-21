<template>
  <AclPermissionsPanel
    resource-type="document"
    :resource-id="documentId"
    compact
  />
</template>

<script setup lang="ts">
import AclPermissionsPanel from './AclPermissionsPanel.vue'

defineProps<{ documentId: string }>()
</script>
