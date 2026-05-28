<script setup lang="ts">
import { ref, onMounted } from "vue";
import { http } from "@/utils/http";
import { ElMessage } from "element-plus";

defineOptions({ name: "Profile" });

const profile = ref({ height_cm: 170, weight_kg: 65, age: 25, gender: "male", floor_height_m: 4.0 });
const llmConfig = ref({ provider: "moonshot", model: "", api_key: "", base_url: "" });
const testResult = ref("");
const saving = ref(false);

onMounted(async () => {
  try {
    const [p, c] = await Promise.all([
      http.get<any>("/api/profile"),
      http.get<any>("/api/llm/config"),
    ]);
    profile.value = p;
    llmConfig.value = c;
  } catch {}
});

async function saveProfile() {
  saving.value = true;
  try {
    await http.post("/api/profile", { data: profile.value });
    ElMessage.success("设置已保存");
  } catch { ElMessage.error("保存失败"); }
  saving.value = false;
}

async function saveLLM() {
  saving.value = true;
  try {
    await http.post("/api/llm/config", { data: llmConfig.value });
    ElMessage.success("LLM 配置已保存");
  } catch { ElMessage.error("保存失败"); }
  saving.value = false;
}

async function testConnection() {
  try {
    const res = await http.post<any>("/api/llm/test", { data: llmConfig.value });
    testResult.value = res.ok ? "连接成功！" : "失败: " + (res.error || "");
    ElMessage({ type: res.ok ? "success" : "error", message: testResult.value });
  } catch {}
}

function calcBMI() {
  const h = profile.value.height_cm / 100;
  return (profile.value.weight_kg / (h * h)).toFixed(1);
}
</script>

<template>
  <div>
    <h2 class="page-title">个人设置</h2>
    <p class="page-subtitle">管理身体数据和 AI 模型配置</p>

    <el-card shadow="hover" style="margin-bottom: 20px">
      <template #header><strong>身体数据</strong></template>
      <el-form :model="profile" label-width="100px">
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="身高 (cm)">
              <el-input-number v-model="profile.height_cm" :min="100" :max="250" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="体重 (kg)">
              <el-input-number v-model="profile.weight_kg" :min="30" :max="200" :step="0.1" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="年龄">
              <el-input-number v-model="profile.age" :min="10" :max="120" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="性别">
              <el-select v-model="profile.gender">
                <el-option label="男" value="male" />
                <el-option label="女" value="female" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="楼层高度 (m)">
              <el-input-number v-model="profile.floor_height_m" :min="2" :max="10" :step="0.1" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item>
          <el-tag>BMI: {{ calcBMI() }}</el-tag>
          <el-button type="primary" :loading="saving" @click="saveProfile" style="margin-left: 12px">保存身体数据</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <el-card shadow="hover">
      <template #header><strong>大模型 API 设置</strong></template>
      <el-form :model="llmConfig" label-width="120px">
        <el-form-item label="服务商">
          <el-select v-model="llmConfig.provider">
            <el-option label="Anthropic (Claude)" value="anthropic" />
            <el-option label="OpenAI" value="openai" />
            <el-option label="DeepSeek (深度求索)" value="deepseek" />
            <el-option label="Kimi (月之暗面)" value="moonshot" />
            <el-option label="智谱 GLM" value="zhipu" />
            <el-option label="通义千问" value="qwen" />
          </el-select>
        </el-form-item>
        <el-form-item label="模型">
          <el-input v-model="llmConfig.model" placeholder="例如: kimi-k2.6, gpt-4o" />
        </el-form-item>
        <el-form-item label="API 密钥">
          <el-input v-model="llmConfig.api_key" type="password" show-password placeholder="sk-..." />
        </el-form-item>
        <el-form-item label="API 地址">
          <el-input v-model="llmConfig.base_url" placeholder="默认自动填充" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :loading="saving" @click="saveLLM">保存 LLM 配置</el-button>
          <el-button @click="testConnection">测试连接</el-button>
        </el-form-item>
      </el-form>
    </el-card>
  </div>
</template>

<style scoped>
.page-title { margin: 0 0 4px; font-size: 20px; }
.page-subtitle { color: #909399; font-size: 13px; margin: 0 0 24px; }
</style>
