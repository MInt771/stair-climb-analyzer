<script setup lang="ts">
import { ref, onMounted } from "vue";
import { http } from "@/utils/http";
import { ElMessage, ElMessageBox } from "element-plus";

defineOptions({ name: "UserManagement" });

const users = ref<any[]>([]);
const loading = ref(false);

async function fetch() {
  loading.value = true;
  try { users.value = await http.get<any[]>("/api/users"); } catch {}
  loading.value = false;
}

onMounted(fetch);

async function updateRole(uid: number, role: string) {
  try {
    await http.put(`/api/users/${uid}`, { data: { role } });
    ElMessage.success("角色已更新");
    fetch();
  } catch { ElMessage.error("更新失败"); }
}

async function toggleActive(uid: number, active: number) {
  try {
    await http.put(`/api/users/${uid}`, { data: { is_active: active } });
    ElMessage.success("状态已更新");
    fetch();
  } catch { ElMessage.error("更新失败"); }
}

async function deleteUser(uid: number) {
  try {
    await ElMessageBox.confirm("确定删除此用户？", "确认", { type: "warning" });
    await http.delete(`/api/users/${uid}`);
    ElMessage.success("已删除");
    fetch();
  } catch {}
}

function fmtDate(d: string) {
  return d?.slice(0, 16);
}
</script>

<template>
  <div>
    <h2 class="page-title">用户管理</h2>
    <p class="page-subtitle">管理系统用户和权限</p>

    <el-table :data="users" v-loading="loading" stripe>
      <el-table-column prop="id" label="ID" width="60" />
      <el-table-column prop="username" label="用户名" width="120" />
      <el-table-column prop="email" label="邮箱" width="180" />
      <el-table-column label="角色" width="130">
        <template #default="{ row }">
          <el-select :model-value="row.role" @change="(v: string) => updateRole(row.id, v)" size="small" style="width: 100px">
            <el-option label="管理员" value="admin" />
            <el-option label="用户" value="user" />
          </el-select>
        </template>
      </el-table-column>
      <el-table-column label="状态" width="80">
        <template #default="{ row }">
          <el-tag :type="row.is_active ? 'success' : 'danger'" size="small" style="cursor: pointer"
            @click="toggleActive(row.id, row.is_active ? 0 : 1)">
            {{ row.is_active ? '正常' : '禁用' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="注册时间" width="150">
        <template #default="{ row }">{{ fmtDate(row.created_at) }}</template>
      </el-table-column>
      <el-table-column label="操作" width="80">
        <template #default="{ row }">
          <el-button link type="danger" size="small" @click="deleteUser(row.id)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>
  </div>
</template>

<style scoped>
.page-title { margin: 0 0 4px; font-size: 20px; }
.page-subtitle { color: #909399; font-size: 13px; margin: 0 0 24px; }
</style>
