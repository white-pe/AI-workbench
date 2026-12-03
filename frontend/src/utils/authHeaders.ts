import { useAuthStore } from '@/store/auth';
import { getStoredUserIdString } from '@/utils/sessionIdentity';

export function buildAuthHeaders(): Record<string, string> {
  const auth = useAuthStore();
  const token = auth.accessToken;
  const clientId = auth.clientId;
  const userId = getStoredUserIdString();
  if (!token || !clientId || !userId) {
    throw new Error('未登录，请先登录');
  }
  const headers: Record<string, string> = {
    Authorization: `Bearer ${token}`,
    clientid: clientId,
    'X-Linli-User-Id': userId
  };
  const nickName = auth.nickName?.trim();
  if (nickName) {
    headers['X-Linli-User-Nickname'] = encodeURIComponent(nickName);
  }
  return headers;
}
