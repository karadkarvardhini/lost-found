import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { collection, onSnapshot, query, where } from 'firebase/firestore';
import { db } from '../firebase/config';
import { apiRequest } from '../api/client';
import { useAuth } from './AuthContext';

const NotificationContext = createContext(null);

function normalizeCreatedAt(val) {
  if (!val) return new Date(0).toISOString();
  if (typeof val === 'string') return val;
  if (typeof val?.toDate === 'function') return val.toDate().toISOString();
  return new Date(val).toISOString();
}

export function NotificationProvider({ children }) {
  const { user } = useAuth();
  const [notifications, setNotifications] = useState([]);
  const [latestToast, setLatestToast] = useState(null);
  const seenIdsRef = useRef(new Set());
  const initialLoadRef = useRef(true);

  const fetchFromApi = useCallback(async () => {
    if (!user) return;
    try {
      const data = await apiRequest('/api/notifications');
      setNotifications(data);
      data.forEach((n) => seenIdsRef.current.add(n.id));
      initialLoadRef.current = false;
    } catch {
      // ignore background fetch error when backend is offline
    }
  }, [user]);

  useEffect(() => {
    if (!user) {
      setNotifications([]);
      setLatestToast(null);
      seenIdsRef.current = new Set();
      initialLoadRef.current = true;
      return;
    }

    if (!db) {
      fetchFromApi();
      const interval = setInterval(async () => {
        try {
          const data = await apiRequest('/api/notifications');
          if (!initialLoadRef.current) {
            const newestUnread = data.find(
              (n) => !n.read && !seenIdsRef.current.has(n.id)
            );
            if (newestUnread) setLatestToast(newestUnread);
          }
          data.forEach((n) => seenIdsRef.current.add(n.id));
          initialLoadRef.current = false;
          setNotifications(data);
        } catch {
          // ignore poll errors
        }
      }, 4000);
      return () => clearInterval(interval);
    }

    const q = query(collection(db, 'notifications'), where('userId', '==', user.uid));
    const unsubscribe = onSnapshot(
      q,
      (snapshot) => {
        const list = snapshot.docs.map((doc) => {
          const data = doc.data() || {};
          return {
            id: doc.id,
            user_id: data.userId,
            type: data.type || 'info',
            match_id: data.matchId || null,
            title: data.title || '',
            message: data.message || '',
            read: Boolean(data.read),
            created_at: normalizeCreatedAt(data.createdAt),
          };
        });
        list.sort((a, b) => new Date(b.created_at) - new Date(a.created_at));

        if (!initialLoadRef.current) {
          const newestUnread = list.find(
            (n) => !n.read && !seenIdsRef.current.has(n.id)
          );
          if (newestUnread) {
            setLatestToast(newestUnread);
          }
        }
        list.forEach((n) => seenIdsRef.current.add(n.id));
        initialLoadRef.current = false;
        setNotifications(list);
      },
      () => {
        // Fallback to FastAPI polling if Firestore client rules/connection fail
        fetchFromApi();
      }
    );

    return () => unsubscribe();
  }, [user, fetchFromApi]);

  useEffect(() => {
    if (!latestToast) return;
    const timer = setTimeout(() => setLatestToast(null), 6500);
    return () => clearTimeout(timer);
  }, [latestToast]);

  const markAsRead = useCallback(async (notificationId) => {
    setNotifications((prev) =>
      prev.map((n) => (n.id === notificationId ? { ...n, read: true } : n))
    );
    try {
      await apiRequest(`/api/notifications/${notificationId}/read`, { method: 'PATCH' });
    } catch {
      // ignore optimistic failure
    }
  }, []);

  const markAllAsRead = useCallback(async () => {
    setNotifications((prev) => prev.map((n) => ({ ...n, read: true })));
    try {
      await apiRequest('/api/notifications/read-all', { method: 'POST' });
    } catch {
      // ignore optimistic failure
    }
  }, []);

  const unreadCount = notifications.filter((n) => !n.read).length;

  return (
    <NotificationContext.Provider
      value={{
        notifications,
        unreadCount,
        latestToast,
        dismissToast: () => setLatestToast(null),
        markAsRead,
        markAllAsRead,
        refreshNotifications: fetchFromApi,
      }}
    >
      {children}
    </NotificationContext.Provider>
  );
}

export function useNotifications() {
  const ctx = useContext(NotificationContext);
  if (!ctx) throw new Error('useNotifications must be used inside NotificationProvider.');
  return ctx;
}
