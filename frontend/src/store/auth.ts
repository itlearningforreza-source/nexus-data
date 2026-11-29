import { create } from 'zustand';
import { api, getStoredUser, setStoredUser } from '@/lib/api';
import type { User } from '@/lib/types';

interface AuthState {
  user: User | null;
  initialized: boolean;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (name: string, email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  refreshMe: () => Promise<void>;
  setUser: (user: User | null) => void;
}

export const useAuth = create<AuthState>((set) => ({
  user: getStoredUser(),
  initialized: true,
  loading: false,

  async login(email, password) {
    set({ loading: true });
    try {
      const res = await api<{ access_token: string; user: User }>('/auth/login', {
        method: 'POST',
        body: { email, password },
      });
      setStoredUser(res.user);
      set({ user: res.user, loading: false });
    } catch (e) {
      set({ loading: false });
      throw e;
    }
  },

  async register(name, email, password) {
    set({ loading: true });
    try {
      const res = await api<{ access_token: string; user: User }>('/auth/register', {
        method: 'POST',
        body: { name, email, password },
      });
      setStoredUser(res.user);
      set({ user: res.user, loading: false });
    } catch (e) {
      set({ loading: false });
      throw e;
    }
  },

  async logout() {
    set({ loading: true });
    try {
      await api('/auth/logout', { method: 'POST' });
    } catch {
      // Server-side revocation may fail if already logged out; clear anyway.
    }
    setStoredUser(null);
    set({ user: null, loading: false });
  },

  async refreshMe() {
    try {
      const res = await api<{ user: User }>('/auth/me');
      setStoredUser(res.user);
      set({ user: res.user });
    } catch {
      // ignore — profile stays cached
    }
  },

  setUser(user) {
    setStoredUser(user);
    set({ user });
  },
}));

export async function refreshUserProfile() {
  await useAuth.getState().refreshMe();
}
