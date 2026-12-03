import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, KeyRound, Sparkles } from "lucide-react";
import api from "../services/api";
import { useAuth } from "./AuthContext";

const AIStatusContext = createContext(null);

export const AIStatusProvider = ({ children }) => {
  const { user } = useAuth();
  const [aiStatus, setAiStatus] = useState(null);
  const [loadingAIStatus, setLoadingAIStatus] = useState(false);

  const refreshAIStatus = useCallback(async () => {
    if (!user) {
      setAiStatus(null);
      return null;
    }
    setLoadingAIStatus(true);
    try {
      const res = await api.get("/ai/status");
      setAiStatus(res.data);
      return res.data;
    } catch {
      return null;
    } finally {
      setLoadingAIStatus(false);
    }
  }, [user]);

  useEffect(() => {
    refreshAIStatus();
  }, [refreshAIStatus]);

  return (
    <AIStatusContext.Provider value={{ aiStatus, refreshAIStatus, loadingAIStatus }}>
      {children}
    </AIStatusContext.Provider>
  );
};

export const useAIStatus = () => useContext(AIStatusContext);

export function AIReadinessBanner() {
  const ctx = useAIStatus();
  const aiStatus = ctx?.aiStatus;
  if (!aiStatus || aiStatus.mode === "live") return null;

  if (aiStatus.mode === "demo") {
    return (
      <div className="p-3.5 rounded-2xl bg-amber-50 dark:bg-amber-950/35 border border-amber-200 dark:border-amber-800/80 flex flex-wrap items-center justify-between gap-3 text-sm">
        <div className="flex items-center gap-2.5 text-amber-800 dark:text-amber-300">
          <Sparkles className="w-4 h-4 shrink-0" />
          <span>
            <strong>Offline Demo Mode is active.</strong> Responses use local fallback templates instead of a live AI model.
          </span>
        </div>
        <Link
          to="/settings"
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-amber-600 hover:bg-amber-700 text-white text-xs font-semibold"
        >
          <KeyRound className="w-3.5 h-3.5" /> Add AI Key
        </Link>
      </div>
    );
  }

  return (
    <div className="p-4 rounded-2xl bg-amber-50 dark:bg-amber-950/40 border border-amber-300 dark:border-amber-800 flex flex-wrap items-center justify-between gap-3 text-sm">
      <div className="flex items-center gap-2.5 text-amber-900 dark:text-amber-200">
        <AlertTriangle className="w-5 h-5 text-amber-600 dark:text-amber-400 shrink-0" />
        <div>
          <p className="font-semibold">AI API Key Needed</p>
          <p className="text-xs text-amber-800/90 dark:text-amber-300/90">
            Connect your Gemini, OpenAI, Groq, or OpenRouter API key in Settings (or backend/.env) to enable live AI interviews, resume analysis, and quiz generation.
          </p>
        </div>
      </div>
      <Link
        to="/settings"
        className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-brand-600 hover:bg-brand-700 text-white text-xs font-semibold shadow-sm"
      >
        <KeyRound className="w-3.5 h-3.5" /> Configure AI Key
      </Link>
    </div>
  );
}
