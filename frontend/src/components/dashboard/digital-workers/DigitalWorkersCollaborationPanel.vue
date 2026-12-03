<script setup lang="ts">
import { computed } from 'vue';
import type { DeDashboardDigitalWorkersSnapshot } from '@/types/dashboard';
import { formatDigitalWorkersRate } from '@/utils/dashboardDigitalWorkers';

const props = defineProps<{
  snapshot: DeDashboardDigitalWorkersSnapshot;
}>();

const memberTotal = computed(
  () => props.snapshot.memberRoles.managers + props.snapshot.memberRoles.workers
);

const streamTotal = computed(() => props.snapshot.streamAnomalies.streamAnomalyTotal);
</script>

<template>
  <div class="digital-workers-collab">
    <div class="digital-workers-context digital-workers-collab-summary">
      <article class="dashboard-metric-tile">
        <span class="dashboard-metric-tile__label">成员行合计</span>
        <span class="dashboard-metric-tile__value">{{ memberTotal }}</span>
      </article>
      <article class="dashboard-metric-tile dashboard-metric-tile--tone-primary">
        <span class="dashboard-metric-tile__label">风险监控覆盖</span>
        <span class="dashboard-metric-tile__value">
          {{ formatDigitalWorkersRate(snapshot.riskCoverage.rate) }}
        </span>
      </article>
      <article
        class="dashboard-metric-tile"
        :class="{ 'dashboard-metric-tile--tone-warning': streamTotal > 0 }"
      >
        <span class="dashboard-metric-tile__label">流式异常合计</span>
        <span class="dashboard-metric-tile__value">{{ streamTotal }}</span>
      </article>
    </div>

    <div class="dashboard-trio-grid digital-workers-collab-detail-grid">
      <section class="dash-card overview-panel digital-workers-collab-panel">
        <header class="dashboard-panel-head">
          <h3 class="card-title">成员角色</h3>
          <p class="card-hint">各事件成员行累加，不按 Agent 去重</p>
        </header>
        <div class="digital-workers-collab-inner-grid">
          <article class="dashboard-metric-tile dashboard-metric-tile--compact">
            <span class="dashboard-metric-tile__label">编排 Manager</span>
            <span class="dashboard-metric-tile__value">{{ snapshot.memberRoles.managers }}</span>
          </article>
          <article class="dashboard-metric-tile dashboard-metric-tile--compact">
            <span class="dashboard-metric-tile__label">业务 Worker</span>
            <span class="dashboard-metric-tile__value">{{ snapshot.memberRoles.workers }}</span>
          </article>
          <article class="dashboard-metric-tile dashboard-metric-tile--compact">
            <span class="dashboard-metric-tile__label">合计</span>
            <span class="dashboard-metric-tile__value">{{ memberTotal }}</span>
          </article>
        </div>
      </section>

      <section class="dash-card overview-panel digital-workers-collab-panel">
        <header class="dashboard-panel-head dashboard-panel-head--split">
          <div>
            <h3 class="card-title">风险监控覆盖</h3>
            <p class="card-hint">已绑定风险监控专员的任务占比</p>
          </div>
          <div class="digital-workers-panel-stat">
            <strong>{{ snapshot.riskCoverage.withMonitor }}</strong>
            <span>/ {{ snapshot.riskCoverage.total }} 任务</span>
          </div>
        </header>
        <p class="digital-workers-collab-footnote">
          创建任务时选择或系统默认挂载风险监控专员。
        </p>
      </section>

      <section class="dash-card overview-panel digital-workers-collab-panel">
        <header class="dashboard-panel-head">
          <h3 class="card-title">流式异常</h3>
          <p class="card-hint">协议 JSON 分项相加，不去重</p>
        </header>
        <div class="digital-workers-collab-inner-grid digital-workers-collab-inner-grid--stack">
          <article class="dashboard-metric-tile dashboard-metric-tile--compact">
            <span class="dashboard-metric-tile__label">消息协议异常</span>
            <span class="dashboard-metric-tile__value">
              {{ snapshot.streamAnomalies.invalidOrMissingMessages }}
            </span>
          </article>
          <article class="dashboard-metric-tile dashboard-metric-tile--compact">
            <span class="dashboard-metric-tile__label">解析失败审计</span>
            <span class="dashboard-metric-tile__value">
              {{ snapshot.streamAnomalies.protocolParseFailedAudits }}
            </span>
          </article>
          <article class="dashboard-metric-tile dashboard-metric-tile--compact">
            <span class="dashboard-metric-tile__label">未解决待办</span>
            <span class="dashboard-metric-tile__value">
              {{ snapshot.streamAnomalies.unresolvedProtocolPending }}
            </span>
          </article>
        </div>
      </section>
    </div>

    <div class="dashboard-trio-grid digital-workers-duo-grid digital-workers-collab-wide-grid">
      <section class="dash-card overview-panel digital-workers-collab-panel">
        <header class="dashboard-panel-head">
          <h3 class="card-title">离线告警</h3>
          <p class="card-hint">目录离线且仍有执行中节点</p>
        </header>
        <div class="digital-workers-rank-wrap digital-workers-rank-wrap--compact">
          <table v-if="snapshot.offlineAlerts.length" class="dashboard-rank-table">
            <thead>
              <tr>
                <th scope="col">Agent</th>
                <th scope="col" class="dashboard-rank-table__num">执行中节点</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in snapshot.offlineAlerts" :key="item.agentId">
                <td>{{ item.label }}</td>
                <td class="dashboard-rank-table__num">{{ item.activeStepCount }}</td>
              </tr>
            </tbody>
          </table>
          <p v-else class="overview-empty__hint">当前无离线告警</p>
        </div>
      </section>

      <section class="dash-card overview-panel digital-workers-collab-panel">
        <header class="dashboard-panel-head">
          <h3 class="card-title">活跃排行</h3>
          <p class="card-hint">最忙 / 低活跃 Top（近 {{ snapshot.lowActivityRecentDays }} 天）</p>
        </header>
        <div class="digital-workers-collab-tops">
          <div class="digital-workers-collab-tops__col">
            <h4 class="digital-workers-collab-tops__title">最忙</h4>
            <div class="digital-workers-rank-wrap digital-workers-rank-wrap--compact">
              <table v-if="snapshot.busiestAgents.length" class="dashboard-rank-table">
                <thead>
                  <tr>
                    <th scope="col">Agent</th>
                    <th scope="col" class="dashboard-rank-table__num">活跃次数</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="item in snapshot.busiestAgents" :key="item.id">
                    <td>{{ item.label }}</td>
                    <td class="dashboard-rank-table__num">{{ item.count }}</td>
                  </tr>
                </tbody>
              </table>
              <p v-else class="overview-empty__hint">暂无数据</p>
            </div>
          </div>
          <div class="digital-workers-collab-tops__col">
            <h4 class="digital-workers-collab-tops__title">低活跃</h4>
            <div class="digital-workers-rank-wrap digital-workers-rank-wrap--compact">
              <table v-if="snapshot.lowActivityAgents.length" class="dashboard-rank-table">
                <thead>
                  <tr>
                    <th scope="col">Agent</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="item in snapshot.lowActivityAgents" :key="item.id">
                    <td>{{ item.label }}</td>
                  </tr>
                </tbody>
              </table>
              <p v-else class="overview-empty__hint">暂无数据</p>
            </div>
          </div>
        </div>
      </section>
    </div>
  </div>
</template>
