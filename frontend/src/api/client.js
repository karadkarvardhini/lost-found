import { auth } from '../firebase/config';

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || (import.meta.env.DEV ? 'http://localhost:8000' : '');
export const DEMO_TOKEN_KEY = 'lfd_demo_token';
export const DEMO_USER_KEY = 'lfd_demo_user';

export async function apiRequest(path, options = {}) {
  const headers = new Headers(options.headers || {});

  if (auth?.currentUser) {
    const token = await auth.currentUser.getIdToken();
    headers.set('Authorization', `Bearer ${token}`);
  } else {
    const demoToken = localStorage.getItem(DEMO_TOKEN_KEY);
    if (demoToken) {
      headers.set('Authorization', `Bearer ${demoToken}`);
    }
  }

  if (!(options.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
  });

  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const data = await response.json();
      message = data.detail || data.message || message;
    } catch {
      // ignore non-JSON error body
    }
    throw new Error(message);
  }

  return response.json();
}

export function getApiBaseUrl() {
  return API_BASE_URL;
}
