import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { isLoggedIn, getUser } from '../utils'

const routes: RouteRecordRaw[] = [
  {
    path: '/',
    name: 'Home',
    component: () => import('../views/Home.vue'),
  },
  {
    path: '/login',
    name: 'Login',
    component: () => import('../views/Login.vue'),
    meta: { guest: true },
  },
  {
    path: '/register',
    name: 'Register',
    component: () => import('../views/Register.vue'),
    meta: { guest: true },
  },
  {
    path: '/routes',
    name: 'RouteList',
    component: () => import('../views/RouteList.vue'),
  },
  {
    path: '/routes/post',
    name: 'RoutePost',
    component: () => import('../views/RoutePost.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/routes/:id/edit',
    name: 'RouteEdit',
    component: () => import('../views/RoutePost.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/routes/:id',
    name: 'RouteDetail',
    component: () => import('../views/RouteDetail.vue'),
  },
  {
    path: '/products',
    name: 'ProductList',
    component: () => import('../views/ProductList.vue'),
  },
  {
    path: '/products/:id',
    name: 'ProductDetail',
    component: () => import('../views/ProductDetail.vue'),
  },
  {
    path: '/secondhand',
    name: 'SecondhandList',
    component: () => import('../views/SecondhandList.vue'),
  },
  {
    path: '/secondhand/:id',
    name: 'SecondhandDetail',
    component: () => import('../views/SecondhandDetail.vue'),
  },
  {
    path: '/buddy',
    name: 'BuddyList',
    component: () => import('../views/BuddyList.vue'),
  },
  {
    path: '/buddy/:id',
    name: 'BuddyDetail',
    component: () => import('../views/BuddyDetail.vue'),
  },
  {
    path: '/qa',
    name: 'QAList',
    component: () => import('../views/QAList.vue'),
  },
  {
    path: '/qa/post',
    name: 'QAPost',
    component: () => import('../views/QAPost.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/qa/:id/edit',
    name: 'QAEdit',
    component: () => import('../views/QAPost.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/qa/:id',
    name: 'QADetail',
    component: () => import('../views/QADetail.vue'),
  },
  {
    path: '/profile',
    name: 'Profile',
    component: () => import('../views/Profile.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/messages/:userId?',
    name: 'Messages',
    component: () => import('../views/Messages.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/orders',
    name: 'Orders',
    component: () => import('../views/Orders.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/cart',
    name: 'Cart',
    component: () => import('../views/Cart.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/payment/result',
    name: 'PaymentResult',
    component: () => import('../views/PaymentResult.vue'),
  },
  {
    path: '/admin',
    name: 'AdminDashboard',
    component: () => import('../views/admin/Dashboard.vue'),
    meta: { requiresAuth: true, requiresAdmin: true },
  },
  {
    path: '/admin/review',
    name: 'AdminReview',
    component: () => import('../views/admin/Review.vue'),
    meta: { requiresAuth: true, requiresAdmin: true },
  },
  {
    path: '/admin/products',
    name: 'AdminProducts',
    component: () => import('../views/admin/Products.vue'),
    meta: { requiresAuth: true, requiresAdmin: true },
  },
  {
    path: '/admin/users',
    name: 'AdminUsers',
    component: () => import('../views/admin/Users.vue'),
    meta: { requiresAuth: true, requiresAdmin: true },
  },
  {
    path: '/admin/orders',
    name: 'AdminOrders',
    component: () => import('../views/admin/Orders.vue'),
    meta: { requiresAuth: true, requiresAdmin: true },
  },
  {
    path: '/admin/notifications',
    name: 'AdminNotifications',
    component: () => import('../views/admin/Notifications.vue'),
    meta: { requiresAuth: true, requiresAdmin: true },
  },
  {
    path: '/admin/routes',
    name: 'AdminRoutes',
    component: () => import('../views/admin/Routes.vue'),
    meta: { requiresAuth: true, requiresAdmin: true },
  },
  {
    path: '/admin/:pathMatch(.*)*',
    name: 'AdminCatchAll',
    redirect: '/admin',
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

router.beforeEach((to, _from, next) => {
  const loggedIn = isLoggedIn()

  if (to.meta.requiresAuth) {
    if (!loggedIn) {
      next({ name: 'Login', query: { redirect: to.fullPath } })
      return
    }

    if (to.meta.requiresAdmin) {
      const user = getUser()
      if (!user || user.role !== 'admin') {
        next({ name: 'Home' })
        return
      }
    }
  }

  if (to.meta.guest && loggedIn) {
    next({ name: 'Home' })
    return
  }

  next()
})

export default router
