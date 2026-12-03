<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue';
import {
  ArrowLeft,
  ArrowRight,
  CircleCheckFilled,
  FullScreen,
  Loading,
  Monitor,
  Picture
} from '@element-plus/icons-vue';
import {
  canLoadScreenshotPath,
  resolveScreenshotImageLoad,
  screenshotAccessForPath,
  screenshotAccessReadyForOss
} from '@/api/browserScreenshots';
import { useWorkbenchEventStore } from '@/store/workbenchEvent';
import type { DeScreenshotAccessState, DeStreamPart } from '@/types/workbench';
import {
  buildBrowserExecutionScreenshots,
  type BrowserExecutionScreenshot
} from '@/utils/browserScreenshots';

const props = defineProps<{
  eventId: string;
  screenshots?: BrowserExecutionScreenshot[];
  streamParts?: DeStreamPart[];
  screenshotAccessByPath?: Record<string, DeScreenshotAccessState>;
  compact?: boolean;
}>();

const eventStore = useWorkbenchEventStore();

const screenshotAccessMap = computed<Record<string, DeScreenshotAccessState>>(
  () => props.screenshotAccessByPath ?? eventStore.screenshotAccessByPath
);

const screenshots = computed(() =>
  props.screenshots ?? buildBrowserExecutionScreenshots(props.streamParts ?? [])
);
const activeIndex = ref(0);
const dialogVisible = ref(false);
const imageUrls = ref<Record<string, string>>({});
const failedPaths = ref(new Set<string>());
const loadingPaths = ref(new Set<string>());
const ingestTimeoutIds = new Map<string, ReturnType<typeof setTimeout>>();
let loadGeneration = 0;
const INGEST_TIMEOUT_MS = 30_000;
const PRELOAD_CONCURRENCY = 4;
let preloadRunGeneration = 0;
const preloadPendingPaths: string[] = [];
let preloadInFlight = 0;

const activeScreenshot = computed(() => screenshots.value[activeIndex.value]);
const activeUrl = computed(() =>
  activeScreenshot.value ? imageUrls.value[activeScreenshot.value.path] : undefined
);
const screenshotSignature = computed(() =>
  screenshots.value.map((item) => `${item.id}:${item.path}`).join('|')
);
const activeStepLabel = computed(() =>
  activeScreenshot.value ? `${activeIndex.value + 1} / ${screenshots.value.length}` : '0 / 0'
);

function showLatestScreenshot() {
  activeIndex.value = screenshots.value.length ? screenshots.value.length - 1 : 0;
}

function revokeBlobUrl(url: string) {
  if (url.startsWith('blob:')) {
    URL.revokeObjectURL(url);
  }
}

function revokeImageUrls(urls: Record<string, string>) {
  for (const url of Object.values(urls)) {
    revokeBlobUrl(url);
  }
}

function clearImageUrls() {
  revokeImageUrls(imageUrls.value);
  imageUrls.value = {};
}

function markPathLoaded(path: string, url: string) {
  imageUrls.value = { ...imageUrls.value, [path]: url };
  const failed = new Set(failedPaths.value);
  failed.delete(path);
  failedPaths.value = failed;
}

async function warmImageAsync(path: string): Promise<{ displayUrl: string; revokeOnCleanup: boolean }> {
  const resolved = await resolveScreenshotImageLoad(path, screenshotAccessMap.value);
  await new Promise<void>((resolve, reject) => {
    const image = new Image();
    image.decoding = 'async';
    image.onload = () => resolve();
    image.onerror = () => reject(new Error('image decode failed'));
    image.src = resolved.displayUrl;
  });
  return resolved;
}

function clearPreloadQueue() {
  preloadPendingPaths.length = 0;
}

function isPathResolved(path: string): boolean {
  return Boolean(imageUrls.value[path]) || failedPaths.value.has(path);
}

function markPathLoading(path: string, loading: boolean) {
  const next = new Set(loadingPaths.value);
  if (loading) next.add(path);
  else next.delete(path);
  loadingPaths.value = next;
}

function drainPreloadQueue(generation: number) {
  if (generation !== preloadRunGeneration) return;
  while (preloadInFlight < PRELOAD_CONCURRENCY && preloadPendingPaths.length > 0) {
    const path = preloadPendingPaths.shift();
    if (!path || isPathResolved(path) || loadingPaths.value.has(path)) continue;
    void fetchScreenshotPath(path, generation);
  }
}

function enqueuePreloadPaths(paths: string[], generation: number) {
  for (const path of paths) {
    if (!path || isPathResolved(path) || loadingPaths.value.has(path)) continue;
    if (preloadPendingPaths.includes(path)) continue;
    if (!canLoadScreenshotPath(path, screenshotAccessMap.value)) continue;
    preloadPendingPaths.push(path);
  }
  drainPreloadQueue(generation);
}

async function fetchScreenshotPath(path: string, generation: number, options?: { priority?: boolean }) {
  if (generation !== preloadRunGeneration && generation !== loadGeneration) return;
  if (!path || isPathResolved(path) || loadingPaths.value.has(path)) return;
  if (failedPaths.value.has(path)) return;
  if (!canLoadScreenshotPath(path, screenshotAccessMap.value)) return;

  const bypassConcurrency = options?.priority === true;
  if (!bypassConcurrency && preloadInFlight >= PRELOAD_CONCURRENCY) {
    if (!preloadPendingPaths.includes(path)) preloadPendingPaths.unshift(path);
    return;
  }

  if (!bypassConcurrency) preloadInFlight += 1;
  markPathLoading(path, true);
  try {
    const resolved = await warmImageAsync(path);
    if (generation !== preloadRunGeneration) {
      if (resolved.revokeOnCleanup) revokeBlobUrl(resolved.displayUrl);
      return;
    }
    const previous = imageUrls.value[path];
    if (previous) revokeBlobUrl(previous);
    markPathLoaded(path, resolved.displayUrl);
    clearIngestTimeout(path);
  } catch {
    if (generation === preloadRunGeneration) markPathFailed(path);
  } finally {
    markPathLoading(path, false);
    if (!bypassConcurrency) {
      preloadInFlight = Math.max(0, preloadInFlight - 1);
      drainPreloadQueue(generation);
    }
  }
}

function clearIngestTimeout(path: string) {
  const timerId = ingestTimeoutIds.get(path);
  if (timerId === undefined) return;
  clearTimeout(timerId);
  ingestTimeoutIds.delete(path);
}

function clearAllIngestTimeouts() {
  for (const timerId of ingestTimeoutIds.values()) {
    clearTimeout(timerId);
  }
  ingestTimeoutIds.clear();
}

function markPathFailed(path: string) {
  failedPaths.value = new Set([...failedPaths.value, path]);
  clearIngestTimeout(path);
}

function scheduleIngestTimeout(path: string, generation: number) {
  if (!path || ingestTimeoutIds.has(path) || failedPaths.value.has(path)) return;
  const timerId = setTimeout(() => {
    ingestTimeoutIds.delete(path);
    if (generation !== loadGeneration) return;
    if (canLoadScreenshotPath(path, screenshotAccessMap.value)) return;
    markPathFailed(path);
  }, INGEST_TIMEOUT_MS);
  ingestTimeoutIds.set(path, timerId);
}

function syncFailedPathsFromStore() {
  const next = new Set(failedPaths.value);
  for (const path of eventStore.screenshotIngestFailedPaths) {
    next.add(path);
    clearIngestTimeout(path);
  }
  failedPaths.value = next;
}

function clearResolvedFailedPaths() {
  const next = new Set(failedPaths.value);
  let changed = false;
  for (const path of screenshots.value.map((item) => item.path)) {
    if (!next.has(path)) continue;
    if (!canLoadScreenshotPath(path, screenshotAccessMap.value)) continue;
    next.delete(path);
    clearIngestTimeout(path);
    changed = true;
  }
  if (changed) failedPaths.value = next;
}

function preloadablePaths() {
  const activePath = activeScreenshot.value?.path;
  const allPaths = [...new Set(screenshots.value.map((item) => item.path).filter(Boolean))];
  if (!activePath) return allPaths;
  const rest = allPaths.filter((path) => path !== activePath);
  return [activePath, ...rest.slice().reverse()];
}

function preloadAllScreenshots() {
  preloadRunGeneration = loadGeneration;
  const generation = preloadRunGeneration;
  clearPreloadQueue();
  const paths = preloadablePaths();
  const [activePath, ...rest] = paths;
  if (activePath) void fetchScreenshotPath(activePath, generation, { priority: true });
  enqueuePreloadPaths(rest, generation);
}

function selectScreenshot(index: number) {
  if (index < 0 || index >= screenshots.value.length) return;
  activeIndex.value = index;
}

function markImageFailed(path: string) {
  failedPaths.value = new Set([...failedPaths.value, path]);
}

function shiftScreenshot(delta: number) {
  if (!screenshots.value.length) return;
  const next = (activeIndex.value + delta + screenshots.value.length) % screenshots.value.length;
  selectScreenshot(next);
}

watch(
  screenshotSignature,
  () => {
    if (!screenshots.value.length) {
      activeIndex.value = 0;
      loadGeneration += 1;
      clearAllIngestTimeouts();
      clearPreloadQueue();
      clearImageUrls();
      return;
    }
    loadGeneration += 1;
    showLatestScreenshot();
    const livePaths = new Set(screenshots.value.map((item) => item.path));
    const nextUrls: Record<string, string> = {};
    for (const [path, url] of Object.entries(imageUrls.value)) {
      if (livePaths.has(path)) {
        nextUrls[path] = url;
      } else {
        revokeBlobUrl(url);
      }
    }
    imageUrls.value = nextUrls;
    for (const path of [...ingestTimeoutIds.keys()]) {
      if (!livePaths.has(path)) clearIngestTimeout(path);
    }
    const generation = loadGeneration;
    for (const path of livePaths) {
      scheduleIngestTimeout(path, generation);
    }
    syncFailedPathsFromStore();
    preloadAllScreenshots();
  },
  { immediate: true }
);

watch(
  () => activeScreenshot.value?.path,
  () => preloadAllScreenshots(),
  { immediate: true }
);

function invalidateBackendBlobCacheOnOssReady() {
  const nextUrls: Record<string, string> = { ...imageUrls.value };
  let changed = false;
  for (const item of screenshots.value) {
    const path = item.path;
    const url = nextUrls[path];
    if (!url?.startsWith('blob:')) continue;
    const access = screenshotAccessForPath(path, screenshotAccessMap.value);
    if (!screenshotAccessReadyForOss(access)) continue;
    revokeBlobUrl(url);
    delete nextUrls[path];
    changed = true;
  }
  if (changed) imageUrls.value = nextUrls;
}

watch(
  screenshotAccessMap,
  () => {
    clearResolvedFailedPaths();
    invalidateBackendBlobCacheOnOssReady();
    preloadAllScreenshots();
  },
  { deep: true }
);

watch(
  () => eventStore.screenshotIngestFailedPaths,
  () => {
    syncFailedPathsFromStore();
  },
  { deep: true }
);

watch(
  () => props.eventId,
  () => {
    loadGeneration += 1;
    showLatestScreenshot();
    failedPaths.value = new Set();
    loadingPaths.value = new Set();
    clearAllIngestTimeouts();
    clearPreloadQueue();
    clearImageUrls();
  }
);

onBeforeUnmount(() => {
  loadGeneration += 1;
  clearAllIngestTimeouts();
  clearPreloadQueue();
  clearImageUrls();
});
</script>

<template>
  <section
    v-if="screenshots.length"
    class="browser-screenshots"
    :class="{ 'browser-screenshots--compact': compact }"
    aria-label="浏览器执行截图"
  >
    <header class="browser-screenshots__header">
      <span class="browser-screenshots__title">
        <el-icon><Monitor /></el-icon>
        浏览器实时视图
      </span>
      <span class="browser-screenshots__count">{{ activeStepLabel }}</span>
    </header>

    <div class="browser-screenshots__viewer-wrap">
      <button
        type="button"
        class="browser-screenshots__nav browser-screenshots__nav--left"
        :disabled="screenshots.length <= 1"
        aria-label="上一张浏览器截图"
        @click="shiftScreenshot(-1)"
      >
        <el-icon><ArrowLeft /></el-icon>
      </button>

      <button
        type="button"
        class="browser-screenshots__viewer"
        :disabled="!activeUrl"
        aria-label="打开浏览器执行截图大图"
        @click="dialogVisible = true"
      >
        <img
          v-if="activeUrl && activeScreenshot && !failedPaths.has(activeScreenshot.path)"
          :src="activeUrl"
          :alt="`浏览器执行截图：${activeScreenshot.filename}`"
          decoding="async"
          fetchpriority="high"
          @error="markImageFailed(activeScreenshot.path)"
        />
        <span v-else class="browser-screenshots__placeholder">
          <el-icon :class="{ 'is-loading': activeScreenshot && loadingPaths.has(activeScreenshot.path) }">
            <Loading v-if="activeScreenshot && loadingPaths.has(activeScreenshot.path)" />
            <Picture v-else />
          </el-icon>
          {{ activeScreenshot && failedPaths.has(activeScreenshot.path) ? '截图加载失败' : '截图加载中…' }}
        </span>
        <span v-if="activeScreenshot" class="browser-screenshots__viewer-caption">
          <span>步骤 {{ activeIndex + 1 }}</span>
          <strong>{{ activeScreenshot.filename }}</strong>
          <el-icon><FullScreen /></el-icon>
        </span>
      </button>

      <button
        type="button"
        class="browser-screenshots__nav browser-screenshots__nav--right"
        :disabled="screenshots.length <= 1"
        aria-label="下一张浏览器截图"
        @click="shiftScreenshot(1)"
      >
        <el-icon><ArrowRight /></el-icon>
      </button>
    </div>

    <ol class="browser-screenshots__steps">
      <li v-for="(screenshot, index) in screenshots" :key="screenshot.id">
        <button
          type="button"
          class="browser-screenshots__step"
          :class="{ 'is-active': index === activeIndex }"
          :aria-label="`查看步骤 ${index + 1} 截图：${screenshot.filename}`"
          :aria-pressed="index === activeIndex"
          @click="selectScreenshot(index)"
        >
          <span class="browser-screenshots__thumb">
            <img
              v-if="imageUrls[screenshot.path] && !failedPaths.has(screenshot.path)"
              :src="imageUrls[screenshot.path]"
              :alt="`步骤 ${index + 1} 缩略图`"
              decoding="async"
              @error="markImageFailed(screenshot.path)"
            />
            <el-icon v-else :class="{ 'is-loading': loadingPaths.has(screenshot.path) }">
              <Loading v-if="loadingPaths.has(screenshot.path)" />
              <span v-else>{{ index + 1 }}</span>
            </el-icon>
          </span>
          <span class="browser-screenshots__step-name">步骤 {{ index + 1 }}</span>
          <el-icon v-if="screenshot.status === 'done'" class="browser-screenshots__done">
            <CircleCheckFilled />
          </el-icon>
        </button>
      </li>
    </ol>

    <el-dialog
      v-model="dialogVisible"
      title="浏览器执行截图"
      width="min(1120px, 92vw)"
      append-to-body
      align-center
      destroy-on-close
    >
      <img
        v-if="activeUrl && activeScreenshot && !failedPaths.has(activeScreenshot.path)"
        class="browser-screenshots__dialog-image"
        :src="activeUrl"
        :alt="`浏览器执行截图大图：${activeScreenshot.filename}`"
        decoding="async"
        @error="markImageFailed(activeScreenshot.path)"
      />
    </el-dialog>
  </section>
</template>

<style scoped lang="scss">
.browser-screenshots--compact {
  margin-top: var(--space-2);
  padding: var(--space-2);
}

.browser-screenshots--compact .browser-screenshots__viewer {
  min-height: 120px;
}

.browser-screenshots {
  display: grid;
  gap: var(--space-3);
  margin-top: var(--space-2);
  padding: var(--space-3);
  border: 1px solid var(--stream-fold-border, var(--color-border));
  border-radius: var(--radius-lg);
  background: var(--stream-fold-bg, var(--color-surface-1));
}

.browser-screenshots__header,
.browser-screenshots__title,
.browser-screenshots__viewer-caption,
.browser-screenshots__step {
  display: flex;
  align-items: center;
}

.browser-screenshots__header {
  justify-content: space-between;
  gap: var(--de-space-2);
}

.browser-screenshots__title {
  gap: 6px;
  color: var(--color-text);
  font-size: var(--de-font-sm);
  font-weight: 700;
}

.browser-screenshots__count {
  padding: 2px 8px;
  border-radius: var(--radius-pill);
  background: var(--de-primary-soft);
  color: var(--color-primary);
  font-size: var(--de-font-xs);
  font-weight: 700;
}

.browser-screenshots__viewer-wrap {
  position: relative;
  min-width: 0;
}

.browser-screenshots__viewer {
  position: relative;
  display: block;
  width: 100%;
  min-height: 160px;
  aspect-ratio: 16 / 10;
  padding: 0;
  overflow: hidden;
  border: 1px solid var(--de-primary-border);
  border-radius: var(--radius-md);
  background: var(--color-surface-2);
  cursor: zoom-in;
  transition: border-color var(--de-transition-base), box-shadow var(--de-transition-base);

  &:hover:not(:disabled),
  &:focus-visible {
    border-color: var(--color-primary);
    box-shadow: var(--de-focus-ring);
    outline: none;
  }

  &:disabled {
    cursor: default;
  }

  > img {
    display: block;
    width: 100%;
    height: 100%;
    object-fit: contain;
    background: var(--color-surface-0);
  }
}

.browser-screenshots__placeholder {
  display: flex;
  height: 100%;
  min-height: 160px;
  align-items: center;
  justify-content: center;
  gap: var(--de-space-2);
  color: var(--color-text-muted);
  font-size: var(--de-font-sm);
}

.browser-screenshots__nav {
  position: absolute;
  top: 50%;
  z-index: 2;
  display: grid;
  width: 30px;
  height: 30px;
  padding: 0;
  place-items: center;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-pill);
  background: color-mix(in srgb, var(--color-bg-elevated) 92%, transparent);
  color: var(--color-primary);
  cursor: pointer;
  box-shadow: var(--shadow-card);
  transform: translateY(-50%);
  transition:
    opacity var(--de-transition-base),
    border-color var(--de-transition-base),
    box-shadow var(--de-transition-base);

  &:hover:not(:disabled),
  &:focus-visible {
    border-color: var(--color-primary);
    box-shadow: var(--de-focus-ring);
    outline: none;
  }

  &:disabled {
    opacity: 0.38;
    cursor: not-allowed;
  }
}

.browser-screenshots__nav--left {
  left: 6px;
}

.browser-screenshots__nav--right {
  right: 6px;
}

.browser-screenshots__viewer-caption {
  position: absolute;
  right: var(--de-space-2);
  bottom: var(--de-space-2);
  left: var(--de-space-2);
  gap: var(--de-space-2);
  padding: 6px 8px;
  border-radius: var(--radius-sm);
  background: color-mix(in srgb, var(--color-surface-0) 90%, transparent);
  color: var(--color-text-secondary);
  font-size: var(--de-font-xs);
  text-align: left;
  backdrop-filter: blur(6px);

  strong {
    min-width: 0;
    flex: 1;
    overflow: hidden;
    color: var(--color-text);
    text-overflow: ellipsis;
    white-space: nowrap;
  }
}

.browser-screenshots__steps {
  display: flex;
  gap: 6px;
  margin: 0;
  padding: 0;
  list-style: none;
  overflow-x: auto;
  overscroll-behavior-x: contain;
}

.browser-screenshots__step {
  width: 82px;
  min-height: 56px;
  flex: 0 0 auto;
  flex-direction: column;
  justify-content: center;
  gap: 4px;
  padding: 5px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface-0);
  color: var(--color-text-secondary);
  cursor: pointer;
  text-align: left;
  transition: border-color var(--de-transition-base), background var(--de-transition-base);

  &:hover,
  &:focus-visible,
  &.is-active {
    border-color: var(--de-primary-border);
    background: var(--de-primary-soft);
    outline: none;
  }
}

.browser-screenshots__thumb {
  display: grid;
  width: 66px;
  height: 38px;
  flex: 0 0 auto;
  overflow: hidden;
  place-items: center;
  border-radius: var(--radius-sm);
  background: var(--color-surface-2);
  color: var(--color-primary);

  img {
    width: 100%;
    height: 100%;
    object-fit: cover;
  }
}

.browser-screenshots__step-name {
  max-width: 100%;
  overflow: hidden;
  font-size: 10px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.browser-screenshots__done {
  color: var(--color-success);
}

.browser-screenshots__dialog-image {
  display: block;
  width: 100%;
  max-height: min(76vh, 860px);
  object-fit: contain;
}

.is-loading {
  animation: browser-screenshot-spin 0.9s linear infinite;
}

@keyframes browser-screenshot-spin {
  to {
    transform: rotate(360deg);
  }
}

@media (prefers-reduced-motion: reduce) {
  .is-loading {
    animation: none;
  }
}
</style>
