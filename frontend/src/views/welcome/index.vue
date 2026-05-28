<script setup lang="ts">
import { ref, onMounted, computed } from "vue";
import { http } from "@/utils/http";

defineOptions({ name: "Dashboard" });

interface DashData {
  today: { floors: number; kcal: number; sessions: number; time_s: number };
  week: { floors: number; kcal: number; sessions: number; time_s: number };
  month: { floors: number; kcal: number; sessions: number; time_s: number };
  daily: Array<{ date: string; floors: number; kcal: number }>;
}

const dashData = ref<DashData | null>(null);
const loading = ref(true);

onMounted(async () => {
  try {
    dashData.value = await http.get<DashData>("/api/dashboard");
  } catch {}
  loading.value = false;
});

function fmtTime(s: number) {
  const m = Math.floor(s / 60);
  return `${m}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
}
</script>

<template>
  <div>
    <h2 class="page-title">数据看板</h2>
    <p class="page-subtitle">爬楼训练数据一览</p>

    <el-row :gutter="16" v-loading="loading">
      <el-col :xs="12" :sm="6" v-for="card in [
        { label: '今日楼层', val: dashData?.today.floors || 0, unit: 'F', color: '#00d4aa' },
        { label: '今日消耗', val: dashData?.today.kcal || 0, unit: 'kcal', color: '#ff9955' },
        { label: '本周训练', val: dashData?.week.sessions || 0, unit: '次', color: '#8b5cf6' },
        { label: '本月楼层', val: dashData?.month.floors || 0, unit: 'F', color: '#3b82f6' },
      ]" :key="card.label">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-val" :style="{ color: card.color }">
            {{ card.val }} <span class="stat-unit">{{ card.unit }}</span>
          </div>
          <div class="stat-label">{{ card.label }}</div>
        </el-card>
      </el-col>
    </el-row>

    <el-card shadow="hover" class="chart-card" style="margin-top: 20px">
      <template #header><strong>30天趋势</strong></template>
      <div v-if="dashData?.daily?.length" class="bar-row">
        <div v-for="d in dashData.daily.slice(-14)" :key="d.date" class="bar-col">
          <div class="bar" :style="{ height: Math.max(4, (d.floors / 50) * 160) + 'px' }" :title="`${d.floors}F`" />
          <div class="bar-label">{{ d.date.slice(5) }}</div>
        </div>
      </div>
      <el-empty v-else description="暂无数据，快去运动吧！" />
    </el-card>
  </div>
</template>

<style scoped>
.page-title { margin: 0 0 4px; font-size: 20px; }
.page-subtitle { color: #909399; font-size: 13px; margin: 0 0 24px; }
.stat-card { text-align: center; border-radius: 10px; }
.stat-val { font-size: 28px; font-weight: 700; }
.stat-unit { font-size: 14px; font-weight: 400; color: #909399; }
.stat-label { font-size: 12px; color: #909399; margin-top: 6px; }
.chart-card { border-radius: 10px; }
.bar-row { display: flex; align-items: flex-end; gap: 6px; height: 180px; padding: 10px 0; }
.bar-col { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: flex-end; height: 100%; }
.bar { width: 100%; max-width: 32px; background: linear-gradient(to top, #00d4aa, #0099cc); border-radius: 4px 4px 0 0; min-height: 4px; transition: height .3s; }
.bar-label { font-size: 10px; color: #909399; margin-top: 6px; transform: rotate(-45deg); white-space: nowrap; }
</style>
