import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  BarChart,
  Bar,
} from "recharts";
import {
  Play,
  FileText,
  HelpCircle,
  Mic,
  Award,
  TrendingUp,
  MessageSquare,
  CheckCircle2,
  ArrowRight,
} from "lucide-react";
import api from "../services/api";
import LoadingSpinner from "../components/LoadingSpinner";
import { AIReadinessBanner } from "../context/AIStatusContext";

export default function DashboardPage() {
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get("/dashboard/stats")
      .then((res) => setStats(res.data))
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <LoadingSpinner />
      </div>
    );
  }

  const kpis = [
    {
      label: "Overall Score",
      value: `${stats?.overall_interview_score ?? 0}%`,
      sub: `Best: ${stats?.best_score ?? 0}%`,
      icon: Award,
      color: "text-brand-600 bg-brand-50 dark:bg-brand-950/60 dark:text-brand-400",
    },
    {
      label: "Technical Score",
      value: `${stats?.technical_score ?? 0}%`,
      sub: "Coding & Architecture",
      icon: TrendingUp,
      color: "text-indigo-600 bg-indigo-50 dark:bg-indigo-950/60 dark:text-indigo-400",
    },
    {
      label: "Communication",
      value: `${stats?.communication_score ?? 0}%`,
      sub: `HR Score: ${stats?.hr_score ?? 0}%`,
      icon: MessageSquare,
      color: "text-emerald-600 bg-emerald-50 dark:bg-emerald-950/60 dark:text-emerald-400",
    },
    {
      label: "Quizzes & Practice",
      value: `${stats?.quiz_score ?? 0}%`,
      sub: `${stats?.number_of_interviews ?? 0} interviews · ${stats?.number_of_questions_answered ?? 0} answers`,
      icon: CheckCircle2,
      color: "text-amber-600 bg-amber-50 dark:bg-amber-950/60 dark:text-amber-400",
    },
  ];

  return (
    <div className="space-y-6">
      <AIReadinessBanner />
      {/* Hero Quick Actions */}
      <div className="bg-gradient-to-r from-brand-600 via-indigo-600 to-violet-600 rounded-2xl p-6 text-white shadow-lg flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Ready for your next interview?</h1>
          <p className="text-blue-100 text-sm mt-1">
            Practice live technical, behavioral, or voice interviews with instant AI evaluation.
          </p>
        </div>
        <div className="flex flex-wrap gap-2.5">
          <Link
            to="/interview"
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-white text-brand-700 font-semibold text-sm hover:bg-blue-50 transition-colors shadow-sm"
          >
            <Play className="w-4 h-4" />
            Start Mock Interview
          </Link>
          <Link
            to="/voice-interview"
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-white/15 hover:bg-white/25 text-white font-semibold text-sm backdrop-blur-sm transition-colors"
          >
            <Mic className="w-4 h-4" />
            Voice Mode
          </Link>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        {kpis.map((k) => (
          <div
            key={k.label}
            className="bg-white dark:bg-slate-900 rounded-2xl p-5 border border-slate-200 dark:border-slate-800 shadow-sm"
          >
            <div className="flex items-center justify-between mb-3">
              <span className="text-sm font-medium text-slate-500 dark:text-slate-400">
                {k.label}
              </span>
              <div className={`p-2 rounded-xl ${k.color}`}>
                <k.icon className="w-4 h-4" />
              </div>
            </div>
            <div className="text-2xl font-bold text-slate-900 dark:text-white">{k.value}</div>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">{k.sub}</p>
          </div>
        ))}
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white dark:bg-slate-900 rounded-2xl p-5 border border-slate-200 dark:border-slate-800 shadow-sm">
          <h2 className="text-base font-semibold mb-4">Performance Over Time</h2>
          {stats?.performance_over_time?.length > 0 ? (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={stats.performance_over_time}>
                  <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.15} />
                  <XAxis dataKey="date" tick={{ fontSize: 12 }} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 12 }} />
                  <Tooltip />
                  <Area
                    type="monotone"
                    dataKey="score"
                    stroke="#0c87eb"
                    fill="#0c87eb"
                    fillOpacity={0.2}
                    strokeWidth={2}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="h-64 flex flex-col items-center justify-center text-center text-slate-400 text-sm">
              <p>Complete your first interview to see your score trend.</p>
              <Link to="/interview" className="mt-2 text-brand-600 font-medium hover:underline">
                Start an interview →
              </Link>
            </div>
          )}
        </div>

        <div className="bg-white dark:bg-slate-900 rounded-2xl p-5 border border-slate-200 dark:border-slate-800 shadow-sm">
          <h2 className="text-base font-semibold mb-4">Category Performance</h2>
          {stats?.category_performance?.length > 0 ? (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={stats.category_performance}>
                  <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.15} />
                  <XAxis dataKey="category" tick={{ fontSize: 11 }} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 12 }} />
                  <Tooltip />
                  <Bar dataKey="score" fill="#6366f1" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="h-64 flex flex-col items-center justify-center text-center text-slate-400 text-sm">
              <p>Answer questions across categories to unlock skill analytics.</p>
            </div>
          )}
        </div>
      </div>

      {/* Bottom Row: Quick Links & Recent Interviews */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="space-y-3">
          <h2 className="text-base font-semibold">Practice Modules</h2>
          <Link
            to="/resume"
            className="flex items-center justify-between p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 hover:border-brand-500 transition-colors"
          >
            <div className="flex items-center gap-3">
              <div className="p-2.5 rounded-xl bg-amber-50 dark:bg-amber-950/60 text-amber-600 dark:text-amber-400">
                <FileText className="w-5 h-5" />
              </div>
              <div>
                <p className="font-semibold text-sm">Resume Analyzer</p>
                <p className="text-xs text-slate-500">Upload PDF & get skill gap feedback</p>
              </div>
            </div>
            <ArrowRight className="w-4 h-4 text-slate-400" />
          </Link>

          <Link
            to="/quiz"
            className="flex items-center justify-between p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 hover:border-brand-500 transition-colors"
          >
            <div className="flex items-center gap-3">
              <div className="p-2.5 rounded-xl bg-emerald-50 dark:bg-emerald-950/60 text-emerald-600 dark:text-emerald-400">
                <HelpCircle className="w-5 h-5" />
              </div>
              <div>
                <p className="font-semibold text-sm">Skill Quizzes</p>
                <p className="text-xs text-slate-500">Timed MCQs on React, Python, DSA</p>
              </div>
            </div>
            <ArrowRight className="w-4 h-4 text-slate-400" />
          </Link>
        </div>

        <div className="lg:col-span-2 bg-white dark:bg-slate-900 rounded-2xl p-5 border border-slate-200 dark:border-slate-800 shadow-sm">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-base font-semibold">Recent Interviews</h2>
            <Link to="/history" className="text-xs font-medium text-brand-600 hover:underline">
              View all
            </Link>
          </div>
          {stats?.recent_interviews?.length > 0 ? (
            <div className="divide-y divide-slate-100 dark:divide-slate-800">
              {stats.recent_interviews.map((item) => (
                <div key={item.id} className="py-3 flex items-center justify-between gap-3">
                  <div>
                    <p className="font-medium text-sm capitalize">
                      {item.job_role} · {item.interview_type.replace("_", " ")}
                    </p>
                    <p className="text-xs text-slate-500">
                      {new Date(item.created_at).toLocaleDateString()} · {item.total_questions} questions
                    </p>
                  </div>
                  <div className="flex items-center gap-3">
                    <span className="text-sm font-bold text-slate-900 dark:text-white">
                      {item.status === "completed" ? `${item.overall_score}%` : "In Progress"}
                    </span>
                    <Link
                      to={
                        item.status === "completed"
                          ? `/results/${item.id}`
                          : `/interview/start/${item.id}`
                      }
                      className="px-3 py-1.5 rounded-lg text-xs font-medium bg-slate-100 dark:bg-slate-800 hover:bg-brand-50 dark:hover:bg-brand-950 text-slate-700 dark:text-slate-200"
                    >
                      {item.status === "completed" ? "Report" : "Resume"}
                    </Link>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-sm text-slate-400 py-8 text-center">
              No interviews yet. Launch a mock interview to get started!
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
