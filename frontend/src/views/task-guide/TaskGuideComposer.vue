<script setup lang="ts">
import { computed, ref } from 'vue';
import { ArrowDown, Check, Coin, Paperclip, Promotion, User, Warning } from '@element-plus/icons-vue';
import type { ComposerAttachment, DeRiskMonitorMode } from '@/types/workbench';
import type { DeDataSourceSummary } from '@/api/dataSources';
import DataSourcePickerPopover from './DataSourcePickerPopover.vue';
import { shouldIgnoreEnterForSend, useImeComposing } from '@/utils/keyboardIme';
import {
  RISK_MONITOR_MODE_OPTIONS,
  riskMonitorModeLabel
} from '@/utils/riskMonitorMode';
import { autoProceedLabel } from '@/utils/autoProceed';

const description = defineModel<string>('description', { default: '' });
const selectedDataSourceId = defineModel<string>('selectedDataSourceId', { default: '' });
const riskMonitorMode = defineModel<DeRiskMonitorMode>('riskMonitorMode', { default: 'strict' });
const autoProceedEnabled = defineModel<boolean>('autoProceedEnabled', { default: false });

const props = defineProps<{
  attachments: ComposerAttachment[];
  submitting: boolean;
  canSend: boolean;
  businessDataEnabled: boolean;
  selectedDataSourceName: string;
  memberCount: number;
}>();

const emit = defineEmits<{
  send: [];
  pickFiles: [files: File[]];
  removeAttachment: [attachment: ComposerAttachment];
  retryAttachment: [attachment: ComposerAttachment];
  dataSourceSelected: [source: DeDataSourceSummary | null];
  clearDataSource: [];
  openMemberPicker: [];
}>();

function onDataSourcePicked(source: DeDataSourceSummary | null) {
  emit('dataSourceSelected', source);
}

function clearDataSource() {
  selectedDataSourceId.value = '';
  emit('clearDataSource');
}

const fileInput = ref<HTMLInputElement | null>(null);
const { composing, onCompositionStart, onCompositionEnd } = useImeComposing();

function onPickClick() {
  fileInput.value?.click();
}

function onFilesChange(e: Event) {
  const input = e.target as HTMLInputElement;
  const list = input.files;
  if (list?.length) {
    emit('pickFiles', Array.from(list));
  }
  input.value = '';
}

function onKeydown(e: KeyboardEvent) {
  if (e.key !== 'Enter' || e.shiftKey) return;
  if (shouldIgnoreEnterForSend(e, composing)) return;
  e.preventDefault();
  if (props.canSend && !props.submitting) emit('send');
}

const riskMonitorModeText = computed(() => riskMonitorModeLabel(riskMonitorMode.value));
const autoProceedText = computed(() => autoProceedLabel(autoProceedEnabled.value));

function onRiskModeSelect(mode: DeRiskMonitorMode) {
  riskMonitorMode.value = mode;
}
</script>

<template>
  <section class="composer">
    <el-input
      v-model="description"
      type="textarea"
      :rows="4"
      resize="none"
      placeholder="描述你的任务目标、背景与交付要求…"
      class="composer-input"
      @keydown="onKeydown"
      @compositionstart="onCompositionStart"
      @compositionend="onCompositionEnd"
    />
    <ul v-if="attachments.length" class="attachment-list">
      <li
        v-for="item in attachments"
        :key="item.localKey"
        class="attachment-row"
        :data-status="item.status"
      >
        <div class="attachment-main">
          <span class="attachment-name">{{ item.fileName }}</span>
          <span class="attachment-size">{{ item.size }}</span>
        </div>
        <el-progress
          v-if="item.status === 'uploading'"
          class="attachment-progress"
          :percentage="item.progress"
          :stroke-width="4"
          :show-text="false"
        />
        <span v-else-if="item.status === 'error'" class="attachment-error">
          <button type="button" class="retry-link" @click="emit('retryAttachment', item)">
            重试
          </button>
          {{ item.errorMessage || '上传失败' }}
        </span>
        <button
          type="button"
          class="attachment-remove"
          :disabled="item.status === 'uploading' || submitting"
          aria-label="移除附件"
          @click="emit('removeAttachment', item)"
        >
          ×
        </button>
      </li>
    </ul>
    <div v-if="selectedDataSourceName" class="data-source-chip-row">
      <el-tag closable type="info" @close="clearDataSource">
        {{ selectedDataSourceName }}
      </el-tag>
    </div>
    <div class="composer-actions">
      <input
        ref="fileInput"
        type="file"
        class="file-input"
        multiple
        @change="onFilesChange"
      />
      <div class="composer-tool-rail" role="toolbar" aria-label="任务选项">
        <div class="composer-tool-group">
          <DataSourcePickerPopover
            v-if="businessDataEnabled"
            v-model="selectedDataSourceId"
            @selected="onDataSourcePicked"
          >
            <template #trigger>
              <button
                type="button"
                class="composer-tool-btn"
                :class="{ 'is-active': !!selectedDataSourceName }"
                aria-label="选择业务数据库"
              >
                <el-icon><Coin /></el-icon>
                <span>业务数据库</span>
              </button>
            </template>
          </DataSourcePickerPopover>
          <button
            type="button"
            class="composer-tool-btn"
            :class="{ 'is-active': attachments.length > 0 }"
            aria-label="添加附件"
            @click="onPickClick"
          >
            <el-icon><Paperclip /></el-icon>
            <span>附件</span>
            <span v-if="attachments.length" class="composer-tool-badge">{{ attachments.length }}</span>
          </button>
          <button
            type="button"
            class="composer-tool-btn"
            :class="{ 'is-active': props.memberCount > 0 }"
            aria-label="邀请协作者"
            @click="emit('openMemberPicker')"
          >
            <el-icon><User /></el-icon>
            <span>成员</span>
            <span v-if="props.memberCount > 0" class="composer-tool-badge">{{ props.memberCount }}</span>
          </button>
        </div>
        <span class="composer-tool-divider" aria-hidden="true" />
        <div class="composer-tool-group">
          <el-dropdown trigger="click" @command="onRiskModeSelect">
            <button
              type="button"
              class="composer-tool-btn composer-tool-btn--dropdown"
              aria-label="切换风险监控审查模式"
            >
              <el-icon><Warning /></el-icon>
              <span>风险监控</span>
              <span
                class="composer-tool-badge composer-tool-badge--mode"
                :class="`composer-tool-badge--${riskMonitorMode}`"
              >
                {{ riskMonitorModeText }}
              </span>
              <el-icon class="composer-tool-btn__caret"><ArrowDown /></el-icon>
            </button>
            <template #dropdown>
              <div class="risk-monitor-dropdown__title">风险监控智能体</div>
              <el-dropdown-menu>
                <el-dropdown-item
                  v-for="option in RISK_MONITOR_MODE_OPTIONS"
                  :key="option.value"
                  :command="option.value"
                  class="risk-monitor-dropdown__item"
                >
                  <span class="risk-monitor-dropdown__check">
                    <el-icon v-if="riskMonitorMode === option.value"><Check /></el-icon>
                  </span>
                  <span class="risk-monitor-dropdown__content">
                    <span class="risk-monitor-dropdown__label">{{ option.label }}</span>
                    <span class="risk-monitor-dropdown__desc">{{ option.description }}</span>
                  </span>
                </el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
        <span class="composer-tool-divider" aria-hidden="true" />
        <div class="composer-tool-group">
          <label
            class="composer-tool-btn composer-tool-btn--auto-proceed"
            :class="{ 'is-active': autoProceedEnabled }"
            title="开启后自动确认规划，并跳过可安全自动确认的节点验收"
          >
            <el-switch
              v-model="autoProceedEnabled"
              size="small"
              aria-label="自动推进"
              @click.stop
            />
            <span>自动推进</span>
            <span
              class="composer-tool-badge composer-tool-badge--mode"
              :class="autoProceedEnabled ? 'composer-tool-badge--loose' : 'composer-tool-badge--off'"
            >
              {{ autoProceedText }}
            </span>
          </label>
        </div>
      </div>
      <el-button
        type="primary"
        class="btn-send"
        :loading="submitting"
        :disabled="!canSend || submitting"
        @click="emit('send')"
      >
        <el-icon><Promotion /></el-icon>
        发送
      </el-button>
    </div>
  </section>
</template>

<style scoped lang="scss">
.composer {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
  padding: var(--space-5) var(--space-6);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  background: var(--color-bg-elevated);
  box-shadow: var(--shadow-elevated), var(--shadow-inset);
  flex-shrink: 0;
}

.composer-input {
  :deep(.el-textarea__inner) {
    border: none;
    box-shadow: none;
    padding: 0;
    font-size: 15px;
    line-height: 1.6;
  }
}

.attachment-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.attachment-row {
  display: grid;
  grid-template-columns: 1fr auto;
  grid-template-rows: auto auto;
  gap: 4px 8px;
  align-items: center;
  padding: 8px 10px;
  border-radius: var(--radius-md);
  border: 1px solid var(--color-primary-border);
  background: var(--color-primary-soft);
}

.attachment-main {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.attachment-name {
  font-size: 13px;
  color: var(--color-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.attachment-size {
  font-size: 12px;
  color: var(--color-text-secondary);
  flex-shrink: 0;
}

.attachment-progress {
  grid-column: 1 / -1;
}

.attachment-error {
  grid-column: 1;
  font-size: 12px;
  color: var(--el-color-danger);
}

.retry-link {
  border: none;
  background: none;
  padding: 0;
  margin-right: 6px;
  color: var(--color-primary);
  cursor: pointer;
  text-decoration: underline;
}

.attachment-remove {
  border: none;
  background: transparent;
  cursor: pointer;
  font-size: 16px;
  line-height: 1;
  color: var(--color-text-secondary);
  padding: 0 4px;

  &:disabled {
    opacity: 0.4;
    cursor: not-allowed;
  }
}

.data-source-chip-row {
  margin-top: -4px;
}

.composer-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-4);
  margin-top: var(--space-1);
  padding-top: var(--space-3);
  border-top: 1px solid color-mix(in srgb, var(--color-border) 72%, transparent);
}

.composer-tool-rail {
  display: flex;
  align-items: center;
  gap: 2px;
  min-width: 0;
  padding: 3px;
  border-radius: var(--radius-md);
  background: color-mix(in srgb, var(--color-bg-page) 88%, var(--color-bg-elevated));
  border: 1px solid color-mix(in srgb, var(--color-border) 80%, transparent);
}

.composer-tool-group {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 2px;
  min-width: 0;
}

.composer-tool-divider {
  flex-shrink: 0;
  width: 1px;
  height: 18px;
  margin: 0 2px;
  background: var(--color-border);
}

.composer-tool-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 32px;
  padding: 0 10px;
  border: none;
  border-radius: calc(var(--radius-md) - 2px);
  background: transparent;
  font-family: inherit;
  font-size: 13px;
  font-weight: 500;
  line-height: 1;
  color: var(--color-text-secondary);
  cursor: pointer;
  white-space: nowrap;
  transition:
    background var(--transition-fast),
    color var(--transition-fast);

  .el-icon {
    font-size: 15px;
    flex-shrink: 0;
  }

  &:hover {
    background: var(--color-bg-elevated);
    color: var(--color-text);
  }

  &:focus-visible {
    outline: none;
    box-shadow: var(--de-focus-ring);
  }

  &.is-active {
    background: var(--color-primary-soft);
    color: var(--color-primary);
  }

  @media (prefers-reduced-motion: reduce) {
    transition: none;
  }
}

.composer-tool-btn--dropdown {
  padding-right: 8px;
}

.composer-tool-btn--auto-proceed {
  cursor: pointer;
  user-select: none;

  :deep(.el-switch) {
    flex-shrink: 0;
  }
}

.composer-tool-btn__caret {
  margin-left: -2px;
  font-size: 12px !important;
  color: var(--color-text-muted);
}

.composer-tool-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 18px;
  height: 18px;
  padding: 0 5px;
  border-radius: var(--radius-pill);
  font-size: 11px;
  font-weight: 600;
  line-height: 1;
  color: var(--color-primary);
  background: var(--color-bg-elevated);
  border: 1px solid var(--color-primary-border);

  .is-active & {
    background: rgb(255 255 255 / 0.72);
  }
}

.composer-tool-badge--mode {
  min-width: auto;
  height: 20px;
  padding: 0 7px;
  font-size: 11px;
  letter-spacing: 0.01em;
}

.composer-tool-badge--strict {
  color: var(--color-warning);
  background: var(--color-warning-bg);
  border-color: var(--color-warning-border);
}

.composer-tool-badge--loose {
  color: var(--color-primary);
  background: rgb(255 255 255 / 0.8);
  border-color: var(--color-primary-border);
}

.composer-tool-badge--off {
  color: var(--color-text-muted);
  background: var(--color-surface-2);
  border-color: var(--color-border);
}

.file-input {
  display: none;
}

.btn-send {
  flex-shrink: 0;
  min-width: 96px;
  height: 38px;
  font-weight: 600;
}

@media (max-width: 720px) {
  .composer-actions {
    flex-wrap: wrap;
    align-items: stretch;
  }

  .composer-tool-rail {
    flex: 1 1 100%;
    overflow-x: auto;
    scrollbar-width: none;

    &::-webkit-scrollbar {
      display: none;
    }
  }

  .btn-send {
    width: 100%;
  }
}
</style>

<style lang="scss">
.risk-monitor-dropdown__title {
  padding: 8px 16px 4px;
  font-size: 12px;
  font-weight: 600;
  color: var(--el-text-color-secondary);
}

.risk-monitor-dropdown__item {
  min-width: 280px;
}

.risk-monitor-dropdown__check {
  display: inline-flex;
  width: 16px;
  margin-right: 8px;
  color: var(--el-color-primary);
}

.risk-monitor-dropdown__content {
  display: inline-flex;
  flex-direction: column;
  gap: 2px;
  vertical-align: top;
}

.risk-monitor-dropdown__label {
  font-size: 13px;
  font-weight: 500;
  color: var(--el-text-color-primary);
}

.risk-monitor-dropdown__desc {
  font-size: 12px;
  line-height: 1.4;
  color: var(--el-text-color-secondary);
  white-space: normal;
}
</style>
