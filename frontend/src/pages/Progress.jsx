import React, { useEffect, useState } from "react";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
} from "recharts";
import { TrendingUp, Award, HelpCircle, FileText } from "lucide-react";
import api from "../services/api";
import LoadingSpinner from "../components/LoadingSpinner";

export default function ProgressPage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get("/dashboard/progress")
      .then((res) => setData(res.data))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="flex justify-center py-16">
        <LoadingSpinner />
      </div>
    );
  }

  const skillChart = Object.entries(data?.skill_breakdown || {}).map(([skill, score]) => ({
    skill,
    score,
  }));

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Progress & Skill Mastery</h1>
        <p className="text-sm text-slate-500">
          Track your growth across interviews, skill categories, and quizzes.
        </p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white dark:bg-slate-900 rounded-2xl p-5 border border-slate-200 dark:border-slate-800">
          <div className="flex items-center justify-between text-slate-500 text-xs mb-2">
            <span>Interviews Completed</span>
            <TrendingUp className="w-4 h-4 text-brand-500" />
          </div>
          <div className="text-2xl font-bold">{data?.total_interviews ?? 0}</div>
        </div>
        <div className="bg-white dark:bg-slate-900 rounded-2xl p-5 border border-slate-200 dark:border-slate-800">
          <div className="flex items-center justify-between text-slate-500 text-xs mb-2">
            <span>Best Interview Score</span>
            <Award className="w-4 h-4 text-emerald-500" />
          </div>
          <div className="text-2xl font-bold">{data?.best_score ?? 0}%</div>
        </div>
        <div className="bg-white dark:bg-slate-900 rounded-2xl p-5 border border-slate-200 dark:border-slate-800">
          <div className="flex items-center justify-between text-slate-500 text-xs mb-2">
            <span>Quiz Average</span>
            <HelpCircle className="w-4 h-4 text-indigo-500" />
          </div>
          <div className="text-2xl font-bold">{data?.avg_quiz_score ?? 0}%</div>
        </div>
        <div className="bg-white dark:bg-slate-900 rounded-2xl p-5 border border-slate-200 dark:border-slate-800">
          <div className="flex items-center justify-between text-slate-500 text-xs mb-2">
            <span>Resumes Analyzed</span>
            <FileText className="w-4 h-4 text-amber-500" />
          </div>
          <div className="text-2xl font-bold">{data?.resumes_count ?? 0}</div>
        </div>
      </div>

      <div className="bg-white dark:bg-slate-900 rounded-2xl p-6 border border-slate-200 dark:border-slate-800">
        <h2 className="text-base font-semibold mb-4">Skill Breakdown by Question Category</h2>
        {skillChart.length > 0 ? (
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={skillChart}>
                <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.15} />
                <XAxis dataKey="skill" tick={{ fontSize: 11 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="score" fill="#0c87eb" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        ) : (
          <p className="text-sm text-slate-400 py-10 text-center">
            Complete mock interviews to build your skill breakdown chart.
          </p>
        )}
      </div>

      <div className="bg-white dark:bg-slate-900 rounded-2xl p-6 border border-slate-200 dark:border-slate-800">
        <h2 className="text-base font-semibold mb-4">Recent Quiz Attempts</h2>
        {data?.recent_quiz_attempts?.length > 0 ? (
          <div className="divide-y divide-slate-100 dark:divide-slate-800">
            {data.recent_quiz_attempts.map((a) => (
              <div key={a.id} className="py-3 flex items-center justify-between text-sm">
                <div>
                  <p className="font-medium">{a.quiz_title}</p>
                  <p className="text-xs text-slate-500">
                    {a.correct_count}/{a.total_questions} correct ·{" "}
                    {new Date(a.created_at).toLocaleDateString()}
                  </p>
                </div>
                <span className="font-bold text-brand-600">{a.percentage}%</span>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-sm text-slate-400 py-6 text-center">No quiz attempts yet.</p>
        )}
      </div>
    </div>
  );
}
