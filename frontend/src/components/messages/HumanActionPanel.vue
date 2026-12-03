<script setup lang="ts">
import { computed, reactive, ref } from 'vue';
import { ElButton, ElInput, ElMessage } from 'element-plus';
import type {
  DeAgentQuestion,
  DeHumanActionResolvePayload,
  DePendingHumanAction,
  DeQuestionKind
} from '@/types/workbench';
import { useWorkbenchEventStore } from '@/store/workbenchEvent';
import {
  choiceRequiresDetailText,
  humanActionSourceLabel,
  humanActionStatusLabel,
  questionChoicesForDisplay
} from '@/utils/workbenchDisplay';
import { ApiError } from '@/api/client';

const props = defineProps<{
  action: DePendingHumanAction;
  allowUpload?: boolean;
}>();

const eventStore = useWorkbenchEventStore();
const submitting = ref(false);
const flowSupplementText = ref('');
const openTexts = reactive<Record<number, string>>({});
const selectedChoice = reactive<Record<number, number>>({});
const choiceDetailTexts = reactive<Record<number, string>>({});

const actionId = computed(() => props.action.id ?? '');
const questions = computed(() => props.action.questions ?? []);

function inferQuestionKind(question: DeAgentQuestion): DeQuestionKind {
  if (question.questionKind) return question.questionKind;
  if (props.action.source === 'requires_human_review') return 'flow_gate';
  const choices = questionChoicesForDisplay(question);
  const intents = new Set(choices.map((c) => c.resolutionIntent ?? 'select'));
  if ((intents.has('confirm') || intents.has('supplement')) && !intents.has('select')) {
    return 'business';
  }
  return choices.length || question.options?.length ? 'business' : 'open';
}

const indexedQuestions = computed(() =>
  questions.value.map((q, questionIndex) => ({
    question: q,
    questionIndex,
    kind: inferQuestionKind(q)
  }))
);

const flowQuestions = computed(() =>
  indexedQuestions.value.filter((item) => item.kind === 'flow_gate')
);
const answerQuestions = computed(() =>
  indexedQuestions.value.filter((item) => item.kind === 'business' || item.kind === 'open')
);

const confirmChoice = computed(() => {
  const flow = flowQuestions.value[0];
  if (!flow) return null;
  if (flow.question.questionKind && flow.question.questionKind !== 'flow_gate') return null;
  if (!flow.question.questionKind && props.action.source !== 'requires_human_review') return null;
  const choices = questionChoicesForDisplay(flow.question);
  const idx = choices.findIndex((c) => c.resolutionIntent === 'confirm');
  if (idx < 0) return null;
  return { questionIndex: flow.questionIndex, choiceIndex: idx, label: choices[idx].label };
});

const showSendBar = computed(
  () => answerQuestions.value.length > 0 || flowQuestions.value.length > 0
);

function canSubmitAnswers(): boolean {
  for (const { question, questionIndex, kind } of answerQuestions.value) {
    if (question.required === false) continue;
    if (kind === 'open') {
      if (!(openTexts[questionIndex] ?? '').trim()) return false;
      continue;
    }
    const choiceIdx = selectedChoice[questionIndex];
    if (choiceIdx === undefined) return false;
    const choices = questionChoicesForDisplay(question);
    const label = choices[choiceIdx]?.label ?? '';
    if (choiceRequiresDetailText(label) && !(choiceDetailTexts[questionIndex] ?? '').trim()) {
      return false;
    }
  }
  return true;
}

const sendDisabled = computed(() => {
  if (submitting.value) return true;
  if (answerQuestions.value.length > 0) {
    return !canSubmitAnswers();
  }
  if (flowQuestions.value.length > 0) {
    return !(flowSupplementText.value ?? '').trim();
  }
  return true;
});

function selectChoice(questionIndex: number, choiceIndex: number) {
  selectedChoice[questionIndex] = choiceIndex;
}

function isChoiceSelected(questionIndex: number, choiceIndex: number): boolean {
  return selectedChoice[questionIndex] === choiceIndex;
}

async function runResolve(payload: DeHumanActionResolvePayload) {
  if (!actionId.value) {
    ElMessage.error('待办缺少 id');
    return;
  }
  submitting.value = true;
  try {
    const result = await eventStore.resolvePendingHumanAction(actionId.value, payload);
    if (result.delivery.mode === 'agent_guidance') {
      ElMessage.success(result.delivery.message || '已提交');
    }
  } catch (e) {
    const msg = e instanceof ApiError ? e.message : e instanceof Error ? e.message : '提交失败';
    ElMessage.error(msg);
  } finally {
    submitting.value = false;
  }
}

async function onConfirmContinue() {
  const choice = confirmChoice.value;
  if (!choice) return;
  await runResolve({
    resolutionIntent: 'confirm',
    questionIndex: choice.questionIndex,
    choiceIndex: choice.choiceIndex,
    label: choice.label
  });
}

async function onSend() {
  if (answerQuestions.value.length >= 2) {
    const answers = answerQuestions.value.map(({ question, questionIndex, kind }) => {
      const field = question.field ?? null;
      if (kind === 'open') {
        return {
          questionIndex,
          field,
          text: (openTexts[questionIndex] ?? '').trim()
        };
      }
      const choiceIdx = selectedChoice[questionIndex]!;
      const choices = questionChoicesForDisplay(question);
      const label = choices[choiceIdx]?.label ?? null;
      const detail = (choiceDetailTexts[questionIndex] ?? '').trim();
      return {
        questionIndex,
        field,
        choiceIndex: choiceIdx,
        label,
        text: detail || null
      };
    });
    await runResolve({ resolutionIntent: 'answer_form', answers });
    return;
  }

  if (answerQuestions.value.length === 1) {
    const { question, questionIndex, kind } = answerQuestions.value[0];
    if (kind === 'open') {
      await runResolve({
        resolutionIntent: 'select',
        questionIndex,
        detailText: (openTexts[questionIndex] ?? '').trim()
      });
      return;
    }
    const choiceIdx = selectedChoice[questionIndex];
    if (choiceIdx === undefined) return;
    const choices = questionChoicesForDisplay(question);
    const label = choices[choiceIdx]?.label;
    const detail = (choiceDetailTexts[questionIndex] ?? '').trim();
    await runResolve({
      resolutionIntent: 'select',
      questionIndex,
      choiceIndex: choiceIdx,
      label,
      detailText: detail || null
    });
    return;
  }

  const flow = flowQuestions.value[0];
  const detail = (flowSupplementText.value ?? '').trim();
  if (!detail) return;
  await runResolve({
    resolutionIntent: 'supplement',
    questionIndex: flow?.questionIndex ?? 0,
    detailText: detail
  });
}

function questionTitle(question: DeAgentQuestion): string {
  return question.field?.trim() || '';
}
</script>

<template>
  <section
    class="msg-human-action"
    :class="{
      'is-blocked': action.status === 'BLOCKED',
      'is-failed': action.status === 'FAILED'
    }"
  >
    <header class="msg-human-action-hd">
      <span class="msg-human-action-badge">{{ humanActionStatusLabel(action.status) }}</span>
      <span class="msg-human-action-source">{{ humanActionSourceLabel(action.source) }}</span>
    </header>

    <div v-if="flowQuestions.length" class="msg-human-action-section">
      <p v-if="flowQuestions.length && answerQuestions.length" class="msg-human-action-section-title">
        流程确认
      </p>
      <div
        v-for="{ question, questionIndex } in flowQuestions"
        :key="`flow-${questionIndex}`"
        class="msg-human-action-question"
      >
        <div class="msg-human-action-question-text">
          <strong v-if="questionTitle(question)">{{ questionTitle(question) }}：</strong>
          {{ question.reason }}
        </div>
        <div v-if="confirmChoice" class="msg-human-action-flow-actions">
          <ElButton
            type="primary"
            :loading="submitting"
            :disabled="submitting"
            @click="onConfirmContinue"
          >
            {{ confirmChoice.label || '确认并继续' }}
          </ElButton>
        </div>
        <ElInput
          v-model="flowSupplementText"
          type="textarea"
          :rows="3"
          placeholder="如需修改或补充，请在此说明…"
          class="msg-human-action-textarea"
        />
      </div>
    </div>

    <div v-if="answerQuestions.length" class="msg-human-action-section">
      <p v-if="flowQuestions.length && answerQuestions.length" class="msg-human-action-section-title">
        待补充信息
      </p>
      <div
        v-for="{ question, questionIndex, kind } in answerQuestions"
        :key="`ans-${questionIndex}`"
        class="msg-human-action-question"
      >
        <div class="msg-human-action-question-text">
          <strong v-if="questionTitle(question)">{{ questionTitle(question) }}：</strong>
          {{ question.reason }}
        </div>
        <div v-if="kind === 'business'" class="msg-human-action-options">
          <button
            v-for="(choice, choiceIndex) in questionChoicesForDisplay(question)"
            :key="choice.label"
            type="button"
            class="msg-human-action-option-btn"
            :class="{ 'is-selected': isChoiceSelected(questionIndex, choiceIndex) }"
            @click="selectChoice(questionIndex, choiceIndex)"
          >
            {{ choice.label }}
          </button>
        </div>
        <ElInput
          v-if="kind === 'open'"
          v-model="openTexts[questionIndex]"
          type="textarea"
          :rows="3"
          placeholder="请填写说明…"
          class="msg-human-action-textarea"
        />
        <ElInput
          v-else-if="
            selectedChoice[questionIndex] !== undefined &&
            choiceRequiresDetailText(
              questionChoicesForDisplay(question)[selectedChoice[questionIndex]]?.label ?? ''
            )
          "
          v-model="choiceDetailTexts[questionIndex]"
          type="textarea"
          :rows="2"
          placeholder="请补充说明…"
          class="msg-human-action-textarea"
        />
      </div>
    </div>

    <footer v-if="showSendBar" class="msg-human-action-footer">
      <ElButton
        type="primary"
        :loading="submitting"
        :disabled="sendDisabled"
        @click="onSend"
      >
        发送
      </ElButton>
    </footer>
  </section>
</template>

<style scoped lang="scss">
@use '@/styles/mixins' as *;

.msg-human-action {
  margin-top: var(--space-4);
  padding-top: var(--space-4);
  border-top: 1px solid var(--color-border);
}

.msg-human-action-hd {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: var(--space-2);
  margin-bottom: var(--space-3);
}

.msg-human-action-badge {
  @include status-pill('pending');
}

.msg-human-action.is-blocked .msg-human-action-badge {
  @include status-pill('blocked');
}

.msg-human-action.is-failed .msg-human-action-badge {
  @include status-pill('failed');
}

.msg-human-action-source {
  font-size: var(--de-font-sm);
  color: var(--color-text-secondary);
}

.msg-human-action-section-title {
  margin: 0 0 var(--space-2);
  font-size: var(--de-font-sm);
  font-weight: 600;
  color: var(--color-text-secondary);
}

.msg-human-action-question {
  padding: var(--space-2) var(--space-3);
  border-radius: var(--radius-md);
  border: 1px solid var(--color-border);
  background: var(--color-surface-1);
  font-size: var(--de-font-base);

  & + & {
    margin-top: var(--space-2);
  }
}

.msg-human-action-question-text {
  margin-bottom: var(--space-2);
  line-height: var(--de-leading-relaxed);
}

.msg-human-action-flow-actions {
  margin-bottom: var(--space-2);
}

.msg-human-action-options {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
  margin-bottom: var(--space-2);
}

.msg-human-action-option-btn {
  border: 1px solid var(--color-primary-border);
  background: var(--color-primary-soft);
  color: var(--color-primary);
  border-radius: var(--radius-pill);
  padding: 4px 10px;
  font-size: var(--de-font-sm);
  cursor: pointer;
  transition:
    background var(--transition-base),
    color var(--transition-base);

  &:hover {
    background: var(--color-primary);
    color: var(--color-surface-0);
  }

  &.is-selected {
    background: var(--color-primary);
    color: var(--color-surface-0);
    border-color: var(--color-primary);
  }
}

.msg-human-action-textarea {
  width: 100%;
}

.msg-human-action-footer {
  display: flex;
  justify-content: flex-end;
  margin-top: var(--space-3);
}
</style>
