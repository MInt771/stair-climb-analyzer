const { VITE_HIDE_HOME } = import.meta.env;
const Layout = () => import("@/layout/index.vue");

export default {
  path: "/",
  name: "Home",
  component: Layout,
  redirect: "/welcome",
  meta: {
    icon: "ep/home-filled",
    title: "首页",
    rank: 0
  },
  children: [
    {
      path: "/welcome",
      name: "Welcome",
      component: () => import("@/views/welcome/index.vue"),
      meta: {
        title: "数据看板",
        icon: "ep/data-analysis",
        showLink: VITE_HIDE_HOME === "true" ? false : true
      }
    },
    {
      path: "/import",
      name: "Import",
      component: () => import("@/views/import/index.vue"),
      meta: {
        title: "导入数据",
        icon: "ep/download",
      }
    },
    {
      path: "/history",
      name: "History",
      component: () => import("@/views/history/index.vue"),
      meta: {
        title: "历史记录",
        icon: "ep/document",
      }
    },
    {
      path: "/coach",
      name: "Coach",
      component: () => import("@/views/coach/index.vue"),
      meta: {
        title: "AI 教练",
        icon: "ep/chat-dot-round",
      }
    },
    {
      path: "/profile",
      name: "Profile",
      component: () => import("@/views/profile/index.vue"),
      meta: {
        title: "个人设置",
        icon: "ep/user",
      }
    },
    {
      path: "/settings",
      name: "Settings",
      component: () => import("@/views/settings/index.vue"),
      meta: {
        title: "系统设置",
        icon: "ep/setting",
        roles: ["admin"],
      }
    },
    {
      path: "/admin/users",
      name: "UserManagement",
      component: () => import("@/views/admin/users/index.vue"),
      meta: {
        title: "用户管理",
        icon: "ep/user-filled",
        roles: ["admin"],
      }
    },
  ]
} satisfies RouteConfigsTable;
