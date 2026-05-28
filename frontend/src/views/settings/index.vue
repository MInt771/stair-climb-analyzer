<script setup lang="ts">
import { ref, onMounted } from "vue";
import { http } from "@/utils/http";
import { ElMessage, ElMessageBox } from "element-plus";

defineOptions({ name: "Settings" });

const prompts = ref<any[]>([]);
const loading = ref(false);
const editorOpen = ref(false);
const editing = ref<any>(null);

const form = ref({ name: "", ptype: "workout", provider: "any", system_prompt: "", user_prompt_template: "{question}", no_system_fallback: "", sort_order: 0, is_active: 1 });

async function fetch() {
  loading.value = true;
  try { prompts.value = await http.get<any[]>("/api/prompts"); } catch {}
  loading.value = false;
}

onMounted(fetch);

function openCreate() {
  editing.value = null;
  form.value = { name: "", ptype: "workout", provider: "any", system_prompt: "", user_prompt_template: "{question}", no_system_fallback: "", sort_order: 0, is_active: 1 };
  editorOpen.value = true;
}

function openEdit(p: any) {
  editing.value = p;
  form.value = { ...p };
  editorOpen.value = true;
}

async function savePrompt() {
  try {
    if (editing.value) {
      await http.put(`/api/prompts/${editing.value.id}`, { data: form.value });
    } else {
      await http.post("/api/prompts", { data: form.value });
    }
    ElMessage.success("保存成功");
    editorOpen.value = false;
    fetch();
  } catch (e: any) { ElMessage.error(e?.error || "保存失败"); }
}

async function deletePrompt(id: number) {
  try {
    await ElMessageBox.confirm("确定删除？", "确认", { type: "warning" });
    await http.delete(`/api/prompts/${id}`);
    ElMessage.success("已删除");
    fetch();
  } catch {}
}
</script>

<template>
  <div>
    <h2 class="page-title">系统设置</h2>
    <p class="page-subtitle">管理 AI 教练提示词模板</p>

    <el-button type="primary" @click="openCreate" style="margin-bottom: 16px">+ 新建模板</el-button>

    <el-table :data="prompts" v-loading="loading" stripe>
      <el-table-column prop="name" label="名称" width="180" />
      <el-table-column prop="ptype" label="类型" width="100">
        <template #default="{ row }">
          <el-tag :type="row.ptype === 'workout' ? 'success' : row.ptype === 'diet' ? 'warning' : 'info'" size="small">
            {{ row.ptype }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="provider" label="适用模型" width="100" />
      <el-table-column prop="is_active" label="状态" width="80">
        <template #default="{ row }">
          <el-tag :type="row.is_active ? 'success' : 'info'" size="small">{{ row.is_active ? '启用' : '禁用' }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="160">
        <template #default="{ row }">
          <el-button link type="primary" size="small" @click="openEdit(row)">编辑</el-button>
          <el-button link type="danger" size="small" @click="deletePrompt(row.id)" v-if="!row.is_builtin">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="editorOpen" :title="editing ? '编辑模板' : '新建模板'" width="700px">
      <el-form :model="form" label-width="120px">
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="名称"><el-input v-model="form.name" /></el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="类型">
              <el-select v-model="form.ptype">
                <el-option label="训练建议" value="workout" />
                <el-option label="饮食建议" value="diet" />
                <el-option label="综合健康" value="general" />
                <el-option label="自定义" value="custom" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="适用模型"><el-input v-model="form.provider" placeholder="any = 全部适用" /></el-form-item>
        <el-form-item label="System Prompt">
          <el-input v-model="form.system_prompt" type="textarea" :rows="6" placeholder="有 system role 的模型使用此提示词" />
        </el-form-item>
        <el-form-item label="用户提示词模板">
          <el-input v-model="form.user_prompt_template" type="textarea" :rows="3" placeholder="默认: {question}" />
        </el-form-item>
        <el-form-item label="无System版本">
          <el-input v-model="form.no_system_fallback" type="textarea" :rows="6" placeholder="Kimi 等不支持 system role 的模型使用" />
        </el-form-item>
        <el-form-item label="排序"><el-input-number v-model="form.sort_order" :min="0" /></el-form-item>
        <el-form-item label="启用"><el-switch v-model="form.is_active" :active-value="1" :inactive-value="0" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editorOpen = false">取消</el-button>
        <el-button type="primary" @click="savePrompt">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.page-title { margin: 0 0 4px; font-size: 20px; }
.page-subtitle { color: #909399; font-size: 13px; margin: 0 0 24px; }
</style>
