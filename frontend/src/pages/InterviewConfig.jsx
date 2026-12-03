import React, { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { Play, Code2, Users, Layers, FileText, Mic } from "lucide-react";
import api from "../services/api";
import { useAuth } from "../context/AuthContext";
import { AIReadinessBanner } from "../context/AIStatusContext";

const TYPES = [
  { id: "technical", label: "Technical", desc: "System design, APIs, DSA & architecture", icon: Code2 },
  { id: "hr", label: "Behavioral / HR", desc: "STAR stories, leadership & conflict", icon: Users },
  { id: "mixed", label: "Mixed Round", desc: "Balanced technical + behavioral", icon: Layers },
  { id: "resume_based", label: "Resume-Based", desc: "Deep-dive into your uploaded CV", icon: FileText },
  { id: "voice", label: "Voice Mock", desc: "Spoken answers with pace & filler analysis", icon: Mic },
];

export default function InterviewConfigPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();

  const [interviewType, setInterviewType] = useState(searchParams.get("type") || "technical");
  const [jobRole, setJobRole] = useState(user?.target_role || "Full Stack Developer");
  const [experienceLevel, setExperienceLevel] = useState(user?.experience_level || "Junior");
  const [questionCount, setQuestionCount] = useState(5);
  const [resumeId, setResumeId] = useState(searchParams.get("resume_id") || "");
  const [resumes, setResumes] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .get("/resume")
      .then((res) => setResumes(res.data))
      .catch(() => {});
  }, []);

  const handleStart = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const res = await api.post("/interview/start", {
        interview_type: interviewType,
        job_role: jobRole,
        experience_level: experienceLevel,
        question_count: Number(questionCount),
        resume_id: resumeId ? Number(resumeId) : null,
      });
      if (interviewType === "voice") {
        navigate(`/voice-interview?id=${res.data.id}`);
      } else {
        navigate(`/interview/start/${res.data.id}`);
      }
    } catch (err) {
      setError(err.friendlyMessage || "Failed to start interview");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <AIReadinessBanner />
      <div>
        <h1 className="text-2xl font-bold">Configure Mock Interview</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Customize your session parameters and start practicing with real-time AI feedback.
        </p>
      </div>

      {error && (
        <div className="p-3 rounded-xl bg-red-50 dark:bg-red-950/50 border border-red-200 dark:border-red-800 text-red-700 dark:text-red-300 text-sm">
          {error}
        </div>
      )}

      <form
        onSubmit={handleStart}
        className="bg-white dark:bg-slate-900 rounded-2xl p-6 border border-slate-200 dark:border-slate-800 space-y-6 shadow-sm"
      >
        <div>
          <label className="block text-sm font-semibold mb-3">Interview Mode</label>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {TYPES.map((t) => (
              <button
                type="button"
                key={t.id}
                onClick={() => setInterviewType(t.id)}
                className={`p-3.5 rounded-xl border text-left transition-all ${
                  interviewType === t.id
                    ? "border-brand-600 bg-brand-50/70 dark:bg-brand-950/40 ring-1 ring-brand-600"
                    : "border-slate-200 dark:border-slate-800 hover:bg-slate-50 dark:hover:bg-slate-800/50"
                }`}
              >
                <t.icon className="w-5 h-5 text-brand-600 dark:text-brand-400 mb-2" />
                <div className="font-semibold text-sm">{t.label}</div>
                <div className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">{t.desc}</div>
              </button>
            ))}
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium mb-1.5">Target Job Role</label>
            <input
              type="text"
              required
              value={jobRole}
              onChange={(e) => setJobRole(e.target.value)}
              className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm outline-none focus:ring-2 focus:ring-brand-500"
            />
          </div>

          <div>
            <label className="block text-sm font-medium mb-1.5">Experience Level</label>
            <select
              value={experienceLevel}
              onChange={(e) => setExperienceLevel(e.target.value)}
              className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm outline-none focus:ring-2 focus:ring-brand-500"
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
            <label className="block text-sm font-medium mb-1.5">
              Number of Questions ({questionCount})
            </label>
            <input
              type="range"
              min={3}
              max={8}
              value={questionCount}
              onChange={(e) => setQuestionCount(e.target.value)}
              className="w-full accent-brand-600"
            />
            <div className="flex justify-between text-xs text-slate-400 mt-1">
              <span>3 (Quick)</span>
              <span>5 (Standard)</span>
              <span>8 (Deep)</span>
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium mb-1.5">Attach Resume (Optional)</label>
            <select
              value={resumeId}
              onChange={(e) => setResumeId(e.target.value)}
              className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm outline-none focus:ring-2 focus:ring-brand-500"
            >
              <option value="">None</option>
              {resumes.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.filename} (Score: {r.overall_score})
                </option>
              ))}
            </select>
          </div>
        </div>

        <button
          type="submit"
          disabled={loading}
          className="w-full py-3 rounded-xl bg-brand-600 hover:bg-brand-700 disabled:opacity-60 text-white font-semibold text-sm flex items-center justify-center gap-2 shadow-md shadow-brand-600/25"
        >
          <Play className="w-4 h-4" />
          {loading ? "Generating Questions..." : "Start Interview Session"}
        </button>
      </form>
    </div>
  );
}
