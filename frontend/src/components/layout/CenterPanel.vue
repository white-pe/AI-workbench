<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue';
import { ElMessage } from 'element-plus';
import { ApiError } from '@/api/client';
import { ChatDotRound, CircleClose, Paperclip, Promotion } from '@element-plus/icons-vue';
import { buildComposerMessageText, useWorkbenchEventStore } from '@/store/workbenchEvent';
import DateSeparator from '@/components/messages/DateSeparator.vue';
import MessagePlanningCard from '@/components/messages/MessagePlanningCard.vue';
import MessageAgentCard from '@/components/messages/MessageAgentCard.vue';
import MessageUserText from '@/components/messages/MessageUserText.vue';
import ComposerMentionPopover from '@/components/workbench/ComposerMentionPopover.vue';
import type { InputInstance } from 'element-plus';
import type { ComposerAttachment, DeMember, DeMessage, DeMessageAgent } from '@/types/workbench';
import { useComposerMention } from '@/composables/useComposerMention';
import { useScrollBoundaryLock } from '@/utils/useScrollBoundaryLock';
import { shouldIgnoreEnterForSend, useImeComposing } from '@/utils/keyboardIme';
import {
  TIME_SEPARATOR_THRESHOLD_MINUTES,
  formatMessageTimeLabel,
  parseMessageAtMinutes
} from '@/utils/messageTimeFormat';
import { resolveComposerMilestone } from '@/utils/eventMilestone';
import {
  buildMessageFeedLayout,
  isWorkflowStepAwaitingUser,
  normalizeAvailableActions,
  pendingHumanActionForAgentMessage
} from '@/utils/workbenchDisplay';

type ChatFeedItem =
  | { kind: 'time'; key: string; label: string }
  | { kind: 'message'; key: string; message: DeMessage };

const eventStore = useWorkbenchEventStore();
const draft = ref('');
const { composing, onCompositionStart, onCompositionEnd } = useImeComposing();
const fileInput = ref<HTMLInputElement | null>(null);
const feedRef = ref<HTMLElement | null>(null);
useScrollBoundaryLock(feedRef, { chain: true });
const composerAttachments = ref<ComposerAttachment[]>([]);
const sending = ref(false);
const composerInputRef = ref<InputInstance | null>(null);
const composerTextareaEl = ref<HTMLTextAreaElement | null>(null);
const composerInputHeight = ref(44);
const isComposerResizing = ref(false);
const shouldPinToBottom = ref(true);
const nestedPointerDepth = ref(0);
const pendingInitialScrollEventId = ref(eventStore.currentEventId);
const pendingHumanAction = computed(() =>
  eventStore.currentDetail.pendingHumanActions?.find((action) => !action.resolved)
);
const waitingHumanStep = computed(() =>
  eventStore.currentDetail.workflow.find((step) => step.nodeId === pendingHumanAction.value?.nodeId) ??
  eventStore.currentDetail.workflow.find((step) => isWorkflowStepAwaitingUser(step))
);

const runningStep = computed(() =>
  eventStore.currentDetail.workflow.find(
    (step) => step.state === 'active' && !isWorkflowStepAwaitingUser(step)
  )
);
const isAgentExecuting = computed(() => eventStore.isAgentExecuting);
const suspendPinToBottom = computed(
  () => nestedPointerDepth.value > 0 && isAgentExecuting.value
);
const highlightUpload = computed(() =>
  normalizeAvailableActions(pendingHumanAction.value?.availableActions).includes('upload_file')
);

const composerMilestone = computed(() =>
  resolveComposerMilestone({
    event: eventStore.currentEvent,
    detail: eventStore.currentDetail,
    pendingHumanAction: pendingHumanAction.value,
    waitingHumanStep: waitingHumanStep.value,
    runningStep: runningStep.value,
    isAgentExecuting: isAgentExecuting.value
  })
);

async function onAcceptMilestone() {
  try {
    await eventStore.acceptEvent();
    ElMessage.success('已确认验收，任务会话已完成');
  } catch (e) {
    const msg = e instanceof ApiError ? e.message : e instanceof Error ? e.message : '验收失败';
    ElMessage.error(msg);
  }
}

const COMPOSER_MIN_HEIGHT = 40;
const COMPOSER_MAX_HEIGHT = 180;
const BOTTOM_PIN_THRESHOLD = 64;
let resizeStartY = 0;
let resizeStartHeight = 0;
let scrollAnimationFrame = 0;

function clampComposerHeight(height: number) {
  return Math.min(COMPOSER_MAX_HEIGHT, Math.max(COMPOSER_MIN_HEIGHT, height));
}

function formatAttachmentSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${Math.floor(bytes / 1024)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function createLocalKey() {
  return `att-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

const hasUploadingAttachment = computed(() =>
  composerAttachments.value.some((item) => item.status === 'uploading')
);

const doneAttachments = computed(() =>
  composerAttachments.value.filter((item) => item.status === 'done' && item.fileId)
);

const isEventCompleted = computed(() => eventStore.currentEvent?.status === 'completed');

const mentionMembers = computed(() => eventStore.currentDetail.members);
const mentionDisabled = computed(() => sending.value || isEventCompleted.value);
const mentionManagerMemberId = computed(() =>
  mentionMembers.value.find(
    (m) => m.role === 'Manager' || m.tag?.toLowerCase() === 'manager' || m.role.includes('经理')
  )?.id
);

const {
  open: mentionOpen,
  caretCoords: mentionCaretCoords,
  filteredMembers: mentionFilteredMembers,
  highlightIndex: mentionHighlightIndex,
  close: closeMentionComposer,
  syncFromTextarea: syncMentionFromTextarea,
  openAtCursor: openMentionAtCursor,
  applySelection: applyMentionSelection,
  handleKeydown: handleMentionKeydown
} = useComposerMention({
  draft,
  members: mentionMembers,
  disabled: mentionDisabled,
  composing,
  managerMemberId: mentionManagerMemberId
});

function getComposerTextarea(): HTMLTextAreaElement | null {
  return composerInputRef.value?.textarea ?? null;
}

function scheduleMentionSync() {
  void nextTick(() => {
    const textarea = getComposerTextarea();
    composerTextareaEl.value = textarea;
    syncMentionFromTextarea(textarea);
  });
}

function onToolbarMentionClick() {
  if (mentionDisabled.value) return;
  const textarea = getComposerTextarea();
  composerTextareaEl.value = textarea;
  openMentionAtCursor(textarea);
}

function onMentionPick(member: DeMember) {
  applyMentionSelection(getComposerTextarea(), member);
}

function onCompositionEndWithMention() {
  onCompositionEnd();
  scheduleMentionSync();
}

const canSend = computed(
  () =>
    !isEventCompleted.value &&
    !isAgentExecuting.value &&
    !sending.value &&
    !hasUploadingAttachment.value &&
    (draft.value.trim().length > 0 || doneAttachments.value.length > 0)
);

function clearComposerAttachments() {
  composerAttachments.value = [];
}

async function startStagedUpload(file: File) {
  const localKey = createLocalKey();
  const attachment: ComposerAttachment = {
    localKey,
    fileName: file.name,
    size: formatAttachmentSize(file.size),
    status: 'uploading',
    progress: 0
  };
  composerAttachments.value = [...composerAttachments.value, attachment];

  try {
    const uploaded = await eventStore.uploadStagedFile(
      eventStore.currentEventId,
      file,
      (progress) => {
        composerAttachments.value = composerAttachments.value.map((item) =>
          item.localKey === localKey ? { ...item, progress } : item
        );
      }
    );
    composerAttachments.value = composerAttachments.value.map((item) =>
      item.localKey === localKey
        ? { ...item, status: 'done', progress: 100, fileId: uploaded.id }
        : item
    );
  } catch (e) {
    const msg = e instanceof ApiError ? e.message : e instanceof Error ? e.message : '上传失败';
    composerAttachments.value = composerAttachments.value.map((item) =>
      item.localKey === localKey ? { ...item, status: 'error', errorMessage: msg } : item
    );
  }
}

async function removeAttachment(attachment: ComposerAttachment) {
  if (attachment.status === 'uploading') return;

  if (attachment.fileId) {
    try {
      await eventStore.deleteStagedFile(eventStore.currentEventId, attachment.fileId);
    } catch (e) {
      const msg = e instanceof ApiError ? e.message : e instanceof Error ? e.message : '移除失败';
      ElMessage.error(msg);
      return;
    }
  }

  composerAttachments.value = composerAttachments.value.filter(
    (item) => item.localKey !== attachment.localKey
  );
}

function stringifyStreamPayload(value: unknown) {
  if (value === undefined || value === null) return '';
  if (typeof value === 'string') return value;
  try {
    return JSON.stringify(value);
  } catch {
    return String(value);
  }
}

const messageFeedLayout = computed(() =>
  buildMessageFeedLayout(eventStore.currentMessages)
);

const feedItems = computed<ChatFeedItem[]>(() => {
  const items: ChatFeedItem[] = [];
  let lastShownMinutes: number | null = null;
  const createdAt = eventStore.currentEvent?.createdAt;

  for (const message of messageFeedLayout.value.visibleMessages) {
    const messageMinutes = parseMessageAtMinutes(message.at);
    const shouldShowTime =
      messageMinutes !== null &&
      (lastShownMinutes === null ||
        messageMinutes < lastShownMinutes ||
        messageMinutes - lastShownMinutes >= TIME_SEPARATOR_THRESHOLD_MINUTES);

    if (shouldShowTime) {
      const label = formatMessageTimeLabel(message.at, createdAt);
      items.push({
        kind: 'time',
        key: `time-${message.id}`,
        label
      });
      lastShownMinutes = messageMinutes;
    }

    items.push({
      kind: 'message',
      key: message.id,
      message
    });
  }

  return items;
});

const feedRenderSignature = computed(() =>
  eventStore.currentMessages
    .map((message) => {
      if (message.kind === 'agent') {
        const streamSignature = (message.streamParts ?? [])
          .map((part) =>
            [
              part.id,
              part.type,
              part.status ?? '',
              part.title ?? '',
              part.content ?? '',
              part.toolName ?? '',
              stringifyStreamPayload(part.toolInput),
              stringifyStreamPayload(part.toolOutput)
            ].join(':')
          )
          .join('|');
        return [
          message.id,
          message.kind,
          message.status,
          message.statusLabel,
          message.summary,
          message.displayText ?? '',
          message.protocolParseStatus ?? '',
          JSON.stringify(message.protocolPayload ?? null),
          streamSignature
        ].join(':');
      }

      if (message.kind === 'planning') {
        return [
          message.id,
          message.kind,
          message.description,
          message.planSteps.join('|'),
          message.assignees.join('|'),
          message.riskReview
        ].join(':');
      }

      if (message.kind === 'user_text') {
        return [message.id, message.kind, message.text].join(':');
      }
      return [message.id, message.kind].join(':');
    })
    .join('\n')
);

function isFeedNearBottom() {
  const feed = feedRef.value;
  if (!feed) return true;
  return feed.scrollHeight - feed.scrollTop - feed.clientHeight <= BOTTOM_PIN_THRESHOLD;
}

function onFeedScroll() {
  shouldPinToBottom.value = isFeedNearBottom();
}

function closestNestedScrollPanel(target: EventTarget | null): HTMLElement | null {
  if (!(target instanceof Element)) {
    return null;
  }
  return target.closest('.msg-nested-scroll');
}

function onFeedPointerOver(event: PointerEvent) {
  const toPanel = closestNestedScrollPanel(event.target);
  const fromPanel = closestNestedScrollPanel(event.relatedTarget);
  if (toPanel && !fromPanel) {
    nestedPointerDepth.value += 1;
  }
}

function onFeedPointerOut(event: PointerEvent) {
  const fromPanel = closestNestedScrollPanel(event.target);
  const toPanel = closestNestedScrollPanel(event.relatedTarget);
  if (fromPanel && !toPanel) {
    nestedPointerDepth.value = Math.max(0, nestedPointerDepth.value - 1);
  }
}

async function scrollFeedToBottom() {
  await nextTick();
  if (scrollAnimationFrame) {
    window.cancelAnimationFrame(scrollAnimationFrame);
  }
  scrollAnimationFrame = window.requestAnimationFrame(() => {
    const feed = feedRef.value;
    if (!feed) {
      scrollAnimationFrame = 0;
      return;
    }
    feed.scrollTop = feed.scrollHeight;
    shouldPinToBottom.value = true;
    scrollAnimationFrame = 0;
  });
}

async function scrollToMessage(messageId: string) {
  await nextTick();
  const feed = feedRef.value;
  if (!feed) return;
  const el = feed.querySelector(`[data-message-id="${messageId}"]`);
  if (el instanceof HTMLElement) {
    el.scrollIntoView({ behavior: 'smooth', block: 'center' });
    shouldPinToBottom.value = false;
  }
}

const composerPlaceholder = computed(() =>
  pendingHumanAction.value
    ? '请在上方卡片内回答待办问题…'
    : '输入消息，@成员，或发送文件…'
);

function pendingActionForMessage(message: DeMessage) {
  if (message.kind !== 'agent') return undefined;
  return pendingHumanActionForAgentMessage(
    message as DeMessageAgent,
    eventStore.currentDetail.pendingHumanActions,
    messageFeedLayout.value.visibleMessages
  );
}

function scheduleInitialScroll() {
  if (!eventStore.currentEventId) return;
  shouldPinToBottom.value = true;
  void scrollFeedToBottom();
  if (eventStore.currentMessages.length > 0) {
    pendingInitialScrollEventId.value = '';
  }
}

async function onTerminate() {
  if (eventStore.cancelling) return;
  if (!isAgentExecuting.value && !pendingHumanAction.value) return;
  try {
    await eventStore.cancelExecution();
    ElMessage.success('已终止当前执行');
  } catch (e) {
    const msg = e instanceof ApiError ? e.message : e instanceof Error ? e.message : '终止失败';
    ElMessage.error(msg);
  }
}

async function onSend() {
  if (!canSend.value) return;

  const fileIds = doneAttachments.value
    .map((item) => item.fileId)
    .filter((id): id is string => Boolean(id));
  const messageText = buildComposerMessageText(draft.value.trim());

  sending.value = true;
  try {
    if (messageText || fileIds.length) {
      const delivery = await eventStore.appendUserMessage(messageText, [], { fileIds });
      draft.value = '';
      if (delivery?.mode === 'agent_guidance') {
        ElMessage.success(delivery.message || '已发送给当前节点智能体');
      } else if (delivery?.mode === 'queued') {
        ElMessage.info(delivery.message || '当前节点正在执行，消息已保留');
      } else if (delivery?.mode === 'planning' || delivery?.mode === 'planning_revision') {
        ElMessage.info(delivery.message || '已发送给 Manager');
      } else if (delivery?.mode === 'plain') {
        if (delivery.message) ElMessage.success(delivery.message);
      } else if (delivery?.mode === 'direct_agent') {
        if (delivery.message) ElMessage.info(delivery.message);
      }
    } else {
      draft.value = '';
    }

    clearComposerAttachments();
  } catch (e) {
    const msg = e instanceof ApiError ? e.message : e instanceof Error ? e.message : '发送失败';
    ElMessage.error(msg);
  } finally {
    sending.value = false;
  }
}

function onPickFilesClick() {
  if (sending.value || hasUploadingAttachment.value) return;
  fileInput.value?.click();
}

function onFilesChange(e: Event) {
  const input = e.target as HTMLInputElement;
  const files = input.files ? Array.from(input.files) : [];
  input.value = '';
  if (!files.length) return;

  for (const file of files) {
    void startStagedUpload(file);
  }
}

function resolveComposerTextarea(e: KeyboardEvent): HTMLTextAreaElement | null {
  if (e.target instanceof HTMLTextAreaElement) return e.target;
  return getComposerTextarea();
}

function onKeydown(e: KeyboardEvent) {
  if (handleMentionKeydown(e, resolveComposerTextarea(e))) return;

  if (e.key !== 'Enter' || e.shiftKey) return;
  if (shouldIgnoreEnterForSend(e, composing)) return;
  e.preventDefault();
  if (isAgentExecuting.value) {
    void onTerminate();
    return;
  }
  if (canSend.value) onSend();
}

function onComposerResizeMove(e: PointerEvent) {
  if (!isComposerResizing.value) return;
  const deltaY = e.clientY - resizeStartY;
  composerInputHeight.value = clampComposerHeight(resizeStartHeight - deltaY);
}

function onComposerResizeEnd() {
  if (!isComposerResizing.value) return;
  isComposerResizing.value = false;
  window.removeEventListener('pointermove', onComposerResizeMove);
  window.removeEventListener('pointerup', onComposerResizeEnd);
  document.body.style.cursor = '';
  document.body.style.userSelect = '';
}

function onComposerResizeStart(e: PointerEvent) {
  e.preventDefault();
  isComposerResizing.value = true;
  resizeStartY = e.clientY;
  resizeStartHeight = composerInputHeight.value;
  document.body.style.cursor = 'ns-resize';
  document.body.style.userSelect = 'none';
  window.addEventListener('pointermove', onComposerResizeMove);
  window.addEventListener('pointerup', onComposerResizeEnd);
}

watch(
  () => eventStore.currentEventId,
  (eventId) => {
    pendingInitialScrollEventId.value = eventId;
    nestedPointerDepth.value = 0;
    clearComposerAttachments();
    closeMentionComposer();
    scheduleInitialScroll();
  },
  { flush: 'post' }
);

watch(mentionDisabled, (disabled) => {
  if (disabled) closeMentionComposer();
});

watch(
  () => eventStore.loading,
  (loading) => {
    if (!loading && pendingInitialScrollEventId.value === eventStore.currentEventId) {
      scheduleInitialScroll();
    }
  },
  { flush: 'post' }
);

watch(
  () => eventStore.consumeScrollToMessageId(),
  (messageId) => {
    if (messageId) void scrollToMessage(messageId);
  }
);

watch(
  feedRenderSignature,
  () => {
    if (
      pendingInitialScrollEventId.value === eventStore.currentEventId &&
      eventStore.currentMessages.length > 0
    ) {
      scheduleInitialScroll();
      return;
    }

    if (suspendPinToBottom.value) {
      return;
    }

    if (shouldPinToBottom.value) {
      void scrollFeedToBottom();
    }
  },
  { flush: 'post' }
);

onMounted(() => {
  scheduleInitialScroll();
});

onUnmounted(() => {
  onComposerResizeEnd();
  if (scrollAnimationFrame) {
    window.cancelAnimationFrame(scrollAnimationFrame);
  }
});

</script>

<template>
  <main class="center de-panel">
    <div
      ref="feedRef"
      class="feed feed-messages"
      @scroll="onFeedScroll"
      @pointerover="onFeedPointerOver"
      @pointerout="onFeedPointerOut"
    >
      <template v-for="item in feedItems" :key="item.key">
        <DateSeparator v-if="item.kind === 'time'" :label="item.label" />
        <template v-else>
          <div :data-message-id="item.message.id">
          <MessagePlanningCard
            v-if="item.message.kind === 'planning'"
            :message="item.message"
          />
          <MessageAgentCard
            v-else-if="item.message.kind === 'agent'"
            :message="item.message"
            :pending-action="pendingActionForMessage(item.message)"
            :allow-human-upload="highlightUpload"
          />
          <MessageUserText
            v-else-if="item.message.kind === 'user_text'"
            :message="item.message"
          />
          </div>
        </template>
      </template>
    </div>

    <footer class="composer de-composer-shell">
      <div
        v-if="composerMilestone"
        class="composer-milestone"
        :class="`composer-milestone--${composerMilestone.variant}`"
      >
        <div class="composer-milestone__body">
          <strong>{{ composerMilestone.title }}</strong>
          <span class="composer-milestone__text">{{ composerMilestone.text }}</span>
        </div>
        <el-button
          v-if="composerMilestone.showAcceptButton"
          type="primary"
          size="small"
          :loading="eventStore.acceptingEvent"
          @click="onAcceptMilestone"
        >
          确认验收
        </el-button>
      </div>
      <div class="composer-box de-composer-box">
        <button
          type="button"
          class="composer-resize-handle"
          :class="{ 'is-resizing': isComposerResizing }"
          aria-label="调整输入框高度"
          @pointerdown="onComposerResizeStart"
        />
        <el-input
          ref="composerInputRef"
          v-model="draft"
          class="composer-input"
          :style="{ height: `${composerInputHeight}px` }"
          type="textarea"
          :rows="1"
          resize="none"
          :placeholder="composerPlaceholder"
          @keydown="onKeydown"
          @input="scheduleMentionSync"
          @click="scheduleMentionSync"
          @select="scheduleMentionSync"
          @compositionstart="onCompositionStart"
          @compositionend="onCompositionEndWithMention"
        />
        <ComposerMentionPopover
          :open="mentionOpen"
          :coords="mentionCaretCoords"
          :members="mentionFilteredMembers"
          :highlight-index="mentionHighlightIndex"
          :textarea-el="composerTextareaEl"
          @pick="onMentionPick"
          @close="closeMentionComposer"
        />
        <ul v-if="composerAttachments.length" class="attachment-list">
          <li
            v-for="item in composerAttachments"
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
              {{ item.errorMessage || '上传失败' }}
            </span>
            <button
              type="button"
              class="attachment-remove"
              :disabled="item.status === 'uploading' || sending"
              aria-label="移除附件"
              @click="removeAttachment(item)"
            >
              ×
            </button>
          </li>
        </ul>
        <div class="composer-toolbar">
          <div class="composer-tools">
            <input
              ref="fileInput"
              type="file"
              class="file-input"
              multiple
              @change="onFilesChange"
            />
            <button
              type="button"
              class="ghost-icon composer-tool"
              :class="{ 'is-loading': hasUploadingAttachment, 'upload-highlight': highlightUpload }"
              :disabled="hasUploadingAttachment || sending"
              title="附件"
              @click="onPickFilesClick"
            >
              <el-icon><Paperclip /></el-icon>
            </button>
            <button type="button" class="ghost-icon composer-tool" title="表情">
              <el-icon><ChatDotRound /></el-icon>
            </button>
            <button
              type="button"
              class="ghost-icon composer-tool"
              title="@成员"
              :disabled="mentionDisabled"
              @click="onToolbarMentionClick"
            >
              @
            </button>
          </div>
          <div class="composer-actions">
            <el-button
              v-if="isAgentExecuting"
              type="danger"
              class="btn-stop"
              :loading="eventStore.cancelling"
              @click="onTerminate"
            >
              <el-icon><CircleClose /></el-icon>
              停止
            </el-button>
            <el-button
              v-else
              type="primary"
              circle
              class="btn-send"
              :icon="Promotion"
              :loading="sending"
              :disabled="!canSend"
              @click="onSend"
            />
          </div>
        </div>
      </div>
      </footer>
  </main>
</template>

<style scoped lang="scss">
@use '@/styles/mixins' as *;

.center {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-width: 0;
}


.ghost-icon {
  width: 36px;
  height: 36px;
  border: none;
  border-radius: var(--radius-sm);
  background: transparent;
  cursor: pointer;
  font-size: 16px;
  display: grid;
  place-items: center;
  color: var(--color-text-secondary);

  &:disabled {
    cursor: not-allowed;
    opacity: 0.55;
  }

  &:hover {
    background: var(--color-bg-page);
  }
}

.accepted-tag {
  @include status-pill('done');
  height: 32px;
  padding-inline: var(--space-4);
}

.file-input {
  display: none;
}

.feed {
  flex: 1;
  min-height: 0;
  overflow: auto;
  @include scroll-panel;
}

.composer-milestone {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--space-3);
  margin: 0 0 8px;
  padding: 10px 12px;
  border: 1px solid var(--color-primary-border);
  border-radius: var(--radius-md);
  background: var(--color-primary-soft);
  color: var(--color-primary);
  font-size: var(--de-font-sm);
  line-height: 1.55;

  &__body {
    flex: 1;
    min-width: 0;
  }

  &__text {
    display: block;
    margin-top: 4px;
    color: inherit;
    opacity: 0.92;
  }

  strong {
    display: block;
    font-weight: 600;
  }

  &--success {
    border-color: var(--color-success-border);
    background: var(--color-success-bg);
    color: var(--color-success);
  }

  &--danger {
    border-color: var(--color-danger-border);
    background: var(--color-danger-bg);
    color: var(--color-danger);
  }
}

.upload-highlight {
  color: var(--color-primary) !important;
  background: var(--color-primary-soft) !important;
}

.composer-box {
  :deep(.el-textarea__inner) {
    height: 100%;
    min-height: 0 !important;
    box-shadow: none;
    border: none;
    padding: 6px 0;
    line-height: 20px;
    resize: none;
  }
}

.composer-resize-handle {
  position: absolute;
  top: -5px;
  left: 14px;
  right: 14px;
  height: 10px;
  border: 0;
  padding: 0;
  background: transparent;
  cursor: ns-resize;

  &::after {
    content: '';
    position: absolute;
    top: 4px;
    left: 50%;
    width: 36px;
    height: 2px;
    border-radius: 999px;
    background: transparent;
    transform: translateX(-50%);
  }

  &:hover::after,
  &.is-resizing::after {
    background: var(--color-border-strong);
  }
}

.composer-input {
  width: 100%;
}

.composer-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
}

.composer-tools {
  display: flex;
  align-items: center;
  flex-shrink: 0;
  gap: 2px;
}

.composer-tool {
  width: 30px;
  height: 30px;
}

.composer-actions {
  display: flex;
  align-items: center;
  flex-shrink: 0;
}

.btn-send {
  width: 36px;
  height: 36px;
}

.btn-stop {
  min-width: 72px;
  font-weight: 600;
}

.attachment-list {
  margin: 0;
  padding: 0;
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.attachment-row {
  display: grid;
  grid-template-columns: 1fr auto;
  grid-template-rows: auto auto;
  align-items: center;
  gap: 4px 8px;
  padding: 6px 8px;
  border-radius: var(--radius-md);
  background: var(--color-surface-1);
  border: 1px solid var(--color-border);

  &[data-status='error'] {
    border-color: var(--de-danger-border);
    background: var(--color-danger-bg);
  }
}

.attachment-main {
  display: flex;
  align-items: baseline;
  gap: 8px;
  min-width: 0;
  grid-column: 1;
  grid-row: 1;
}

.attachment-name {
  font-size: 13px;
  font-weight: 500;
  color: var(--color-text);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.attachment-size {
  flex-shrink: 0;
  font-size: 12px;
  color: var(--color-text-muted);
}

.attachment-progress {
  grid-column: 1 / -1;
  grid-row: 2;
  width: 100%;
}

.attachment-error {
  grid-column: 1;
  grid-row: 2;
  font-size: var(--de-font-sm);
  color: var(--color-danger);
}

.attachment-remove {
  grid-column: 2;
  grid-row: 1 / span 2;
  align-self: center;
  width: 22px;
  height: 22px;
  border: 0;
  border-radius: 4px;
  background: transparent;
  color: var(--color-text-muted);
  font-size: 16px;
  line-height: 1;
  cursor: pointer;

  &:hover:not(:disabled) {
    background: var(--color-surface-2);
    color: var(--color-text);
  }

  &:disabled {
    opacity: 0.4;
    cursor: not-allowed;
  }
}
</style>
