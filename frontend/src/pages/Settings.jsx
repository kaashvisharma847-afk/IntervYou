import React, { useEffect, useState } from "react";
import {
  Sun,
  Moon,
  Lock,
  CheckCircle2,
  Mail,
  KeyRound,
  Cpu,
  Eye,
  EyeOff,
  Zap,
  Trash2,
  AlertCircle,
  Save,
} from "lucide-react";
import { useTheme } from "../context/ThemeContext";
import { useAuth } from "../context/AuthContext";
import { useAIStatus } from "../context/AIStatusContext";
import api from "../services/api";

export default function SettingsPage() {
  const { theme, toggleTheme } = useTheme();
  const { user, resetPassword } = useAuth();
  const { aiStatus, refreshAIStatus } = useAIStatus() || {};

  // Password reset state
  const [statusMsg, setStatusMsg] = useState("");
  const [errorMsg, setErrorMsg] = useState("");
  const [loading, setLoading] = useState(false);

  // AI configuration state
  const [provider, setProvider] = useState("gemini");
  const [model, setModel] = useState("");
  const [apiKey, setApiKey] = useState("");
  const [showKey, setShowKey] = useState(false);
  const [baseUrl, setBaseUrl] = useState("");
  const [allowDemoFallback, setAllowDemoFallback] = useState(false);
  const [aiSaving, setAiSaving] = useState(false);
  const [aiTesting, setAiTesting] = useState(false);
  const [aiMessage, setAiMessage] = useState("");
  const [aiError, setAiError] = useState("");

  useEffect(() => {
    if (!aiStatus) return;
    const activeProv = aiStatus.user_provider || (aiStatus.provider !== "demo" ? aiStatus.provider : null) || "gemini";
    setProvider(activeProv);
    setModel(aiStatus.user_model || aiStatus.providers?.[activeProv]?.default_model || "");
    setBaseUrl(aiStatus.user_base_url || "");
    setAllowDemoFallback(Boolean(aiStatus.allow_demo_fallback));
  }, [aiStatus]);

  const providersMap = aiStatus?.providers || {};
  const selectedCatalog = providersMap[provider] || {};

  const handleProviderChange = (nextProv) => {
    setProvider(nextProv);
    const catalog = providersMap[nextProv];
    if (catalog) {
      setModel(catalog.default_model || "");
      if (nextProv !== "custom") {
        setBaseUrl("");
      }
    }
    setAiMessage("");
    setAiError("");
  };

  const handleSaveAI = async (e) => {
    e.preventDefault();
    setAiMessage("");
    setAiError("");
    setAiSaving(true);
    try {
      await api.put("/ai/config", {
        provider,
        model: model.trim() || null,
        api_key: apiKey.trim() || null,
        base_url: provider === "custom" ? baseUrl.trim() || null : null,
        allow_demo_fallback: allowDemoFallback,
      });
      setApiKey("");
      if (refreshAIStatus) await refreshAIStatus();
      setAiMessage("AI configuration saved securely.");
    } catch (err) {
      setAiError(err.friendlyMessage || "Failed to save AI configuration");
    } finally {
      setAiSaving(false);
    }
  };

  const handleTestAI = async () => {
    setAiMessage("");
    setAiError("");
    setAiTesting(true);
    try {
      const res = await api.post("/ai/test", {
        provider,
        model: model.trim() || null,
        api_key: apiKey.trim() || null,
        base_url: provider === "custom" ? baseUrl.trim() || null : null,
      });
      setAiMessage(
        `Connection verified with ${res.data.provider} (${res.data.model}) in ${res.data.latency_ms} ms!`
      );
    } catch (err) {
      setAiError(err.friendlyMessage || "AI connection test failed");
    } finally {
      setAiTesting(false);
    }
  };

  const handleClearUserKey = async () => {
    setAiMessage("");
    setAiError("");
    setAiSaving(true);
    try {
      await api.delete("/ai/config");
      setApiKey("");
      if (refreshAIStatus) await refreshAIStatus();
      setAiMessage("Personal AI key cleared. Using server configuration if available.");
    } catch (err) {
      setAiError(err.friendlyMessage || "Failed to clear personal AI key");
    } finally {
      setAiSaving(false);
    }
  };

  const handleSendReset = async () => {
    if (!user?.email) return;
    setStatusMsg("");
    setErrorMsg("");
    setLoading(true);
    try {
      await resetPassword(user.email);
      setStatusMsg(`Password reset email sent to ${user.email}.`);
    } catch (err) {
      setErrorMsg(err.friendlyMessage || "Failed to send password reset email");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Settings</h1>
        <p className="text-sm text-slate-500">
          Configure AI providers & API keys, appearance, and account security.
        </p>
      </div>

      {/* AI Engine & API Keys */}
      <form
        onSubmit={handleSaveAI}
        className="bg-white dark:bg-slate-900 rounded-2xl p-6 border border-slate-200 dark:border-slate-800 space-y-5 shadow-sm"
      >
        <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-slate-200 dark:border-slate-800">
          <div className="flex items-center gap-2.5">
            <div className="p-2 rounded-xl bg-brand-50 dark:bg-brand-950 text-brand-600 dark:text-brand-400">
              <Cpu className="w-5 h-5" />
            </div>
            <div>
              <h2 className="font-semibold text-base">AI Engine &amp; API Key</h2>
              <p className="text-xs text-slate-500">
                Power question generation, answer evaluation, resume analysis, quizzes, and voice coaching with real AI.
              </p>
            </div>
          </div>

          {aiStatus && (
            <span
              className={`px-3 py-1 rounded-full text-xs font-semibold ${
                aiStatus.mode === "live"
                  ? "bg-emerald-50 dark:bg-emerald-950/50 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800"
                  : aiStatus.mode === "demo"
                  ? "bg-amber-50 dark:bg-amber-950/50 text-amber-700 dark:text-amber-300 border border-amber-200 dark:border-amber-800"
                  : "bg-red-50 dark:bg-red-950/50 text-red-700 dark:text-red-300 border border-red-200 dark:border-red-800"
              }`}
            >
              {aiStatus.mode === "live"
                ? `Active: ${aiStatus.provider_label} (${aiStatus.source === "user" ? "Personal Key" : "Server Env"})`
                : aiStatus.mode === "demo"
                ? "Offline Demo Fallback"
                : "Not Configured"}
            </span>
          )}
        </div>

        {aiMessage && (
          <div className="p-3 rounded-xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 text-emerald-700 dark:text-emerald-300 text-sm flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 shrink-0" />
            <span>{aiMessage}</span>
          </div>
        )}
        {aiError && (
          <div className="p-3 rounded-xl bg-red-50 dark:bg-red-950/40 border border-red-200 dark:border-red-800 text-red-700 dark:text-red-300 text-sm flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{aiError}</span>
          </div>
        )}

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium mb-1.5">AI Provider</label>
            <select
              value={provider}
              onChange={(e) => handleProviderChange(e.target.value)}
              className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm outline-none focus:ring-2 focus:ring-brand-500"
            >
              {Object.entries(providersMap).length > 0 ? (
                Object.entries(providersMap).map(([key, info]) => (
                  <option key={key} value={key}>
                    {info.label}
                  </option>
                ))
              ) : (
                <>
                  <option value="gemini">Google Gemini</option>
                  <option value="openai">OpenAI</option>
                  <option value="groq">Groq</option>
                  <option value="openrouter">OpenRouter</option>
                  <option value="anthropic">Anthropic Claude</option>
                  <option value="custom">Custom OpenAI-Compatible</option>
                </>
              )}
            </select>
            {selectedCatalog.docs_hint && (
              <p className="text-xs text-slate-500 mt-1">{selectedCatalog.docs_hint}</p>
            )}
          </div>

          <div>
            <label className="block text-sm font-medium mb-1.5">Model</label>
            <input
              type="text"
              list="ai-model-suggestions"
              value={model}
              onChange={(e) => setModel(e.target.value)}
              placeholder={selectedCatalog.default_model || "Enter model name"}
              className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm outline-none focus:ring-2 focus:ring-brand-500"
            />
            <datalist id="ai-model-suggestions">
              {(selectedCatalog.models || []).map((m) => (
                <option key={m} value={m} />
              ))}
            </datalist>
            <p className="text-xs text-slate-500 mt-1">
              Default: {selectedCatalog.default_model || "provider default"}
            </p>
          </div>
        </div>

        {provider === "custom" && (
          <div>
            <label className="block text-sm font-medium mb-1.5">Custom Base URL</label>
            <input
              type="url"
              value={baseUrl}
              onChange={(e) => setBaseUrl(e.target.value)}
              placeholder="http://localhost:11434/v1"
              className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm outline-none focus:ring-2 focus:ring-brand-500"
            />
          </div>
        )}

        <div>
          <div className="flex items-center justify-between mb-1.5">
            <label className="text-sm font-medium flex items-center gap-1.5">
              <KeyRound className="w-4 h-4 text-brand-500" /> API Key
            </label>
            {aiStatus?.has_user_key && (
              <span className="text-xs text-emerald-600 dark:text-emerald-400 font-mono">
                Saved: {aiStatus.user_key_masked}
              </span>
            )}
          </div>
          <div className="relative">
            <input
              type={showKey ? "text" : "password"}
              value={apiKey}
              onChange={(e) => setApiKey(e.target.value)}
              placeholder={
                aiStatus?.has_user_key
                  ? "Leave blank to keep your saved key, or paste a new key"
                  : selectedCatalog.key_placeholder || "Paste your API key"
              }
              className="w-full pl-3.5 pr-10 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm outline-none focus:ring-2 focus:ring-brand-500 font-mono"
            />
            <button
              type="button"
              onClick={() => setShowKey((s) => !s)}
              className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600"
            >
              {showKey ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
            </button>
          </div>
          <p className="text-xs text-slate-500 mt-1">
            Keys saved here are encrypted at rest on the backend. You can also set keys in <code>backend/.env</code>.
          </p>
        </div>

        <label className="flex items-start gap-2.5 p-3 rounded-xl bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-800 cursor-pointer text-xs">
          <input
            type="checkbox"
            checked={allowDemoFallback}
            onChange={(e) => setAllowDemoFallback(e.target.checked)}
            className="mt-0.5 accent-brand-600"
          />
          <span>
            <strong>Allow offline Demo Mode fallback</strong> when no API key is configured (not recommended if you want real AI feedback only).
          </span>
        </label>

        <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
          <div className="flex flex-wrap gap-2.5">
            <button
              type="submit"
              disabled={aiSaving}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-brand-600 hover:bg-brand-700 disabled:opacity-60 text-white text-sm font-semibold shadow-sm"
            >
              <Save className="w-4 h-4" />
              {aiSaving ? "Saving..." : "Save AI Settings"}
            </button>
            <button
              type="button"
              onClick={handleTestAI}
              disabled={aiTesting}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 text-sm font-semibold"
            >
              <Zap className="w-4 h-4 text-amber-500" />
              {aiTesting ? "Testing..." : "Test Connection"}
            </button>
          </div>

          {aiStatus?.has_user_key && (
            <button
              type="button"
              onClick={handleClearUserKey}
              disabled={aiSaving}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-semibold text-red-600 dark:text-red-400 hover:bg-red-50 dark:hover:bg-red-950/40"
            >
              <Trash2 className="w-3.5 h-3.5" /> Clear Saved Key
            </button>
          )}
        </div>
      </form>

      {/* Appearance */}
      <div className="bg-white dark:bg-slate-900 rounded-2xl p-6 border border-slate-200 dark:border-slate-800 flex items-center justify-between">
        <div>
          <h2 className="font-semibold text-base">Appearance</h2>
          <p className="text-xs text-slate-500">
            Currently using <strong>{theme === "dark" ? "Dark" : "Light"}</strong> mode
          </p>
        </div>
        <button
          onClick={toggleTheme}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-xl border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 text-sm font-medium"
        >
          {theme === "dark" ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4" />}
          Switch to {theme === "dark" ? "Light" : "Dark"}
        </button>
      </div>

      {/* Security via Firebase */}
      <div className="bg-white dark:bg-slate-900 rounded-2xl p-6 border border-slate-200 dark:border-slate-800 space-y-4">
        <div className="flex items-center gap-2">
          <Lock className="w-4 h-4 text-brand-600" />
          <h2 className="font-semibold text-base">Password &amp; Security</h2>
        </div>

        <p className="text-sm text-slate-500 dark:text-slate-400">
          Your account is secured with Firebase Authentication. You can send a password reset link to{" "}
          <strong>{user?.email}</strong>.
        </p>

        {statusMsg && (
          <div className="p-3 rounded-xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 text-emerald-700 dark:text-emerald-300 text-sm flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4" /> {statusMsg}
          </div>
        )}
        {errorMsg && (
          <div className="p-3 rounded-xl bg-red-50 dark:bg-red-950/40 border border-red-200 text-red-700 text-sm">
            {errorMsg}
          </div>
        )}

        <button
          type="button"
          onClick={handleSendReset}
          disabled={loading}
          className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-brand-600 hover:bg-brand-700 disabled:opacity-60 text-white text-sm font-semibold"
        >
          <Mail className="w-4 h-4" />
          {loading ? "Sending..." : "Send Password Reset Email"}
        </button>
      </div>
    </div>
  );
}
