<template>
  <div class="app-shell">
    <aside class="app-side">
      <h1 class="app-title">AI 设备故障诊断台</h1>
      <nav class="nav-list">
        <RouterLink v-for="item in navItems" :key="item.path" :to="item.path" class="nav-item">
          {{ item.label }}
        </RouterLink>
      </nav>
    </aside>
    <main class="app-main">
      <header class="app-head">
        <span class="head-desc">AI 根据症候数据推理设备故障根因，支持诊断批次管理与维修方案追踪。</span>
      </header>
      <RouterView :key="$route.path" />
    </main>
  </div>
</template>

<script setup lang="ts">
const navItems = [{ label: "运营概览", path: "/" }, { label: "设备登记", path: "/device" }, { label: "症候字典", path: "/symptom_dict" }, { label: "诊断规则", path: "/diag_rule" }, { label: "故障记录", path: "/fault_log" }, { label: "诊断记录", path: "/diag_log" }, { label: "诊断批次", path: "/diag_batch" }, { label: "维修方案", path: "/repair_plan" }, { label: "备件管理", path: "/spare_part" }, { label: "原因分析", path: "/root_cause" }, { label: "诊断统计", path: "/diag_stat" }, { label: "监测数据", path: "/monitor" }, { label: "预警规则", path: "/alert_rule" }, { label: "归档管理", path: "/archive4" }, { label: "通知模板", path: "/notify_tmpl4" }, { label: "访问控制", path: "/perm_cfg4" }, { label: "操作日志", path: "/dd_op_log" }, { label: "规则版本", path: "/rule_ver4" }, { label: "版本发布", path: "/release_ok" }]
</script>
