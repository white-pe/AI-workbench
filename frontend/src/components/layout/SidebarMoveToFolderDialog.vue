<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { ElMessage, ElMessageBox } from 'element-plus';
import { Plus } from '@element-plus/icons-vue';
import { useEventFolderStore } from '@/store/eventFolders';
import type { DeEventSummary } from '@/types/workbench';

const props = defineProps<{
  visible: boolean;
  event: DeEventSummary | null;
}>();

const emit = defineEmits<{
  'update:visible': [visible: boolean];
}>();

const folderStore = useEventFolderStore();
const selectedFolderId = ref<string | null>(null);
const confirmLoading = ref(false);

const dialogVisible = computed({
  get: () => props.visible,
  set: (value: boolean) => emit('update:visible', value)
});

function currentFolderId(): string | null {
  if (!props.event) return null;
  return folderStore.eventIdToFolderId[props.event.id] ?? null;
}

function initSelection() {
  selectedFolderId.value = currentFolderId();
}

watch(
  () => props.visible,
  (visible) => {
    if (visible) initSelection();
  }
);

watch(
  () => props.event?.id,
  () => {
    if (props.visible) initSelection();
  }
);

function closeDialog() {
  dialogVisible.value = false;
}

function toggleFolder(folderId: string) {
  selectedFolderId.value = selectedFolderId.value === folderId ? null : folderId;
}

async function onCreateFolder() {
  try {
    const { value } = await ElMessageBox.prompt('请输入文件夹名称', '新建文件夹', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      inputPlaceholder: '例如：报关项目',
      inputValidator: (val: string) => {
        if (!val?.trim()) return '名称不能为空';
        if (val.trim().length > 80) return '名称不能超过 80 个字符';
        return true;
      }
    });
    if (!value?.trim()) return;
    const folder = await folderStore.createFolder(value.trim());
    selectedFolderId.value = folder.id;
    ElMessage.success('文件夹已创建');
  } catch (error) {
    if (error === 'cancel' || error === 'close') return;
    ElMessage.error('创建失败，请稍后重试');
  }
}

async function onConfirm() {
  if (!props.event || confirmLoading.value) return;

  const nextFolderId = selectedFolderId.value;
  const prevFolderId = currentFolderId();
  if (nextFolderId === prevFolderId) {
    closeDialog();
    return;
  }

  confirmLoading.value = true;
  try {
    await folderStore.moveEventToFolder(props.event.id, nextFolderId);
    if (nextFolderId === null) {
      ElMessage.success('已移出文件夹');
    } else {
      const folderName = folderStore.folderById[nextFolderId]?.name ?? '文件夹';
      ElMessage.success(`已移动到「${folderName}」`);
    }
    closeDialog();
  } catch {
    // store already shows error toast
  } finally {
    confirmLoading.value = false;
  }
}
</script>

<template>
  <el-dialog
    v-model="dialogVisible"
    title="移动到文件夹"
    width="400px"
    append-to-body
    :close-on-click-modal="!confirmLoading"
    :close-on-press-escape="!confirmLoading"
    @closed="confirmLoading = false"
  >
    <p v-if="event" class="move-dialog-subtitle">{{ event.title }}</p>

    <div class="move-dialog-list">
      <div
        v-for="folder in folderStore.folders"
        :key="folder.id"
        class="move-dialog-option"
        role="button"
        tabindex="0"
        @click="toggleFolder(folder.id)"
        @keydown.enter.prevent="toggleFolder(folder.id)"
        @keydown.space.prevent="toggleFolder(folder.id)"
      >
        <el-checkbox
          class="move-dialog-checkbox"
          :model-value="selectedFolderId === folder.id"
          @click.prevent
        />
        <span class="move-dialog-option-label">{{ folder.name }}</span>
      </div>
      <p v-if="folderStore.folders.length === 0" class="move-dialog-empty">暂无文件夹</p>
    </div>

    <el-button text type="primary" class="move-dialog-create" @click="onCreateFolder">
      <el-icon><Plus /></el-icon>
      <span>新建文件夹</span>
    </el-button>

    <template #footer>
      <el-button :disabled="confirmLoading" @click="closeDialog">取消</el-button>
      <el-button type="primary" :loading="confirmLoading" @click="onConfirm">确定</el-button>
    </template>
  </el-dialog>
</template>

<style scoped lang="scss">
.move-dialog-subtitle {
  margin: 0 0 12px;
  font-size: 13px;
  color: var(--de-text-secondary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.move-dialog-list {
  max-height: 240px;
  overflow-y: auto;
  margin-bottom: 8px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.move-dialog-option {
  width: 100%;
  min-height: 32px;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 4px;
  border: none;
  border-radius: var(--de-radius-md);
  background: transparent;
  cursor: pointer;
  text-align: left;
  color: var(--de-text);
  font-size: 14px;
  transition: background var(--de-transition-base);

  &:hover {
    background: var(--de-bg-elevated);
  }
}

.move-dialog-checkbox {
  height: auto;
  margin-right: 0;
  pointer-events: none;
}

.move-dialog-option-label {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.move-dialog-empty {
  margin: 0;
  padding: 4px;
  font-size: 13px;
  color: var(--de-text-muted);
}

.move-dialog-create {
  padding-left: 0;
}
</style>
