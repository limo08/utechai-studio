import LoginModal from '../components/LoginModal.vue'
import type { ProductUiExtension } from './contracts'

const communityProductUi: ProductUiExtension = {
  extensionId: 'utech.community',
  loginModal: LoginModal,
}

export default communityProductUi
