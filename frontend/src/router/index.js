import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '../stores/auth.js'

const routes = [
  {
    path: '/login',
    name: 'Login',
    component: () => import('../views/LoginView.vue'),
    meta: { public: true },
  },
  {
    path: '/',
    name: 'Home',
    component: () => import('../views/HomeView.vue'),
    meta: { public: true },
  },
  {
    path: '/build',
    name: 'CourseBuilder',
    component: () => import('../views/CourseBuilderView.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/courses/:id',
    name: 'CourseDetail',
    component: () => import('../views/CourseDetailView.vue'),
    meta: { public: true },
  },
  {
    path: '/admin',
    name: 'Admin',
    component: () => import('../views/AdminView.vue'),
    meta: { requiresAuth: true, requiresAdmin: true },
  },
  {
    path: '/admin/eval',
    name: 'Eval',
    component: () => import('../views/EvalView.vue'),
    meta: { requiresAuth: true, requiresAdmin: true },
  },
  {
    path: '/admin/eval/runs/:id',
    name: 'EvalRun',
    component: () => import('../views/EvalRunView.vue'),
    meta: { requiresAuth: true, requiresAdmin: true },
  },
  {
    path: '/cost',
    name: 'Cost',
    component: () => import('../views/CostView.vue'),
    meta: { public: true },
  },
  {
    path: '/how-it-works',
    name: 'HowItWorks',
    component: () => import('../views/HowItWorksView.vue'),
    meta: { public: true },
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

router.beforeEach(async (to) => {
  const authStore = useAuthStore()

  // On the first navigation of a session, validate any stored token against
  // the server. This catches expired JWTs and clears stale localStorage state,
  // which is the main cause of direct-link auth failures after Fly cold starts.
  if (!authStore.initialized) {
    await authStore.fetchMe()
  }

  if (to.meta.public) return true

  if (to.meta.requiresAuth && !authStore.isAuthenticated) {
    return { name: 'Login', query: { redirect: to.fullPath } }
  }

  if (to.meta.requiresAdmin && !authStore.user?.is_admin) {
    return { name: 'Home' }
  }

  return true
})

export default router
