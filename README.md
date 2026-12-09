# AI 设备故障诊断台

AI 根据症候数据推理设备故障根因，支持诊断批次管理与维修方案追踪。

界面使用 Vue 3 + Vite + TypeScript，服务使用 FastAPI（Python）。
两边各自独立启动，前端 dev server 已关掉自动打开页面，启动后按终端打印的地址手工打开。

## 目录结构

```text
.
├── frontend/                 Vue 3 + Vite + TypeScript 前端
│   ├── src/views/WorkbenchView.vue|tsx  全部模块共享工作台
│   ├── src/data/modules.ts              18个业务模块配置
│   ├── src/api/              统一请求封装
│   └── vite.config.ts        dev server 配置（open: false）
├── backend/                  FastAPI（Python） 后端
│   ├── app/routers/resource.py  通用查询/导出/登记/动作接口
│   ├── app/services/<key>.py    每个模块独立领域逻辑
│   ├── app/services/base.py     共享服务骨架
│   └── app/store.py          内存数据仓库与示例数据
├── .gitignore
└── docker-compose.yml
```

## 启动

### 后端

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./run.sh
```

健康检查：`curl http://127.0.0.1:8000/api/health`

### 前端

```bash
cd frontend
npm ci
npm run dev
```

前端默认监听 `http://127.0.0.1:5173/`，dev server 不会自动打开浏览器，
需要自己访问。`/api` 由 vite 代理到后端 `http://127.0.0.1:8000`。

## 业务模块

| 模块 | 目录 | 业务对象 | 主要字段 |
| --- | --- | --- | --- |
| 设备登记 | `device` | 设备登记 | 设备编号、设备型号、安装日期 |
| 症候字典 | `symptom_dict` | 症候字典 | 症候名称、关联部件、严重程度 |
| 诊断规则 | `diag_rule` | 诊断规则 | 规则名称、适用设备、触发条件 |
| 故障记录 | `fault_log` | 故障记录 | 故障编号、症候描述、发生时刻 |
| 诊断记录 | `diag_log` | 诊断记录 | 诊断编号、关联故障编号、诊断结论 |
| 诊断批次 | `diag_batch` | 诊断批次 | 批次编号、进入日期、设备范围 |
| 维修方案 | `repair_plan` | 维修方案 | 关联故障、原诊断编号、采用依据、实际建议 |
| 备件管理 | `spare_part` | 备件管理 | 备件编号、备件名称、当前数量 |
| 原因分析 | `root_cause` | 原因分析 | 故障编号、根本原因、影响范围 |
| 诊断统计 | `diag_stat` | 诊断统计 | 统计周期、故障分布、修复率 |
| 监测数据 | `monitor` | 监测数据 | 设备编号、监测指标、当前数值、关联故障编号 |
| 预警规则 | `alert_rule` | 预警规则 | 规则名称、监测指标、阈值 |
| 归档管理 | `archive4` | 归档管理 | 归档编号、归档日期、设备范围 |
| 通知模板 | `notify_tmpl4` | 通知模板 | 模板名称、通知类型、触发条件 |
| 访问控制 | `perm_cfg4` | 访问控制 | 角色名称、模块范围、数据边界 |
| 操作日志 | `dd_op_log` | 操作日志 | 操作用户、操作模块、操作时间 |
| 规则版本 | `rule_ver4` | 规则版本 | 版本编号、生效日期、变更说明 |
| 版本发布 | `release_ok` | 版本发布 | 发布说明、审核人员、回退版本 |

## 约定

- 全部模块共享`frontend/src/views/WorkbenchView.vue|tsx`和一套资源路由。
- 各模块的校验和状态流转位于对应的服务文件中。
- 列表接口统一返回 `{ items, total, page, size }`，动作接口统一返回 `{ ok, message }`。
- 状态流转只允许在 `app/services` 里改，路由层不做业务判断。

## 工作台使用

分类器在本机用带标签的反馈样本构建 TF-IDF 向量，按余弦相似度寻找邻近样本。样本不足或类别分数接近时转人工复核，复核记录会进入后续预测。无需模型密钥。
