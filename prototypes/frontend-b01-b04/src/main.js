import { createApp } from 'vue'
import App from './App.vue'
import './styles/base.css'

// 应用入口只负责挂载根组件和全局样式，业务状态放在各自组件中维护。
createApp(App).mount('#app')
