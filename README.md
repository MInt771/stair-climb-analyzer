# Stair Climb Analyzer

基于 Flask + Vue 3 的爬楼训练数据分析平台，支持数据导入、可视化看板、AI 教练对话、用户权限管理。

## 项目结构

```
analyzer/
├── server.py              # Flask 后端（REST API + JWT + SSE 流式对话）
├── requirements.txt       # Python 依赖
├── climb_data.db          # SQLite 数据库（首次运行自动创建）
└── frontend/              # Vue 3 SPA 前端
    ├── src/
    │   ├── views/         # 页面组件
    │   │   ├── login/         # 登录页
    │   │   ├── welcome/       # 数据看板
    │   │   ├── import/        # 数据导入
    │   │   ├── history/       # 历史记录
    │   │   ├── coach/         # AI 教练对话
    │   │   ├── profile/       # 个人设置
    │   │   ├── settings/      # 提示词管理（管理员）
    │   │   └── admin/users/   # 用户管理（管理员）
    │   ├── router/        # 路由配置
    │   ├── store/         # Pinia 状态管理
    │   ├── api/           # API 请求封装
    │   └── utils/         # HTTP 客户端 / 认证工具
    ├── vite.config.ts     # Vite 配置（含 /api 代理）
    └── package.json       # 前端依赖
```

## 技术栈

### 后端
| 组件 | 选型 |
|------|------|
| Web 框架 | Flask 3.x |
| 数据库 | SQLite |
| 认证 | JWT（PyJWT + bcrypt），72 小时过期 |
| AI 引擎 | LangChain，支持 6 家服务商 |
| 串口通信 | PySerial |

### 前端
| 组件 | 选型 |
|------|------|
| 框架 | Vue 3.5（Composition API + TypeScript） |
| 构建工具 | Vite 7 |
| UI 库 | Element Plus 2.x |
| 状态管理 | Pinia 3 |
| 路由 | Vue Router 4 |
| HTTP | Axios（JWT 拦截器 + 自动注入 Token） |
| 图表 | ECharts 6 |
| CSS | Tailwind CSS 4 + SCSS |
| 基础模板 | [pure-admin-thin](https://github.com/pure-admin/vue-pure-admin) v6.2.0 |

## 功能页面

| 页面 | 路由 | 说明 |
|------|------|------|
| 登录 | `/login` | 用户名密码登录，JWT 认证 |
| 数据看板 | `/welcome` | 今日/本周/本月统计卡片 + 14 天趋势图 |
| 导入数据 | `/import` | 串口扫描导入 / CSV 文件拖拽上传 |
| 历史记录 | `/history` | 训练记录表格，支持时间段筛选和删除 |
| **AI 教练** | `/coach` | SSE 流式对话，思考过程折叠，Markdown 渲染 |
| 个人设置 | `/profile` | 身体数据 + LLM API 配置 + 连接测试 |
| 系统设置 | `/settings` | 提示词模板 CRUD（管理员） |
| 用户管理 | `/admin/users` | 用户列表、角色切换、状态管理（管理员） |

### AI 教练对话

参照 ChatGPT / Claude 设计：

- **三种模式**：训练建议 / 饮食建议 / 综合健康
- **SSE 流式输出**：逐字显示，闪烁光标动画
- **思考过程**：推理模型（Kimi K2 等）的 reasoning 内容可折叠
- **预设提问**：一键发送常用问题
- **会话上下文**：自动携带历史消息
- **提示词可配置**：管理员可自定义 System Prompt

### 大模型支持

| 服务商 | 模型示例 |
|--------|----------|
| Anthropic | Claude Opus 4.7 / Sonnet 4.6 |
| OpenAI | GPT-4o / GPT-4.1 |
| DeepSeek | deepseek-chat / deepseek-reasoner |
| Kimi（月之暗面） | kimi-k2.6 |
| 智谱 | GLM-4 / GLM-4V |
| 通义千问 | qwen-max / qwen-plus |

## API 端点

### 认证
| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/auth/register` | 注册 |
| POST | `/api/auth/login` | 登录，返回 JWT |
| GET | `/api/auth/me` | 当前用户信息 |

### 训练数据
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/workouts?period=all\|week\|month` | 训练记录 |
| DELETE | `/api/workouts/<id>` | 删除记录 |
| POST | `/api/import` | 串口导入 |
| POST | `/api/import-file` | CSV 文件导入 |
| GET | `/api/ports` | 扫描串口 |
| GET | `/api/dashboard` | 仪表盘统计 |

### AI / LLM
| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/llm/chat/stream` | SSE 流式对话 |
| GET/POST | `/api/llm/config` | LLM 配置 |
| POST | `/api/llm/test` | 测试连接 |

### 个人设置
| 方法 | 路径 | 说明 |
|------|------|------|
| GET/POST | `/api/profile` | 身体数据 |

### 提示词管理（管理员）
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/prompts` | 模板列表 |
| POST | `/api/prompts` | 新建模板 |
| PUT | `/api/prompts/<id>` | 编辑模板 |
| DELETE | `/api/prompts/<id>` | 删除模板 |

### 用户管理（管理员）
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/users` | 用户列表 |
| PUT | `/api/users/<id>` | 修改角色/状态 |
| DELETE | `/api/users/<id>` | 删除用户 |

## 快速开始

### 环境要求

- Python ≥ 3.10
- Node.js ≥ 20.19
- pnpm ≥ 9

### 1. 启动后端

```bash
cd analyzer
pip install -r requirements.txt
python server.py
# → http://localhost:8088
# 默认管理员：admin / admin123
```

### 2. 启动前端

```bash
cd analyzer/frontend
pnpm install
pnpm dev
# → http://localhost:5173
# Vite 自动代理 /api → localhost:8088
```

### 3. 生产构建

```bash
cd analyzer/frontend
pnpm build
# 产物在 static/dist/，由 Flask 直接托管
```

## 数据流

```
浏览器 (Vue 3 SPA)          Flask :8088
┌──────────────┐     /api/*     ┌──────────────────┐
│ 登录 / JWT认证 │ ◄──────────▶ │ JWT 中间件         │
│ 数据看板       │              │ SQLite 查询        │
│ 历史记录       │              │ 串口数据导入       │
│ AI 教练 (SSE)  │ ◄── stream ─ │ SSE /llm/chat/    │
│ 提示词管理     │              │   stream           │
│ 用户管理       │              │ LangChain 编排     │
└──────────────┘              └──────┬─────────────┘
                                     │
                                     ▼
                              ┌──────────────┐
                              │ LLM APIs      │
                              │ Claude / GPT  │
                              │ Kimi / GLM …  │
                              └──────────────┘
```

## 默认数据

首次启动后端会自动创建数据库并写入：

- **管理员账号**：admin / admin123
- **3 条内置提示词模板**：训练教练、饮食营养师、健康顾问
- 提示词支持 `{profile}` `{total_stats}` `{recent}` `{question}` 占位符

## 开发说明

- 生产环境请通过环境变量 `JWT_SECRET` 覆盖默认密钥
- 前端 HMR 热更新，修改 Vue 代码无需刷新浏览器
- Flask 修改代码需手动重启（非 debug 模式）
- 串口导入需要设备通过 USB 连接电脑

## License

MIT
