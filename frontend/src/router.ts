import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from './stores/auth'
import AppLayout from './components/AppLayout.vue'
import Login from './pages/Login.vue'
import Register from './pages/Register.vue'
import Dashboard from './pages/Dashboard.vue'
import About from './pages/About.vue'
import TestExecution from './pages/TestExecution.vue'
import TestPlans from './pages/TestPlans.vue'
import TestCases from './pages/TestCases.vue'
import AudioFiles from './pages/AudioFiles.vue'
import SerialDebug from './pages/SerialDebug.vue'
import TestRuns from './pages/TestRuns.vue'
import Users from './pages/Users.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/login', component: Login, meta: { public: true } },
    { path: '/register', component: Register, meta: { public: true } },
    {
      path: '/',
      component: AppLayout,
      children: [
        { path: '', component: Dashboard },
        { path: 'about', component: About },
        { path: 'execute', component: TestExecution },
        { path: 'plans', component: TestPlans },
        { path: 'cases', component: TestCases },
        { path: 'audio', component: AudioFiles },
        { path: 'serial', component: SerialDebug },
        { path: 'runs', component: TestRuns },
        { path: 'users', component: Users, meta: { admin: true } },
      ],
    },
  ],
})

router.beforeEach(async (to) => {
  const auth = useAuthStore()
  if (auth.token && !auth.user) await auth.loadMe()
  if (!to.meta.public && !auth.user) return '/login'
  if (to.meta.admin && auth.user?.role !== 'admin') return '/'
  if (to.meta.public && auth.user) return '/'
})

export default router
