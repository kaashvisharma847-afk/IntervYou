import React, { createContext, useState, useEffect, useContext, useRef } from "react";
import {
  onAuthStateChanged,
  signInWithEmailAndPassword,
  createUserWithEmailAndPassword,
  signInWithPopup,
  sendPasswordResetEmail,
  signOut,
  updateProfile,
} from "firebase/auth";
import { auth, googleProvider, isFirebaseConfigured } from "../firebase";
import api from "../services/api";

const AuthContext = createContext(null);

function formatFirebaseError(err) {
  const code = err?.code || "";
  switch (code) {
    case "auth/invalid-email":
      return "Please enter a valid email address.";
    case "auth/user-disabled":
      return "This account has been disabled.";
    case "auth/user-not-found":
    case "auth/wrong-password":
    case "auth/invalid-credential":
      return "Invalid email or password.";
    case "auth/email-already-in-use":
      return "An account with this email already exists.";
    case "auth/weak-password":
      return "Password is too weak. Use at least 6 characters.";
    case "auth/too-many-requests":
      return "Too many failed attempts. Please wait a moment and try again.";
    case "auth/network-request-failed":
      return "Network error. Check your internet connection.";
    case "auth/popup-closed-by-user":
      return "Google sign-in was cancelled.";
    case "auth/popup-blocked":
      return "Popup was blocked by your browser. Please allow popups and try again.";
    default:
      return err?.friendlyMessage || err?.message || "Authentication failed. Please try again.";
  }
}

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [firebaseUser, setFirebaseUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const pendingProfileRef = useRef(null);

  const syncBackendUser = async (fbUser, profilePayload = null) => {
    const token = await fbUser.getIdToken();
    localStorage.setItem("token", token);
    if (profilePayload) {
      const res = await api.post("/auth/firebase-sync", profilePayload);
      return res.data;
    }
    const res = await api.get("/auth/me");
    return res.data;
  };

  useEffect(() => {
    if (!isFirebaseConfigured || !auth) {
      setLoading(false);
      return;
    }

    const unsubscribe = onAuthStateChanged(auth, async (fbUser) => {
      setFirebaseUser(fbUser);
      if (fbUser) {
        try {
          const pending = pendingProfileRef.current;
          pendingProfileRef.current = null;
          const backendUser = await syncBackendUser(fbUser, pending);
          setUser(backendUser);
        } catch {
          setUser(null);
          localStorage.removeItem("token");
        }
      } else {
        localStorage.removeItem("token");
        setUser(null);
      }
      setLoading(false);
    });

    return () => unsubscribe();
  }, []);

  const ensureConfigured = () => {
    if (!isFirebaseConfigured || !auth) {
      const msg = import.meta.env.PROD
        ? "Firebase is not configured. Add VITE_FIREBASE_* environment variables in Render and trigger a new build."
        : "Firebase is not configured. Add VITE_FIREBASE_* keys to frontend/.env and restart the dev server.";
      throw {
        friendlyMessage: msg,
      };
    }
  };

  const login = async (email, password) => {
    ensureConfigured();
    try {
      const cred = await signInWithEmailAndPassword(auth, email, password);
      const backendUser = await syncBackendUser(cred.user);
      setUser(backendUser);
      return backendUser;
    } catch (err) {
      throw { ...err, friendlyMessage: formatFirebaseError(err) };
    }
  };

  const register = async ({ name, email, password, target_role, experience_level }) => {
    ensureConfigured();
    try {
      pendingProfileRef.current = { name, target_role, experience_level };
      const cred = await createUserWithEmailAndPassword(auth, email, password);
      if (name) {
        await updateProfile(cred.user, { displayName: name });
      }
      const backendUser = await syncBackendUser(cred.user, {
        name,
        target_role,
        experience_level,
      });
      pendingProfileRef.current = null;
      setUser(backendUser);
      return backendUser;
    } catch (err) {
      pendingProfileRef.current = null;
      throw { ...err, friendlyMessage: formatFirebaseError(err) };
    }
  };

  const loginWithGoogle = async () => {
    ensureConfigured();
    try {
      const cred = await signInWithPopup(auth, googleProvider);
      const backendUser = await syncBackendUser(cred.user, {
        name: cred.user.displayName || undefined,
      });
      setUser(backendUser);
      return backendUser;
    } catch (err) {
      throw { ...err, friendlyMessage: formatFirebaseError(err) };
    }
  };

  const resetPassword = async (email) => {
    ensureConfigured();
    try {
      await sendPasswordResetEmail(auth, email);
    } catch (err) {
      throw { ...err, friendlyMessage: formatFirebaseError(err) };
    }
  };

  const updateUser = (userData) => {
    setUser(userData);
  };

  const logout = async () => {
    localStorage.removeItem("token");
    setUser(null);
    setFirebaseUser(null);
    if (auth) {
      try {
        await signOut(auth);
      } catch {
        // ignore
      }
    }
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        firebaseUser,
        loading,
        login,
        register,
        loginWithGoogle,
        resetPassword,
        updateUser,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => useContext(AuthContext);
