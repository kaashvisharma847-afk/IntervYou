import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Upload,
  FileText,
  CheckCircle2,
  AlertTriangle,
  Sparkles,
  Trash2,
  Play,
  RefreshCw,
} from "lucide-react";
import api from "../services/api";
import LoadingSpinner from "../components/LoadingSpinner";
import { AIReadinessBanner } from "../context/AIStatusContext";

export default function ResumePage() {
  const navigate = useNavigate();
  const [resumes, setResumes] = useState([]);
  const [selected, setSelected] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [reanalyzing, setReanalyzing] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const fetchResumes = async () => {
    try {
      const res = await api.get("/resume");
      setResumes(res.data);
      if (res.data.length > 0 && !selected) {
        loadResumeDetail(res.data[0].id);
      }
    } catch {
      // ignore
    } finally {
      setLoading(false);
    }
  };

  const loadResumeDetail = async (id) => {
    try {
      const res = await api.get(`/resume/${id}`);
      setSelected(res.data);
    } catch (err) {
      setError(err.friendlyMessage || "Failed to load resume details");
    }
  };

  useEffect(() => {
    fetchResumes();
  }, []);

  const handleUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setError("");
    setUploading(true);
    const formData = new FormData();
    formData.append("file", file);
    try {
      const res = await api.post("/resume/upload", formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setSelected(res.data);
      await fetchResumes();
    } catch (err) {
      setError(err.friendlyMessage || "Upload failed. Please upload a valid PDF.");
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  };

  const handleReanalyze = async (id) => {
    setError("");
    setReanalyzing(true);
    try {
      const res = await api.post(`/ai/analyze-resume/${id}`);
      setSelected(res.data);
      setResumes((prev) =>
        prev.map((r) => (r.id === id ? { ...r, overall_score: res.data.overall_score } : r))
      );
    } catch (err) {
      setError(err.friendlyMessage || "Re-analysis failed");
    } finally {
      setReanalyzing(false);
    }
  };

  const handleDelete = async (id) => {
    try {
      await api.delete(`/resume/${id}`);
      const next = resumes.filter((r) => r.id !== id);
      setResumes(next);
      if (selected?.id === id) {
        setSelected(null);
        if (next.length > 0) loadResumeDetail(next[0].id);
      }
    } catch (err) {
      setError(err.friendlyMessage || "Failed to delete resume");
    }
  };

  const startResumeInterview = () => {
    if (!selected) return;
    navigate(`/interview?type=resume_based&resume_id=${selected.id}`);
  };

  return (
    <div className="space-y-6">
      <AIReadinessBanner />
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Resume Analyzer</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Upload your PDF resume to extract skills, identify gaps, and generate tailored mock questions.
          </p>
        </div>

        <label className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-brand-600 hover:bg-brand-700 text-white font-semibold text-sm cursor-pointer shadow-md shadow-brand-600/20 transition-all">
          <Upload className="w-4 h-4" />
          <span>{uploading ? "Analyzing PDF..." : "Upload PDF Resume"}</span>
          <input
            type="file"
            accept="application/pdf,.pdf"
            className="hidden"
            disabled={uploading}
            onChange={handleUpload}
          />
        </label>
      </div>

      {error && (
        <div className="p-3 rounded-xl bg-red-50 dark:bg-red-950/40 border border-red-200 dark:border-red-800 text-red-700 dark:text-red-300 text-sm">
          {error}
        </div>
      )}

      {loading ? (
        <div className="flex justify-center py-12">
          <LoadingSpinner />
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Resume List */}
          <div className="bg-white dark:bg-slate-900 rounded-2xl p-4 border border-slate-200 dark:border-slate-800 h-fit">
            <h2 className="text-sm font-semibold text-slate-500 uppercase tracking-wider mb-3">
              Uploaded Resumes ({resumes.length})
            </h2>
            {resumes.length === 0 ? (
              <p className="text-sm text-slate-400 py-6 text-center">
                No resumes uploaded yet.
              </p>
            ) : (
              <div className="space-y-2">
                {resumes.map((r) => (
                  <div
                    key={r.id}
                    onClick={() => loadResumeDetail(r.id)}
                    className={`p-3 rounded-xl border cursor-pointer flex items-center justify-between transition-all ${
                      selected?.id === r.id
                        ? "border-brand-500 bg-brand-50/50 dark:bg-brand-950/30"
                        : "border-slate-200 dark:border-slate-800 hover:bg-slate-50 dark:hover:bg-slate-800/50"
                    }`}
                  >
                    <div className="flex items-center gap-2.5 min-w-0">
                      <FileText className="w-4 h-4 text-brand-600 shrink-0" />
                      <div className="min-w-0">
                        <p className="text-sm font-medium truncate">{r.filename}</p>
                        <p className="text-xs text-slate-500">Score: {r.overall_score}/100</p>
                      </div>
                    </div>
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        handleDelete(r.id);
                      }}
                      className="p-1.5 text-slate-400 hover:text-red-500 rounded-lg"
                      title="Delete resume"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Analysis Detail */}
          <div className="lg:col-span-2">
            {selected ? (
              <div className="bg-white dark:bg-slate-900 rounded-2xl p-6 border border-slate-200 dark:border-slate-800 space-y-6">
                <div className="flex flex-wrap items-center justify-between gap-4 pb-4 border-b border-slate-200 dark:border-slate-800">
                  <div>
                    <h2 className="text-xl font-bold">{selected.filename}</h2>
                    <p className="text-xs text-slate-500 mt-0.5">
                      {selected.experience_summary}
                    </p>
                  </div>
                  <div className="flex items-center gap-3">
                    <div className="px-4 py-2 rounded-xl bg-brand-50 dark:bg-brand-950/50 border border-brand-200 dark:border-brand-800 text-center">
                      <span className="block text-xs text-slate-500">ATS Score</span>
                      <span className="text-xl font-bold text-brand-600 dark:text-brand-400">
                        {selected.overall_score}/100
                      </span>
                    </div>
                    <button
                      onClick={() => handleReanalyze(selected.id)}
                      disabled={reanalyzing}
                      className="p-2.5 rounded-xl border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 disabled:opacity-50"
                      title="Re-run AI Analysis"
                    >
                      <RefreshCw className={`w-4 h-4 ${reanalyzing ? "animate-spin" : ""}`} />
                    </button>
                    <button
                      onClick={startResumeInterview}
                      className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold"
                    >
                      <Play className="w-4 h-4" />
                      Practice From Resume
                    </button>
                  </div>
                </div>

                {/* Skills */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div>
                    <h3 className="text-sm font-semibold mb-2">Detected Languages & Frameworks</h3>
                    <div className="flex flex-wrap gap-1.5">
                      {[...(selected.programming_languages || []), ...(selected.frameworks || [])].map(
                        (s, i) => (
                          <span
                            key={i}
                            className="px-2.5 py-1 rounded-lg text-xs font-medium bg-brand-50 dark:bg-brand-950 text-brand-700 dark:text-brand-300"
                          >
                            {s}
                          </span>
                        )
                      )}
                    </div>
                  </div>
                  <div>
                    <h3 className="text-sm font-semibold mb-2">Missing / Recommended Skills</h3>
                    <div className="flex flex-wrap gap-1.5">
                      {(selected.missing_skills || []).map((s, i) => (
                        <span
                          key={i}
                          className="px-2.5 py-1 rounded-lg text-xs font-medium bg-amber-50 dark:bg-amber-950/60 text-amber-700 dark:text-amber-300"
                        >
                          + {s}
                        </span>
                      ))}
                    </div>
                  </div>
                </div>

                {/* Strengths & Weaknesses */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="p-4 rounded-xl bg-emerald-50/60 dark:bg-emerald-950/20 border border-emerald-200/70 dark:border-emerald-900">
                    <h3 className="text-sm font-semibold text-emerald-800 dark:text-emerald-300 flex items-center gap-1.5 mb-2">
                      <CheckCircle2 className="w-4 h-4" /> Strengths
                    </h3>
                    <ul className="space-y-1.5 text-sm text-slate-700 dark:text-slate-300 list-disc pl-4">
                      {(selected.strengths || []).map((item, i) => (
                        <li key={i}>{item}</li>
                      ))}
                    </ul>
                  </div>

                  <div className="p-4 rounded-xl bg-amber-50/60 dark:bg-amber-950/20 border border-amber-200/70 dark:border-amber-900">
                    <h3 className="text-sm font-semibold text-amber-800 dark:text-amber-300 flex items-center gap-1.5 mb-2">
                      <AlertTriangle className="w-4 h-4" /> Areas to Improve
                    </h3>
                    <ul className="space-y-1.5 text-sm text-slate-700 dark:text-slate-300 list-disc pl-4">
                      {(selected.weaknesses || []).map((item, i) => (
                        <li key={i}>{item}</li>
                      ))}
                    </ul>
                  </div>
                </div>

                {/* Suggestions */}
                <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700">
                  <h3 className="text-sm font-semibold flex items-center gap-1.5 mb-2">
                    <Sparkles className="w-4 h-4 text-brand-500" /> AI Actionable Suggestions
                  </h3>
                  <ul className="space-y-1.5 text-sm text-slate-600 dark:text-slate-300 list-disc pl-4">
                    {(selected.suggestions || []).map((s, i) => (
                      <li key={i}>{s}</li>
                    ))}
                  </ul>
                </div>

                {/* Education, Projects & Recommended Topics */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/40 border border-slate-200 dark:border-slate-800 space-y-2">
                    <h3 className="text-sm font-semibold">Education</h3>
                    <p className="text-xs text-slate-600 dark:text-slate-300">
                      {selected.education || "Not specified"}
                    </p>
                    {selected.recommended_topics?.length > 0 && (
                      <div className="pt-2">
                        <h4 className="text-xs font-semibold text-slate-500 uppercase mb-1.5">
                          Recommended Prep Topics
                        </h4>
                        <div className="flex flex-wrap gap-1.5">
                          {selected.recommended_topics.map((t, i) => (
                            <span
                              key={i}
                              className="px-2 py-0.5 rounded-md text-xs bg-indigo-50 dark:bg-indigo-950/60 text-indigo-700 dark:text-indigo-300"
                            >
                              {t}
                            </span>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>

                  <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/40 border border-slate-200 dark:border-slate-800">
                    <h3 className="text-sm font-semibold mb-2">Key Projects Extracted</h3>
                    {selected.projects?.length > 0 ? (
                      <ul className="list-disc pl-4 space-y-1 text-xs text-slate-600 dark:text-slate-300">
                        {selected.projects.map((p, i) => (
                          <li key={i}>{p}</li>
                        ))}
                      </ul>
                    ) : (
                      <p className="text-xs text-slate-400">No project entries detected.</p>
                    )}
                  </div>
                </div>
              </div>
            ) : (
              <div className="bg-white dark:bg-slate-900 rounded-2xl p-12 border border-slate-200 dark:border-slate-800 text-center">
                <FileText className="w-12 h-12 text-slate-300 mx-auto mb-3" />
                <h3 className="font-semibold text-lg">No Resume Selected</h3>
                <p className="text-sm text-slate-500 mt-1">
                  Upload a PDF resume to receive an instant ATS score, skill extraction, and improvement plan.
                </p>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
