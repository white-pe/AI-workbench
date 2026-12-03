import { fileURLToPath, URL } from 'node:url';
import { defineConfig, loadEnv } from 'vite';
import vue from '@vitejs/plugin-vue';

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '');
  const gatewayTarget = env.VITE_GATEWAY_PROXY_TARGET || 'http://localhost:8080';

  return {
    // base: '/ai-workbench/',
    plugins: [vue()],
    test: {
      environment: 'node',
      include: ['src/**/*.test.ts'],
      setupFiles: ['src/test/setup/vitest.setup.ts']
    },
    resolve: {
      alias: {
        '@': fileURLToPath(new URL('./src', import.meta.url))
      }
    },
    server: {
      port: 5173,
      proxy: {
        '/workbench/api': {
          target: gatewayTarget,
          changeOrigin: true,
          timeout: 0,
          proxyTimeout: 0
        },
        '/api': {
          target: 'http://127.0.0.1:9001',
          changeOrigin: true
        },
        '/auth': {
          target: gatewayTarget,
          changeOrigin: true
        },
        '/system': {
          target: gatewayTarget,
          changeOrigin: true
        }
      }
    }
  };
});
