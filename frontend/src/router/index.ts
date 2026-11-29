import { createRouter, createWebHistory } from 'vue-router'

import Overview from '@/views/Overview.vue'
import DelegationView from '@/views/DelegationView.vue'
import WorkbenchView from '@/views/WorkbenchView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'overview', component: Overview },
    { path: '/delegation', name: 'delegation', component: DelegationView },
    { path: '/:moduleKey', name: 'module', component: WorkbenchView, props: true },
  ],
})

export default router
