<script setup lang="ts">
import { ref } from "vue";
import { http } from "@/utils/http";
import { ElMessage } from "element-plus";

defineOptions({ name: "Import" });

const ports = ref<Array<{ port: string; desc: string }>>([]);
const selectedPort = ref("");
const importLoading = ref(false);
const uploadLoading = ref(false);
const result = ref<any>(null);

async function scanPorts() {
  try {
    const res = await http.get<any>("/api/ports");
    ports.value = res.ports || [];
  } catch { ElMessage.error("扫描端口失败"); }
}

async function importFromDevice() {
  importLoading.value = true; result.value = null;
  try {
    result.value = await http.post<any>("/api/import", { data: { port: selectedPort.value } });
    ElMessage.success(`导入成功！${result.value.total_floors} 层`);
  } catch (e: any) {
    ElMessage.error(e?.error || "导入失败");
  } finally { importLoading.value = false; }
}

async function handleFileUpload(file: any) {
  uploadLoading.value = true; result.value = null;
  const fd = new FormData();
  fd.append("file", file.raw || file);
  try {
    result.value = await http.request<any>("post", "/api/import-file", { data: fd, headers: { "Content-Type": "multipart/form-data" } } as any);
    ElMessage.success(`导入成功！${result.value.total_floors} 层`);
  } catch (e: any) {
    ElMessage.error(e?.error || "导入失败");
  } finally { uploadLoading.value = false; }
}
</script>

<template>
  <div>
    <h2 class="page-title">导入数据</h2>
    <p class="page-subtitle">从 ESP32 设备或 CSV 文件导入训练数据</p>

    <el-row :gutter="24">
      <el-col :span="12">
        <el-card shadow="hover">
          <template #header><strong>📡 串口导入</strong></template>
          <el-select v-model="selectedPort" placeholder="选择端口" style="width: 100%; margin-bottom: 12px">
            <el-option v-for="p in ports" :key="p.port" :label="`${p.port} - ${p.desc}`" :value="p.port" />
          </el-select>
          <el-button @click="scanPorts" style="margin-right: 8px">扫描端口</el-button>
          <el-button type="primary" :loading="importLoading" @click="importFromDevice" :disabled="!selectedPort">
            从 ESP32 导入
          </el-button>
        </el-card>
      </el-col>
      <el-col :span="12">
        <el-card shadow="hover">
          <template #header><strong>📂 文件上传</strong></template>
          <el-upload drag accept=".csv" :auto-upload="false" :on-change="handleFileUpload" :show-file-list="false">
            <div style="padding: 30px 0">
              <el-icon :size="40" style="color: #909399"><i-ep-upload-filled /></el-icon>
              <p style="color: #909399; margin-top: 12px">拖入 workout_log.csv 或点击选择</p>
            </div>
          </el-upload>
          <el-button type="primary" :loading="uploadLoading" @click="() => {}" style="display:none" />
        </el-card>
      </el-col>
    </el-row>

    <el-card v-if="result" shadow="hover" style="margin-top: 20px">
      <template #header><strong>导入结果</strong></template>
      <el-row :gutter="16">
        <el-col :span="6"><div class="r-val">{{ result.laps }}</div><div class="r-lbl">圈数</div></el-col>
        <el-col :span="6"><div class="r-val">{{ result.total_floors }}</div><div class="r-lbl">楼层</div></el-col>
        <el-col :span="6"><div class="r-val">{{ result.total_kcal }}</div><div class="r-lbl">kcal</div></el-col>
        <el-col :span="6"><div class="r-val">{{ result.date }}</div><div class="r-lbl">日期</div></el-col>
      </el-row>
    </el-card>
  </div>
</template>

<style scoped>
.page-title { margin: 0 0 4px; font-size: 20px; }
.page-subtitle { color: #909399; font-size: 13px; margin: 0 0 24px; }
.r-val { font-size: 24px; font-weight: 700; text-align: center; color: #00d4aa; }
.r-lbl { font-size: 12px; color: #909399; text-align: center; margin-top: 4px; }
</style>
