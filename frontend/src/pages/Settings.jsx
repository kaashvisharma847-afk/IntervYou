import React, { useState } from "react";
import { Sun, Moon, Lock, CheckCircle2, Mail } from "lucide-react";
import { useTheme } from "../context/ThemeContext";
import { useAuth } from "../context/AuthContext";

export default function SettingsPage() {
  const { theme, toggleTheme } = useTheme();
  const { user, resetPassword } = useAuth();
  const [statusMsg, setStatusMsg] = useState("");
  const [errorMsg, setErrorMsg] = useState("");
  const [loading, setLoading] = useState(false);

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
    <div className="max-w-2xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Settings</h1>
        <p className="text-sm text-slate-500">Customize appearance and account security.</p>
      </div>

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
          <h2 className="font-semibold text-base">Password & Security</h2>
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
