import React, { useEffect, useState } from "react";
import { useParams, Link } from "react-router-dom";
import {
  ResponsiveContainer,
  RadarChart,
  PolarGrid,
  PolarAngleAxis,
  Radar,
} from "recharts";
import { Award, CheckCircle2, AlertTriangle, ArrowLeft, Sparkles } from "lucide-react";
import api from "../services/api";
import LoadingSpinner from "../components/LoadingSpinner";

export default function ResultsPage() {
  const { id } = useParams();
  const [interview, setInterview] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get(`/interview/${id}`)
      .then((res) => setInterview(res.data))
      .finally(() => setLoading(false));
  }, [id]);

  if (loading) {
    return (
      <div className="flex justify-center py-16">
        <LoadingSpinner />
      </div>
    );
  }

  if (!interview) {
    return <div className="text-center py-12 text-slate-500">Interview report not found.</div>;
  }

  const report = interview.final_report || {};
  const radarData = [
    { metric: "Technical", score: interview.technical_score || 0 },
    { metric: "Communication", score: interview.communication_score || 0 },
    { metric: "Problem Solving", score: interview.problem_solving_score || 0 },
    { metric: "Confidence", score: interview.confidence_score || 0 },
    { metric: "Overall", score: interview.overall_score || 0 },
  ];

  const answerByQ = {};
  (interview.answers || []).forEach((a) => {
    answerByQ[a.question_id] = a;
  });

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      <div className="flex items-center justify-between">
        <Link to="/history" className="inline-flex items-center gap-1.5 text-sm font-medium text-brand-600 hover:underline">
          <ArrowLeft className="w-4 h-4" /> Back to History
        </Link>
        <Link
          to="/interview"
          className="px-4 py-2 rounded-xl bg-brand-600 hover:bg-brand-700 text-white text-xs font-semibold"
        >
          New Mock Interview
        </Link>
      </div>

      {/* Header Score Card */}
      <div className="bg-white dark:bg-slate-900 rounded-2xl p-6 border border-slate-200 dark:border-slate-800 grid grid-cols-1 md:grid-cols-3 gap-6 items-center">
        <div className="md:col-span-2 space-y-3">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-brand-50 dark:bg-brand-950 text-brand-700 dark:text-brand-300 text-xs font-semibold capitalize">
            <Award className="w-3.5 h-3.5" /> {interview.interview_type.replace("_", " ")} · {interview.experience_level}
          </div>
          <h1 className="text-2xl font-bold">{interview.job_role} — Final Report</h1>
          <p className="text-sm text-slate-600 dark:text-slate-300">
            {report.ai_final_feedback || "Interview completed."}
          </p>
          <div className="flex flex-wrap gap-3 pt-2">
            <div className="px-4 py-2 rounded-xl bg-slate-50 dark:bg-slate-800">
              <span className="text-xs text-slate-500 block">Overall</span>
              <span className="text-xl font-bold text-brand-600">{interview.overall_score}%</span>
            </div>
            <div className="px-4 py-2 rounded-xl bg-slate-50 dark:bg-slate-800">
              <span className="text-xs text-slate-500 block">Technical</span>
              <span className="text-xl font-bold">{interview.technical_score}%</span>
            </div>
            <div className="px-4 py-2 rounded-xl bg-slate-50 dark:bg-slate-800">
              <span className="text-xs text-slate-500 block">Communication</span>
              <span className="text-xl font-bold">{interview.communication_score}%</span>
            </div>
            <div className="px-4 py-2 rounded-xl bg-slate-50 dark:bg-slate-800">
              <span className="text-xs text-slate-500 block">Confidence</span>
              <span className="text-xl font-bold">{interview.confidence_score}%</span>
            </div>
          </div>
        </div>

        <div className="h-56">
          <ResponsiveContainer width="100%" height="100%">
            <RadarChart data={radarData}>
              <PolarGrid />
              <PolarAngleAxis dataKey="metric" tick={{ fontSize: 11 }} />
              <Radar dataKey="score" stroke="#0c87eb" fill="#0c87eb" fillOpacity={0.35} />
            </RadarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Strengths, Weaknesses & Plan */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
        <div className="bg-white dark:bg-slate-900 rounded-2xl p-5 border border-slate-200 dark:border-slate-800">
          <h2 className="font-semibold text-sm text-emerald-600 flex items-center gap-1.5 mb-3">
            <CheckCircle2 className="w-4 h-4" /> Key Strengths
          </h2>
          <ul className="list-disc pl-4 space-y-1.5 text-sm text-slate-600 dark:text-slate-300">
            {(report.strengths || []).map((s, i) => (
              <li key={i}>{s}</li>
            ))}
          </ul>
        </div>

        <div className="bg-white dark:bg-slate-900 rounded-2xl p-5 border border-slate-200 dark:border-slate-800">
          <h2 className="font-semibold text-sm text-amber-600 flex items-center gap-1.5 mb-3">
            <AlertTriangle className="w-4 h-4" /> Areas to Improve
          </h2>
          <ul className="list-disc pl-4 space-y-1.5 text-sm text-slate-600 dark:text-slate-300">
            {(report.weaknesses || []).map((w, i) => (
              <li key={i}>{w}</li>
            ))}
          </ul>
        </div>

        <div className="bg-white dark:bg-slate-900 rounded-2xl p-5 border border-slate-200 dark:border-slate-800">
          <h2 className="font-semibold text-sm text-brand-600 flex items-center gap-1.5 mb-3">
            <Sparkles className="w-4 h-4" /> Improvement Plan
          </h2>
          <ul className="list-disc pl-4 space-y-1.5 text-sm text-slate-600 dark:text-slate-300">
            {(report.personalized_improvement_plan || []).map((p, i) => (
              <li key={i}>{p}</li>
            ))}
          </ul>
        </div>
      </div>

      {/* Recommended Topics */}
      {report.recommended_topics?.length > 0 && (
        <div className="bg-white dark:bg-slate-900 rounded-2xl p-5 border border-slate-200 dark:border-slate-800">
          <h2 className="font-semibold text-sm mb-3">Recommended Study Topics</h2>
          <div className="flex flex-wrap gap-2">
            {report.recommended_topics.map((topic, i) => (
              <span
                key={i}
                className="px-3 py-1 rounded-xl text-xs font-medium bg-indigo-50 dark:bg-indigo-950/60 text-indigo-700 dark:text-indigo-300 border border-indigo-200 dark:border-indigo-800"
              >
                {topic}
              </span>
            ))}
          </div>
        </div>
      )}

      {/* Question-by-Question Review */}
      <div className="space-y-4">
        <h2 className="text-lg font-bold">Question-by-Question Breakdown</h2>
        {(interview.questions || []).map((q, idx) => {
          const ans = answerByQ[q.id];
          const ev = ans?.evaluation;
          return (
            <div
              key={q.id}
              className="bg-white dark:bg-slate-900 rounded-2xl p-5 border border-slate-200 dark:border-slate-800 space-y-3"
            >
              <div className="flex items-start justify-between gap-3">
                <div>
                  <span className="text-xs font-semibold text-brand-600">{q.category}</span>
                  <h3 className="font-semibold text-sm mt-0.5">
                    Q{idx + 1}. {q.question}
                  </h3>
                </div>
                {ev && (
                  <span className="px-3 py-1 rounded-full bg-brand-50 dark:bg-brand-950 text-brand-700 dark:text-brand-300 text-xs font-bold shrink-0">
                    {ev.score}/10
                  </span>
                )}
              </div>

              {ans ? (
                <>
                  <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 text-sm">
                    <span className="text-xs font-semibold text-slate-500 block mb-1">Your Answer:</span>
                    {ans.user_answer}
                  </div>
                  {ev && (
                    <div className="text-xs text-slate-600 dark:text-slate-300 space-y-1.5">
                      <p><strong>AI Tip:</strong> {ev.improvement_tip}</p>
                      <p><strong>Ideal Answer:</strong> {ev.ideal_answer}</p>
                      {ev.missing_points?.length > 0 && (
                        <p>
                          <strong>Missing Points:</strong> {ev.missing_points.join(", ")}
                        </p>
                      )}
                      {ev.filler_words?.length > 0 && (
                        <p className="text-amber-600 dark:text-amber-400">
                          <strong>Filler Words Detected:</strong> {ev.filler_words.join(", ")}
                        </p>
                      )}
                    </div>
                  )}
                </>
              ) : (
                <p className="text-xs text-slate-400 italic">No answer submitted for this question.</p>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
