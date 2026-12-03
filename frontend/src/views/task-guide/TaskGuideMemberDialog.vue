<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { ElMessage } from 'element-plus';
import { listUsers } from '@/api/users';
import type { DeUserSummary } from '@/types/workbench';

const visible = defineModel<boolean>('visible', { default: false });

const props = defineProps<{
  selectedIds: number[];
}>();

const emit = defineEmits<{
  confirm: [users: DeUserSummary[]];
}>();

const loading = ref(false);
const searchQuery = ref('');
const deptFilter = ref<number | undefined>(undefined);
const directory = ref<DeUserSummary[]>([]);
const checkedIds = ref<number[]>([]);
/** Dept ids seen this session — kept when filter clears so the select does not vanish. */
const knownDeptIds = ref<number[]>([]);

const deptOptions = computed(() => knownDeptIds.value);

function resolveDeptId(raw: unknown): number | undefined {
  if (raw === '' || raw === null || raw === undefined) return undefined;
  const n = Number(raw);
  return Number.isFinite(n) ? n : undefined;
}

function mergeDeptIds(users: DeUserSummary[]) {
  const ids = new Set(knownDeptIds.value);
  for (const user of users) {
    if (user.deptId != null) ids.add(user.deptId);
  }
  knownDeptIds.value = [...ids].sort((a, b) => a - b);
}

async function loadUsers() {
  loading.value = true;
  try {
    directory.value = await listUsers({
      q: searchQuery.value || undefined,
      deptId: resolveDeptId(deptFilter.value),
      limit: 50
    });
    mergeDeptIds(directory.value);
  } catch (e) {
    ElMessage.error(e instanceof Error ? e.message : '加载用户列表失败');
    directory.value = [];
  } finally {
    loading.value = false;
  }
}

let searchTimer: ReturnType<typeof setTimeout> | undefined;

function scheduleSearch() {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => {
    void loadUsers();
  }, 300);
}

watch(visible, (open) => {
  if (open) {
    checkedIds.value = [...props.selectedIds];
    deptFilter.value = undefined;
    searchQuery.value = '';
    knownDeptIds.value = [];
    void loadUsers();
  }
});

watch(deptFilter, () => {
  if (visible.value) void loadUsers();
});

function onConfirm() {
  const picked = directory.value.filter((u) => checkedIds.value.includes(u.userId));
  const missingIds = checkedIds.value.filter(
    (id) => !picked.some((u) => u.userId === id)
  );
  const fromPrevious = props.selectedIds
    .filter((id) => missingIds.includes(id))
    .map((id) => ({ userId: id, nickName: `用户${id}` } as DeUserSummary));
  emit('confirm', [...fromPrevious, ...picked]);
  visible.value = false;
}

function toggleUser(userId: number, checked: boolean) {
  if (checked) {
    if (!checkedIds.value.includes(userId)) {
      checkedIds.value = [...checkedIds.value, userId];
    }
  } else {
    checkedIds.value = checkedIds.value.filter((id) => id !== userId);
  }
}
</script>

<template>
  <el-dialog
    v-model="visible"
    title="添加协作者"
    width="480px"
    append-to-body
    align-center
    destroy-on-close
  >
    <div class="member-dialog-toolbar">
      <el-input
        v-model="searchQuery"
        placeholder="搜索昵称或用户名"
        clearable
        @input="scheduleSearch"
        @clear="scheduleSearch"
      />
      <el-select
        v-if="deptOptions.length"
        v-model="deptFilter"
        placeholder="全部部门"
        clearable
        class="dept-select"
      >
        <el-option
          v-for="deptId in deptOptions"
          :key="deptId"
          :label="`部门 ${deptId}`"
          :value="deptId"
        />
      </el-select>
    </div>

    <div v-loading="loading" class="member-list">
      <p v-if="!loading && directory.length === 0" class="empty-hint">暂无可选用户</p>
      <label
        v-for="user in directory"
        :key="user.userId"
        class="member-row"
      >
        <el-checkbox
          :model-value="checkedIds.includes(user.userId)"
          @change="(v: boolean) => toggleUser(user.userId, v)"
        />
        <span class="member-name">{{ user.nickName }}</span>
        <span v-if="user.email" class="member-email">{{ user.email }}</span>
      </label>
    </div>

    <template #footer>
      <el-button @click="visible = false">取消</el-button>
      <el-button type="primary" @click="onConfirm">
        确定{{ checkedIds.length ? ` (${checkedIds.length})` : '' }}
      </el-button>
    </template>
  </el-dialog>
</template>

<style scoped lang="scss">
.member-dialog-toolbar {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
  margin-bottom: var(--space-4);
}

.dept-select {
  width: 100%;
}

.member-list {
  min-height: 200px;
  max-height: 320px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.empty-hint {
  margin: 0;
  padding: var(--space-4);
  text-align: center;
  color: var(--color-text-muted);
  font-size: 14px;
}

.member-row {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  padding: 8px 10px;
  border-radius: var(--radius-md);
  cursor: pointer;

  &:hover {
    background: var(--color-bg-muted);
  }
}

.member-name {
  font-weight: 500;
  color: var(--color-text);
}

.member-email {
  margin-left: auto;
  font-size: 12px;
  color: var(--color-text-muted);
}
</style>
