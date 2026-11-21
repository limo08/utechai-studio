import type { AdminProductUiExtension } from '@utech-admin-web/product/contracts'
import KnowledgeDirectoryPermissions from './KnowledgeDirectoryPermissions.vue'
import KnowledgeDocumentPermissions from './KnowledgeDocumentPermissions.vue'

const adminProductUiExtension: AdminProductUiExtension = {
  extensionId: 'utech.knowledge_acl',
  productEditionLabel: '企业版',
  productEditionTagType: 'info',
  knowledgeDirectoryPermissions: KnowledgeDirectoryPermissions,
  knowledgeDocumentPermissions: KnowledgeDocumentPermissions,
}

export default adminProductUiExtension
