<script setup lang="ts">
import { computed } from 'vue';
import { WarningFilled } from '@element-plus/icons-vue';
import type { DeRiskItem } from '@/types/dashboard';
import type {
  DeRiskAssessment,
  DeRiskAssessmentLevel,
  DeRiskCheckStage,
  DeWorkflowStep
} from '@/types/workbench';

const props = defineProps<{
  items: DeRiskItem[];
  assessments?: DeRiskAssessment[];
  steps?: DeWorkflowStep[];
}>();

type AuditGroup = {
  key: string;
  title: string;
  context: string;
  records: DeRiskAssessment[];
  latestAt: string;
  level: DeRiskAssessmentLevel;
  shouldBlock: boolean;
};

const stageLabels: Record<DeRiskCheckStage, string> = {
  task_submission: '任务提交审查',
  planning_review: '规划方案审查',
  pre_node_execution: '执行前',
  post_node_execution: '输出后',
  execution_retry: '恢复执行前',
  workflow_exception: '流程异常审查',
  final_review: '流程最终复核'
};

const levelOrder: Record<DeRiskAssessmentLevel, number> = {
  none: 0,
  low: 1,
  medium: 2,
  high: 3,
  critical: 4
};

const stepByNodeId = computed(
  () => new Map((props.steps ?? []).filter((step) => step.nodeId).map((step) => [step.nodeId!, step]))
);

const auditTrail = computed(() => [...(props.assessments ?? [])].reverse());
const blockedCount = computed(
  () => (props.assessments ?? []).filter((assessment) => assessment.shouldBlock).length
);
const issueCount = computed(
  () => (props.assessments ?? []).filter((assessment) => assessment.overallRiskLevel !== 'none').length
);
const checkedNodeCount = computed(
  () => new Set((props.assessments ?? []).map(targetNodeId).filter(Boolean)).size
);

const auditGroups = computed<AuditGroup[]>(() => {
  const groups = new Map<string, AuditGroup>();

  for (const assessment of props.assessments ?? []) {
    const nodeId = targetNodeId(assessment);
    const step = nodeId ? stepByNodeId.value.get(nodeId) : undefined;
    const key = nodeId ? `node:${nodeId}` : `stage:${assessment.stage}`;
    const existing = groups.get(key);
    const group =
      existing ??
      {
        key,
        title: step?.title ?? (nodeId || stageLabels[assessment.stage]),
        context: nodeId ? step?.role ?? '工作流节点' : globalContext(assessment.stage),
        records: [],
        latestAt: assessment.createdAt,
        level: assessment.overallRiskLevel,
        shouldBlock: assessment.shouldBlock
      };

    group.records.push(assessment);
    if (assessment.createdAt > group.latestAt) {
      group.latestAt = assessment.createdAt;
    }
    if (levelOrder[assessment.overallRiskLevel] > levelOrder[group.level]) {
      group.level = assessment.overallRiskLevel;
    }
    group.shouldBlock ||= assessment.shouldBlock;
    groups.set(key, group);
  }

  return [...groups.values()]
    .map((group) => ({
      ...group,
      records: [...group.records].sort((a, b) => b.createdAt.localeCompare(a.createdAt))
    }))
    .sort((a, b) => b.latestAt.localeCompare(a.latestAt));
});

function targetNodeId(assessment: DeRiskAssessment) {
  const nodeId = assessment.target?.nodeId;
  return typeof nodeId === 'string' ? nodeId : '';
}

function globalContext(stage: DeRiskCheckStage) {
  return {
    task_submission: '用户输入与附件',
    planning_review: 'Manager 规划',
    pre_node_execution: '工作流节点',
    post_node_execution: '工作流节点',
    execution_retry: '流程恢复',
    workflow_exception: '系统状态',
    final_review: '全流程结果'
  }[stage];
}

function levelClass(level: DeRiskItem['level']) {
  return `level-${level}`;
}

function iconClass(level: DeRiskItem['level']) {
  return level === 'low' ? 'icon-low' : 'icon-alert';
}

function assessmentLabel(level: DeRiskAssessmentLevel) {
  return {
    none: '通过',
    low: '低风险',
    medium: '中风险',
    high: '高风险',
    critical: '严重风险'
  }[level];
}

function assessmentClass(level: DeRiskAssessmentLevel) {
  return `assessment-${level}`;
}

function groupStageSummary(group: AuditGroup) {
  return group.records.map((assessment) => stageLabels[assessment.stage]).join(' / ');
}

function scopeText(assessment: DeRiskAssessment) {
  const names: Record<string, string> = {
    prohibited_content: '违禁内容',
    information_fraud: '信息骗取',
    process_risk: '流程风险',
    system_risk: '系统风险'
  };
  return assessment.checkedScopes.map((scope) => names[scope] ?? scope).join(' / ');
}
</script>

<template>
  <section class="dash-card risk-card">
    <header class="card-hd monitor-header">
      <div>
        <h2 class="card-title">风险监控</h2>
        <p class="card-hint">关键风险优先，审查记录按流程节点归档</p>
      </div>
      <span v-if="auditTrail.length" class="saved-tag">已留痕</span>
    </header>

    <div v-if="auditTrail.length" class="risk-overview" aria-label="风险监控统计">
      <div class="overview-item">
        <strong>{{ auditTrail.length }}</strong>
        <span>总检查</span>
      </div>
      <div class="overview-item">
        <strong>{{ checkedNodeCount }}</strong>
        <span>覆盖节点</span>
      </div>
      <div class="overview-item" :class="{ warning: issueCount > 0 }">
        <strong>{{ issueCount }}</strong>
        <span>风险发现</span>
      </div>
      <div class="overview-item" :class="{ danger: blockedCount > 0 }">
        <strong>{{ blockedCount }}</strong>
        <span>已阻断</span>
      </div>
    </div>

    <section v-if="items.length" class="attention-section">
      <h3 class="section-title">需关注风险</h3>
      <ul class="risk-list">
        <li v-for="item in items" :key="item.id" class="risk-item">
          <el-icon class="risk-icon" :class="iconClass(item.level)">
            <WarningFilled />
          </el-icon>
          <div class="risk-body">
            <div class="risk-row-top">
              <span class="risk-title">{{ item.title }}</span>
              <span class="risk-level" :class="levelClass(item.level)">{{ item.levelLabel }}</span>
            </div>
            <div class="risk-row-bottom">
              <span class="risk-sub">{{ item.subtitle }}</span>
              <span class="risk-time">{{ item.time }}</span>
            </div>
          </div>
        </li>
      </ul>
    </section>
    <div v-else-if="auditTrail.length" class="passed-state">
      <span class="passed-dot" aria-hidden="true" />
      本次流程未发现需处置风险
    </div>
    <div v-else class="empty-state">尚无风险监控检查记录</div>

    <section v-if="auditGroups.length" class="audit-trail">
      <header class="audit-header">
        <h3 class="section-title">审查轨迹</h3>
        <span>{{ auditGroups.length }} 项 · 按节点合并</span>
      </header>
      <div class="audit-scroll">
        <details
          v-for="(group, index) in auditGroups"
          :key="group.key"
          class="audit-entry"
          :open="index === 0 || group.shouldBlock"
        >
          <summary>
            <span class="timeline-dot" :class="assessmentClass(group.level)" aria-hidden="true" />
            <span class="audit-main">
              <span class="audit-name">{{ group.title }}</span>
              <span class="audit-meta">{{ group.context }} · {{ groupStageSummary(group) }}</span>
            </span>
            <span class="audit-right">
              <span class="audit-level" :class="assessmentClass(group.level)">
                {{ assessmentLabel(group.level) }}
              </span>
              <span class="audit-time">{{ group.latestAt }}</span>
            </span>
          </summary>
          <div class="audit-detail">
            <article v-for="assessment in group.records" :key="assessment.id" class="audit-record">
              <header>
                <strong>{{ stageLabels[assessment.stage] }}</strong>
                <time>{{ assessment.createdAt }}</time>
              </header>
              <p class="audit-summary">{{ assessment.summary }}</p>
              <p class="audit-scopes">检查范围：{{ scopeText(assessment) }}</p>
              <ul v-if="assessment.findings.length" class="finding-list">
                <li v-for="finding in assessment.findings" :key="`${assessment.id}-${finding.subType}`">
                  <strong>{{ finding.subType }}</strong>
                  <span>{{ finding.reason || finding.evidence }}</span>
                </li>
              </ul>
            </article>
          </div>
        </details>
      </div>
    </section>

    <footer v-if="auditTrail.length" class="card-ft">检查结论与明细已写入事件审计记录</footer>
  </section>
</template>

<style scoped lang="scss">
.risk-card {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
}

.monitor-header {
  align-items: flex-start;
  margin-bottom: 0 !important;
}

.saved-tag {
  padding: 4px 10px;
  border: 1px solid var(--color-success-border);
  border-radius: var(--radius-pill);
  background: var(--color-success-bg);
  color: var(--color-success);
  font-size: 12px;
  font-weight: 600;
}

.risk-overview {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
}

.overview-item {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 9px 10px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface-1);

  strong {
    color: var(--color-text);
    font-family: var(--font-mono);
    font-size: 18px;
    line-height: 1.2;
  }

  span {
    color: var(--color-text-muted);
    font-size: 11px;
  }

  &.warning strong {
    color: var(--color-warning);
  }

  &.danger strong {
    color: var(--color-danger);
  }
}

.section-title {
  margin: 0;
  font-size: 13px;
  font-weight: 600;
  color: var(--color-text);
}

.attention-section {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.risk-list {
  max-height: 156px;
  overflow: auto;
  list-style: none;
  margin: 0;
  padding: 0 6px 0 0;
}

.empty-state {
  min-height: 124px;
  display: grid;
  place-items: center;
  color: var(--color-text-muted);
  font-size: 13px;
}

.passed-state {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 9px 12px;
  border: 1px solid var(--color-success-border);
  border-radius: var(--radius-md);
  background: var(--color-success-bg);
  color: var(--color-success);
  font-size: 13px;
  font-weight: 500;
}

.passed-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: currentColor;
}

.risk-item {
  display: flex;
  gap: 10px;
  padding: 10px 0;
  border-bottom: 1px solid var(--color-border);

  &:last-child {
    border-bottom: none;
  }
}

.risk-icon {
  flex-shrink: 0;
  font-size: 17px;
  margin-top: 2px;

  &.icon-alert {
    color: var(--color-danger);
  }

  &.icon-low {
    color: var(--color-text-muted);
  }
}

.risk-body {
  flex: 1;
  min-width: 0;
}

.risk-row-top,
.risk-row-bottom {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.risk-row-bottom {
  margin-top: 3px;
}

.risk-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--color-text);
}

.risk-sub,
.risk-time {
  font-size: 11px;
  color: var(--color-text-muted);
}

.risk-level {
  flex-shrink: 0;
  font-size: 11px;
  font-weight: 600;

  &.level-medium {
    color: var(--color-warning);
  }

  &.level-low {
    color: var(--color-success);
  }

  &.level-high {
    color: var(--color-danger);
  }
}

.audit-trail {
  padding-top: 11px;
  border-top: 1px solid var(--color-border);
}

.audit-header {
  display: flex;
  justify-content: space-between;
  margin-bottom: 8px;

  span {
    color: var(--color-text-muted);
    font-size: 11px;
  }
}

.audit-scroll {
  max-height: 302px;
  overflow-y: auto;
  padding-right: 5px;
}

.audit-entry {
  position: relative;
  padding: 4px 0;

  summary {
    display: grid;
    grid-template-columns: 14px minmax(0, 1fr) auto;
    gap: 8px;
    align-items: start;
    padding: 8px;
    border-radius: var(--radius-md);
    cursor: pointer;
    list-style: none;
    transition: background var(--transition-fast);

    &:hover {
      background: var(--color-surface-1);
    }
  }

  summary::-webkit-details-marker {
    display: none;
  }
}

.timeline-dot {
  width: 9px;
  height: 9px;
  margin-top: 5px;
  border-radius: 50%;
  background: var(--color-success);

  &.assessment-medium {
    background: var(--color-warning);
  }

  &.assessment-high,
  &.assessment-critical {
    background: var(--color-danger);
  }

  &.assessment-low {
    background: var(--color-text-muted);
  }
}

.audit-main,
.audit-right {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.audit-name {
  overflow: hidden;
  color: var(--color-text);
  font-size: 13px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.audit-meta {
  overflow: hidden;
  margin-top: 2px;
  color: var(--color-text-muted);
  font-size: 11px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.audit-right {
  align-items: flex-end;
  gap: 3px;
}

.audit-level {
  padding: 1px 7px;
  border-radius: var(--radius-pill);
  color: var(--color-success);
  background: var(--color-success-bg);
  font-size: 11px;
  font-weight: 600;

  &.assessment-low {
    color: var(--color-text-muted);
    background: var(--color-surface-2);
  }

  &.assessment-medium {
    color: var(--color-warning);
    background: var(--color-warning-bg);
  }

  &.assessment-high,
  &.assessment-critical {
    color: var(--color-danger);
    background: var(--color-danger-bg);
  }
}

.audit-time {
  color: var(--color-text-muted);
  font-family: var(--font-mono);
  font-size: 10px;
}

.audit-detail {
  margin: 2px 8px 4px 22px;
  padding: 0 10px;
  border-left: 1px solid var(--color-border);
}

.audit-record {
  padding: 8px 0;
  border-bottom: 1px dashed var(--color-border);

  &:last-child {
    border-bottom: none;
  }

  header {
    display: flex;
    justify-content: space-between;
    gap: 8px;
    font-size: 11px;
  }

  header strong {
    color: var(--color-text-secondary);
    font-weight: 600;
  }

  time {
    color: var(--color-text-muted);
    font-family: var(--font-mono);
  }
}

.audit-summary,
.audit-scopes {
  margin: 6px 0 0;
  font-size: 12px;
  line-height: 1.55;
}

.audit-summary {
  color: var(--color-text-secondary);
}

.audit-scopes {
  color: var(--color-text-muted);
}

.finding-list {
  margin: 7px 0 0;
  padding-left: 18px;
  color: var(--color-danger);
  font-size: 12px;

  strong {
    margin-right: 8px;
  }
}

.card-ft {
  padding-top: 2px;
  color: var(--color-text-muted);
  font-size: 11px;
}

@media (max-width: 760px) {
  .risk-overview {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
