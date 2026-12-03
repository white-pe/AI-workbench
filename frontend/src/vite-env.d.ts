/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_BASE_URL?: string;
  readonly VITE_GATEWAY_PROXY_TARGET?: string;
  readonly VITE_LINLI_CLIENT_ID?: string;
  readonly VITE_API_ENCRYPT_PUBLIC_KEY?: string;
  readonly VITE_API_DECRYPT_PRIVATE_KEY?: string;
  readonly VITE_DEV_DEFAULT_USER_ID?: string;
  readonly VITE_DEV_DEFAULT_USER_NICKNAME?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
