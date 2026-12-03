import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Users, Play, CheckCircle2, AlertCircle } from "lucide-react";
import api from "../services/api";
import { useAuth } from "../context/AuthContext";
import { AIReadinessBanner } from "../context/AIStatusContext";

export default function HRInterviewPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [role, setRole] = useState(user?.target_role || "Full Stack Developer");
  const [level, setLevel] = useState(user?.experience_level || "Junior");
  const [questionCount, setQuestionCount] = useState(5);
  const [resumeId, setResumeId] = useState("");
  const [resumes, setResumes] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .get("/resume")
      .then((res) => setResumes(res.data || []))
      .catch(() => {});
  }, []);

  const startHR = async () => {
    setError("");
    setLoading(true);
    try {
      const res = await api.post("/interview/start", {
        interview_type: "hr",
        job_role: role,
        experience_level: level,
        question_count: Number(questionCount),
        resume_id: resumeId ? Number(resumeId) : null,
      });
      navigate(`/interview/start/${res.data.id}`);
    } catch (err) {
      setError(err.friendlyMessage || "Failed to start HR interview");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <AIReadinessBanner />

      <div className="bg-white dark:bg-slate-900 rounded-2xl p-6 border border-slate-200 dark:border-slate-800 space-y-5 shadow-sm">
        <div className="flex items-center gap-3">
          <div className="p-3 rounded-xl bg-emerald-50 dark:bg-emerald-950 text-emerald-600 dark:text-emerald-400">
            <Users className="w-6 h-6" />
          </div>
          <div>
            <h1 className="text-2xl font-bold">Behavioral &amp; HR Interview</h1>
            <p className="text-sm text-slate-500">
              Practice culture-fit, leadership, and conflict-resolution rounds using the STAR method.
            </p>
          </div>
        </div>

        {error && (
          <div className="p-3 rounded-xl bg-red-50 dark:bg-red-950/50 border border-red-200 dark:border-red-800 text-red-700 dark:text-red-300 text-sm flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium mb-1">Role</label>
            <input
              type="text"
              value={role}
              onChange={(e) => setRole(e.target.value)}
              className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
            />
          </div>
          <div>
            <label className="block text-sm font-medium mb-1">Experience Level</label>
            <select
              value={level}
              onChange={(e) => setLevel(e.target.value)}
              className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
            >
              <option value="Intern">Intern</option>
              <option value="Junior">Junior</option>
              <option value="Mid-Level">Mid-Level</option>
              <option value="Senior">Senior</option>
            </select>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium mb-1">
              Questions ({questionCount})
            </label>
            <input
              type="range"
              min={3}
              max={8}
              value={questionCount}
              onChange={(e) => setQuestionCount(e.target.value)}
              className="w-full accent-emerald-600"
            />
          </div>
          <div>
            <label className="block text-sm font-medium mb-1">Attach Resume (Optional)</label>
            <select
              value={resumeId}
              onChange={(e) => setResumeId(e.target.value)}
              className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
            >
              <option value="">None</option>
              {resumes.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.filename}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/60 space-y-2">
          <h2 className="text-sm font-semibold">STAR Framework Checklist</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs text-slate-600 dark:text-slate-300">
            <div className="flex items-center gap-2"><CheckCircle2 className="w-4 h-4 text-emerald-500" /> <strong>Situation:</strong> Brief context (~15%)</div>
            <div className="flex items-center gap-2"><CheckCircle2 className="w-4 h-4 text-emerald-500" /> <strong>Task:</strong> Your specific goal (~15%)</div>
            <div className="flex items-center gap-2"><CheckCircle2 className="w-4 h-4 text-emerald-500" /> <strong>Action:</strong> What YOU did (~50%)</div>
            <div className="flex items-center gap-2"><CheckCircle2 className="w-4 h-4 text-emerald-500" /> <strong>Result:</strong> Quantified impact (~20%)</div>
          </div>
        </div>

        <button
          onClick={startHR}
          disabled={loading}
          className="w-full py-3 rounded-xl bg-emerald-600 hover:bg-emerald-700 disabled:opacity-60 text-white font-semibold text-sm flex items-center justify-center gap-2"
        >
          <Play className="w-4 h-4" />
          {loading ? "Generating AI HR Questions..." : `Start ${questionCount}-Question HR Interview`}
        </button>
      </div>
    </div>
  );
}
