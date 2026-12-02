import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { History, Trash2, Eye, Play, Search } from "lucide-react";
import api from "../services/api";
import LoadingSpinner from "../components/LoadingSpinner";

export default function HistoryPage() {
  const [interviews, setInterviews] = useState([]);
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState("all");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get("/interview")
      .then((res) => setInterviews(res.data))
      .finally(() => setLoading(false));
  }, []);

  const handleDelete = async (id) => {
    await api.delete(`/interview/${id}`);
    setInterviews((prev) => prev.filter((i) => i.id !== id));
  };

  const filtered = interviews.filter((i) => {
    const matchesSearch =
      i.job_role.toLowerCase().includes(search.toLowerCase()) ||
      i.interview_type.toLowerCase().includes(search.toLowerCase());
    const matchesFilter = filter === "all" || i.interview_type === filter;
    return matchesSearch && matchesFilter;
  });

  if (loading) {
    return (
      <div className="flex justify-center py-16">
        <LoadingSpinner />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Interview History</h1>
          <p className="text-sm text-slate-500">Review past mock sessions, scores, and detailed reports.</p>
        </div>
        <Link
          to="/interview"
          className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-brand-600 hover:bg-brand-700 text-white text-sm font-semibold w-fit"
        >
          <Play className="w-4 h-4" /> New Interview
        </Link>
      </div>

      <div className="flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by role or type..."
            className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-sm outline-none focus:ring-2 focus:ring-brand-500"
          />
        </div>
        <select
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          className="px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-sm outline-none"
        >
          <option value="all">All Types</option>
          <option value="technical">Technical</option>
          <option value="hr">Behavioral / HR</option>
          <option value="voice">Voice</option>
          <option value="mixed">Mixed</option>
          <option value="resume_based">Resume-Based</option>
        </select>
      </div>

      {filtered.length === 0 ? (
        <div className="bg-white dark:bg-slate-900 rounded-2xl p-12 border border-slate-200 dark:border-slate-800 text-center">
          <History className="w-10 h-10 text-slate-300 mx-auto mb-3" />
          <p className="text-sm text-slate-500">No interview sessions match your filter.</p>
        </div>
      ) : (
        <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 dark:bg-slate-800/60 text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-5 py-3.5">Role & Type</th>
                  <th className="px-5 py-3.5">Level</th>
                  <th className="px-5 py-3.5">Score</th>
                  <th className="px-5 py-3.5">Status</th>
                  <th className="px-5 py-3.5">Date</th>
                  <th className="px-5 py-3.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {filtered.map((item) => (
                  <tr key={item.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/30">
                    <td className="px-5 py-4">
                      <div className="font-semibold">{item.job_role}</div>
                      <div className="text-xs text-slate-500 capitalize">
                        {item.interview_type.replace("_", " ")} · {item.total_questions} Qs
                      </div>
                    </td>
                    <td className="px-5 py-4">{item.experience_level}</td>
                    <td className="px-5 py-4 font-bold">
                      {item.status === "completed" ? `${item.overall_score}%` : "—"}
                    </td>
                    <td className="px-5 py-4">
                      <span
                        className={`px-2.5 py-1 rounded-full text-xs font-medium ${
                          item.status === "completed"
                            ? "bg-emerald-50 dark:bg-emerald-950/50 text-emerald-700 dark:text-emerald-300"
                            : "bg-amber-50 dark:bg-amber-950/50 text-amber-700 dark:text-amber-300"
                        }`}
                      >
                        {item.status === "completed" ? "Completed" : "In Progress"}
                      </span>
                    </td>
                    <td className="px-5 py-4 text-slate-500">
                      {new Date(item.created_at).toLocaleDateString()}
                    </td>
                    <td className="px-5 py-4 text-right space-x-2">
                      <Link
                        to={
                          item.status === "completed"
                            ? `/results/${item.id}`
                            : `/interview/start/${item.id}`
                        }
                        className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-slate-100 dark:bg-slate-800 hover:bg-brand-50 text-xs font-semibold"
                      >
                        <Eye className="w-3.5 h-3.5" />
                        {item.status === "completed" ? "Report" : "Continue"}
                      </Link>
                      <button
                        onClick={() => handleDelete(item.id)}
                        className="p-1.5 rounded-lg text-slate-400 hover:text-red-500"
                        title="Delete"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
