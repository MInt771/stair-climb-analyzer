<script setup lang="ts">
import { ref, onMounted } from "vue";
import { http } from "@/utils/http";
import { ElMessage, ElMessageBox } from "element-plus";

defineOptions({ name: "History" });

const period = ref("all");
const workouts = ref<any[]>([]);
const loading = ref(false);

async function fetch() {
  loading.value = true;
  try {
    workouts.value = await http.get<any[]>(`/api/workouts?period=${period.value}`);
  } catch { ElMessage.error("加载失败"); }
  loading.value = false;
}

onMounted(fetch);

function fmtTime(s: number) {
  const m = Math.floor(s / 60);
  return `${m}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
}

async function deleteWorkout(id: number) {
  try {
    await ElMessageBox.confirm("确定删除这条记录？", "确认", { type: "warning" });
    await http.delete(`/api/workouts/${id}`);
    ElMessage.success("已删除");
    fetch();
  } catch {}
}
</script>

<template>
  <div>
    <h2 class="page-title">历史记录</h2>
    <p class="page-subtitle">查看和管理所有训练记录</p>

    <el-radio-group v-model="period" @change="fetch" style="margin-bottom: 16px">
      <el-radio-button value="all">全部</el-radio-button>
      <el-radio-button value="week">本周</el-radio-button>
      <el-radio-button value="month">本月</el-radio-button>
    </el-radio-group>

    <el-table :data="workouts" v-loading="loading" stripe style="width: 100%">
      <el-table-column prop="date" label="日期" width="120" />
      <el-table-column prop="total_laps" label="圈数" width="80" />
      <el-table-column prop="total_floors" label="楼层" width="80">
        <template #default="{ row }">
          <span style="color: #00d4aa; font-weight: 600">{{ row.total_floors }}F</span>
        </template>
      </el-table-column>
      <el-table-column label="时间" width="100">
        <template #default="{ row }">{{ fmtTime(row.total_time_s) }}</template>
      </el-table-column>
      <el-table-column label="消耗" width="80">
        <template #default="{ row }">{{ row.total_kcal }} kcal</template>
      </el-table-column>
      <el-table-column label="操作" width="80">
        <template #default="{ row }">
          <el-button type="danger" link size="small" @click="deleteWorkout(row.id)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>
    <el-empty v-if="!loading && !workouts.length" description="暂无记录，快去爬楼吧！" />
  </div>
</template>

<style scoped>
.page-title { margin: 0 0 4px; font-size: 20px; }
.page-subtitle { color: #909399; font-size: 13px; margin: 0 0 24px; }
</style>
