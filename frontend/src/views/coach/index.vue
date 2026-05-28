<script setup lang="ts">
import { ref, nextTick } from "vue";
import { http } from "@/utils/http";

defineOptions({ name: "Coach" });

const messages = ref<Array<{ role: string; content: string; reasoning?: string; streaming?: boolean }>>([]);
const input = ref("");
const isLoading = ref(false);
const promptType = ref("workout");
const thinkingOpen = ref<Record<number, boolean>>({});

function addMessage(role: string, content: string) {
  messages.value.push({ role, content });
}

function scrollToBottom() {
  nextTick(() => {
    const el = document.querySelector(".chat-messages");
    if (el) el.scrollTop = el.scrollHeight;
  });
}

async function send() {
  const q = input.value.trim();
  if (!q || isLoading.value) return;
  input.value = "";
  addMessage("user", q);

  const aiIdx = messages.value.length;
  messages.value.push({ role: "assistant", content: "", streaming: true });
  isLoading.value = true;
  scrollToBottom();

  try {
    // Get LLM config for provider info
    const cfg = await http.get<any>("/api/llm/config");
    const provider = cfg?.provider || "moonshot";
    const model = cfg?.model || "";

    const resp = await fetch("/api/llm/chat/stream", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${localStorage.getItem("user-info") ? JSON.parse(localStorage.getItem("user-info")!).accessToken || "" : ""}`,
      },
      body: JSON.stringify({
        type: promptType.value,
        question: q,
        messages: messages.value.filter(m => m.role && !m.streaming).map(m => ({ role: m.role, content: m.content })),
        provider,
        model,
      }),
    });

    const reader = resp.body!.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      const lines = buffer.split("\n");
      buffer = lines.pop() || "";
      for (const line of lines) {
        if (line.startsWith("data: ")) {
          try {
            const evt = JSON.parse(line.slice(6));
            if (evt.type === "content") {
              messages.value[aiIdx].content += evt.text;
            } else if (evt.type === "reasoning") {
              messages.value[aiIdx].reasoning = (messages.value[aiIdx].reasoning || "") + evt.text;
            } else if (evt.type === "done") {
              messages.value[aiIdx].streaming = false;
            } else if (evt.type === "error") {
              messages.value[aiIdx].content = "错误: " + evt.message;
              messages.value[aiIdx].streaming = false;
            }
          } catch {}
        }
      }
      scrollToBottom();
    }
  } catch (e: any) {
    messages.value[aiIdx].content = "请求失败: " + (e.message || "网络错误");
    messages.value[aiIdx].streaming = false;
  }
  isLoading.value = false;
}

function handleKeydown(e: KeyboardEvent) {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    send();
  }
}
</script>

<template>
  <div class="coach-layout">
    <div class="coach-header">
      <h2 class="page-title">AI 教练</h2>
      <el-radio-group v-model="promptType" size="small">
        <el-radio-button value="workout">训练建议</el-radio-button>
        <el-radio-button value="diet">饮食建议</el-radio-button>
        <el-radio-button value="general">综合健康</el-radio-button>
      </el-radio-group>
    </div>

    <div class="chat-messages">
      <div v-if="!messages.length" class="chat-empty">
        <el-icon :size="48"><i-ep-chat-dot-round /></el-icon>
        <p>AI 爬楼教练</p>
        <span>根据你的训练数据提供个性化建议</span>
        <div class="preset-chips">
          <el-tag v-for="q in ['分析我最近的训练数据', '给我明天的训练目标', '如何改善爬楼梯姿势', '运动后应该吃什么']"
            :key="q" @click="input = q; send()" class="preset-chip">{{ q }}</el-tag>
        </div>
      </div>

      <template v-for="(msg, i) in messages" :key="i">
        <div v-if="msg.role === 'user'" class="msg-user">
          <div class="msg-bubble user-bubble">{{ msg.content }}</div>
        </div>
        <div v-else class="msg-ai">
          <div class="msg-bubble ai-bubble">
            <div class="msg-content" v-html="msg.content || (msg.streaming ? '思考中...' : '')" />
            <div v-if="msg.streaming && msg.content" class="cursor-blink">|</div>
            <div v-if="msg.reasoning" class="thinking-section">
              <el-button text size="small" @click="thinkingOpen[i] = !thinkingOpen[i]">
                {{ thinkingOpen[i] ? '收起' : '展开' }}思考过程
              </el-button>
              <div v-if="thinkingOpen[i]" class="thinking-text">{{ msg.reasoning }}</div>
            </div>
          </div>
        </div>
      </template>
    </div>

    <div class="chat-input">
      <el-input
        v-model="input"
        type="textarea"
        :rows="2"
        placeholder="输入消息... Enter 发送，Shift+Enter 换行"
        @keydown="handleKeydown"
        :disabled="isLoading"
      />
      <el-button type="primary" @click="send" :disabled="!input.trim() || isLoading" style="margin-left: 8px; height: 52px">
        <template v-if="isLoading">停止</template>
        <template v-else>发送</template>
      </el-button>
    </div>
  </div>
</template>

<style scoped>
.coach-layout { display: flex; flex-direction: column; height: calc(100vh - 140px); }
.coach-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px; }
.page-title { margin: 0; font-size: 20px; }
.chat-messages { flex: 1; overflow-y: auto; padding: 0 4px 20px; }
.chat-empty { text-align: center; padding: 60px 20px; color: #909399; }
.chat-empty p { font-size: 18px; font-weight: 600; color: #e0e0e0; margin: 12px 0 4px; }
.chat-empty span { font-size: 13px; }
.preset-chips { display: flex; flex-wrap: wrap; gap: 8px; justify-content: center; margin-top: 20px; }
.preset-chip { cursor: pointer; border-radius: 16px; }
.msg-user { display: flex; justify-content: flex-end; margin: 8px 0; }
.msg-ai { display: flex; margin: 8px 0; }
.msg-bubble { max-width: 80%; padding: 12px 16px; border-radius: 12px; line-height: 1.6; font-size: 14px; }
.user-bubble { background: #00d4aa22; border: 1px solid #00d4aa44; color: #e0e0e0; }
.ai-bubble { background: #1a1a3a; border: 1px solid #2a2a50; color: #e0e0e0; }
.cursor-blink { display: inline; animation: blink 1s infinite; color: #00d4aa; }
@keyframes blink { 0%, 100% { opacity: 1; } 50% { opacity: 0; } }
.thinking-section { margin-top: 8px; }
.thinking-text { font-size: 12px; color: #707090; background: #12122a; padding: 8px 12px; border-radius: 6px; margin-top: 6px; white-space: pre-wrap; }
.chat-input { display: flex; align-items: flex-end; padding-top: 12px; border-top: 1px solid #2a2a50; }
</style>
