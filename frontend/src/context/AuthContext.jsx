import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import {
  GoogleAuthProvider,
  createUserWithEmailAndPassword,
  onAuthStateChanged,
  signInWithEmailAndPassword,
  signInWithPopup,
  signOut,
  updateProfile,
} from 'firebase/auth';
import { auth, isFirebaseConfigured } from '../firebase/config';
import { apiRequest, DEMO_TOKEN_KEY, DEMO_USER_KEY } from '../api/client';

const AuthContext = createContext(null);

function formatAuthError(error) {
  const code = error?.code || '';
  switch (code) {
    case 'auth/invalid-credential':
    case 'auth/wrong-password':
    case 'auth/user-not-found':
      return 'Invalid email or password. Please check your credentials and try again.';
    case 'auth/email-already-in-use':
      return 'An account with this email already exists. Try signing in instead.';
    case 'auth/weak-password':
      return 'Password should be at least 6 characters long.';
    case 'auth/invalid-email':
      return 'Please enter a valid email address.';
    case 'auth/popup-closed-by-user':
      return 'Google sign-in popup was closed before completing.';
    default:
      return error?.message || 'Authentication failed. Please try again.';
  }
}

function toDemoUserShape(profile) {
  return {
    uid: profile.uid,
    email: profile.email,
    displayName: profile.display_name,
    photoURL: profile.photo_url || null,
    isDemo: true,
  };
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [profile, setProfile] = useState(null);
  const [loading, setLoading] = useState(true);
  const [syncWarning, setSyncWarning] = useState('');

  const syncProfile = useCallback(async (displayNameOverride) => {
    const hasSession = Boolean(auth?.currentUser || localStorage.getItem(DEMO_TOKEN_KEY));
    if (!hasSession) return null;
    try {
      const data = await apiRequest('/api/auth/sync', {
        method: 'POST',
        body: JSON.stringify(
          displayNameOverride ? { display_name: displayNameOverride } : {}
        ),
      });
      setProfile(data);
      setSyncWarning('');
      return data;
    } catch (err) {
      setSyncWarning(err.message || 'Could not sync profile with backend.');
      return null;
    }
  }, []);

  useEffect(() => {
    if (!isFirebaseConfigured || !auth) {
      const savedToken = localStorage.getItem(DEMO_TOKEN_KEY);
      const savedUserRaw = localStorage.getItem(DEMO_USER_KEY);
      if (savedToken && savedUserRaw) {
        try {
          const parsedProfile = JSON.parse(savedUserRaw);
          setUser(toDemoUserShape(parsedProfile));
          setProfile(parsedProfile);
        } catch {
          localStorage.removeItem(DEMO_TOKEN_KEY);
          localStorage.removeItem(DEMO_USER_KEY);
        }
      }
      setLoading(false);
      return;
    }

    const unsubscribe = onAuthStateChanged(auth, async (firebaseUser) => {
      setUser(firebaseUser);
      if (firebaseUser) {
        await syncProfile();
      } else {
        setProfile(null);
        setSyncWarning('');
      }
      setLoading(false);
    });

    return () => unsubscribe();
  }, [syncProfile]);

  async function demoAuth(email, displayName = '') {
    const res = await apiRequest('/api/auth/demo-login', {
      method: 'POST',
      body: JSON.stringify({ email, display_name: displayName }),
    });
    localStorage.setItem(DEMO_TOKEN_KEY, res.access_token);
    localStorage.setItem(DEMO_USER_KEY, JSON.stringify(res.user));
    const demoUser = toDemoUserShape(res.user);
    setUser(demoUser);
    setProfile(res.user);
    setSyncWarning('');
    return demoUser;
  }

  async function signInWithEmail(email, password) {
    if (!isFirebaseConfigured || !auth) {
      return demoAuth(email);
    }
    try {
      const cred = await signInWithEmailAndPassword(auth, email, password);
      await syncProfile();
      return cred.user;
    } catch (err) {
      throw new Error(formatAuthError(err));
    }
  }

  async function signUpWithEmail(email, password, displayName) {
    if (!isFirebaseConfigured || !auth) {
      return demoAuth(email, displayName);
    }
    try {
      const cred = await createUserWithEmailAndPassword(auth, email, password);
      if (displayName?.trim()) {
        await updateProfile(cred.user, { displayName: displayName.trim() });
      }
      await syncProfile(displayName?.trim());
      return cred.user;
    } catch (err) {
      throw new Error(formatAuthError(err));
    }
  }

  async function signInWithGoogle() {
    if (!isFirebaseConfigured || !auth) {
      return demoAuth('detective.demo@example.com', 'Detective Demo');
    }
    try {
      const provider = new GoogleAuthProvider();
      const cred = await signInWithPopup(auth, provider);
      await syncProfile();
      return cred.user;
    } catch (err) {
      throw new Error(formatAuthError(err));
    }
  }

  async function logout() {
    localStorage.removeItem(DEMO_TOKEN_KEY);
    localStorage.removeItem(DEMO_USER_KEY);
    if (auth) {
      await signOut(auth);
    }
    setUser(null);
    setProfile(null);
    setSyncWarning('');
  }

  const value = {
    user,
    profile,
    loading,
    syncWarning,
    isFirebaseConfigured,
    isDemoMode: !isFirebaseConfigured,
    signInWithEmail,
    signUpWithEmail,
    signInWithGoogle,
    signInAsDemo: demoAuth,
    logout,
    syncProfile,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside an AuthProvider.');
  return ctx;
}
