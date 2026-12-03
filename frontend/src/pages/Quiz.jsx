import React, { useEffect, useState } from "react";
import confetti from "canvas-confetti";
import {
  HelpCircle,
  Clock,
  CheckCircle2,
  XCircle,
  ArrowLeft,
  Play,
  Sparkles,
  Trash2,
} from "lucide-react";
import api from "../services/api";
import LoadingSpinner from "../components/LoadingSpinner";
import { AIReadinessBanner } from "../context/AIStatusContext";

export default function QuizPage() {
  const [quizzes, setQuizzes] = useState([]);
  const [activeQuiz, setActiveQuiz] = useState(null);
  const [answers, setAnswers] = useState({});
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [timeLeft, setTimeLeft] = useState(null);

  // AI Quiz Generator state
  const [topic, setTopic] = useState("");
  const [difficulty, setDifficulty] = useState("Mixed");
  const [questionCount, setQuestionCount] = useState(5);
  const [useResumeContext, setUseResumeContext] = useState(false);
  const [generating, setGenerating] = useState(false);

  const loadQuizzes = async () => {
    try {
      const res = await api.get("/quiz");
      setQuizzes(res.data);
    } catch (err) {
      setError(err.friendlyMessage || "Failed to load quizzes");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadQuizzes();
  }, []);

  useEffect(() => {
    if (!activeQuiz || result) return;
    if (timeLeft === null) return;
    if (timeLeft <= 0) return;
    const t = setInterval(() => {
      setTimeLeft((s) => (s !== null && s > 0 ? s - 1 : 0));
    }, 1000);
    return () => clearInterval(t);
  }, [activeQuiz?.id, result, timeLeft !== null]);

  const startQuiz = async (quizId) => {
    setError("");
    setLoading(true);
    setResult(null);
    setAnswers({});
    try {
      const res = await api.get(`/quiz/${quizId}`);
      setActiveQuiz(res.data);
      setTimeLeft(res.data.time_limit_seconds || 300);
    } catch (err) {
      setError(err.friendlyMessage || "Failed to load quiz");
    } finally {
      setLoading(false);
    }
  };

  const handleGenerateQuiz = async (e) => {
    e.preventDefault();
    if (!topic.trim()) return;
    setError("");
    setGenerating(true);
    try {
      const res = await api.post("/quiz/generate", {
        topic: topic.trim(),
        category: topic.trim().slice(0, 30),
        difficulty,
        question_count: Number(questionCount),
        use_resume_context: useResumeContext,
      });
      setTopic("");
      await loadQuizzes();
      setActiveQuiz(res.data);
      setAnswers({});
      setResult(null);
      setTimeLeft(res.data.time_limit_seconds || 300);
    } catch (err) {
      setError(err.friendlyMessage || "Failed to generate AI quiz");
    } finally {
      setGenerating(false);
    }
  };

  const handleDeleteQuiz = async (quizId) => {
    setError("");
    try {
      await api.delete(`/quiz/${quizId}`);
      setQuizzes((prev) => prev.filter((q) => q.id !== quizId));
    } catch (err) {
      setError(err.friendlyMessage || "Failed to delete quiz");
    }
  };

  const handleSubmit = async () => {
    if (!activeQuiz) return;
    setError("");
    setSubmitting(true);
    try {
      const res = await api.post(`/quiz/${activeQuiz.id}/submit`, { answers });
      setResult(res.data);
      if (res.data.percentage >= 70) {
        confetti({ particleCount: 70, spread: 60, origin: { y: 0.7 } });
      }
    } catch (err) {
      setError(err.friendlyMessage || "Failed to submit quiz");
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return (
      <div className="flex justify-center py-16">
        <LoadingSpinner />
      </div>
    );
  }

  if (result) {
    return (
      <div className="max-w-3xl mx-auto space-y-6">
        <button
          onClick={() => {
            setActiveQuiz(null);
            setResult(null);
            setTimeLeft(null);
          }}
          className="inline-flex items-center gap-1.5 text-sm font-medium text-brand-600 hover:underline"
        >
          <ArrowLeft className="w-4 h-4" /> Back to Quizzes
        </button>

        <div className="bg-white dark:bg-slate-900 rounded-2xl p-6 border border-slate-200 dark:border-slate-800 text-center space-y-2">
          <h1 className="text-2xl font-bold">{result.quiz_title} — Results</h1>
          <div className="text-4xl font-extrabold text-brand-600">{result.percentage}%</div>
          <p className="text-sm text-slate-500">
            {result.correct_count} correct · {result.wrong_count} incorrect out of {result.total_questions}
          </p>
        </div>

        <div className="space-y-4">
          {result.review.map((item, idx) => (
            <div
              key={item.question_id}
              className="bg-white dark:bg-slate-900 rounded-2xl p-5 border border-slate-200 dark:border-slate-800 space-y-3"
            >
              <div className="flex items-start justify-between gap-3">
                <p className="font-semibold text-sm">
                  {idx + 1}. {item.question}
                </p>
                {item.is_correct ? (
                  <CheckCircle2 className="w-5 h-5 text-emerald-500 shrink-0" />
                ) : (
                  <XCircle className="w-5 h-5 text-red-500 shrink-0" />
                )}
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
                {item.options.map((opt, oIdx) => {
                  const isCorrect = oIdx === item.correct_answer;
                  const isChosen = oIdx === item.chosen_answer;
                  return (
                    <div
                      key={oIdx}
                      className={`p-2.5 rounded-xl border ${
                        isCorrect
                          ? "bg-emerald-50 dark:bg-emerald-950/40 border-emerald-400 text-emerald-800 dark:text-emerald-300 font-semibold"
                          : isChosen
                          ? "bg-red-50 dark:bg-red-950/40 border-red-400 text-red-700 dark:text-red-300"
                          : "border-slate-200 dark:border-slate-800"
                      }`}
                    >
                      {opt}
                    </div>
                  );
                })}
              </div>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                <strong>Explanation:</strong> {item.explanation}
              </p>
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (activeQuiz) {
    const mins = timeLeft !== null ? String(Math.floor(timeLeft / 60)).padStart(2, "0") : "00";
    const secs = timeLeft !== null ? String(timeLeft % 60).padStart(2, "0") : "00";

    return (
      <div className="max-w-3xl mx-auto space-y-6">
        <div className="flex items-center justify-between">
          <button
            onClick={() => {
              setActiveQuiz(null);
              setTimeLeft(null);
            }}
            className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 dark:text-slate-300 hover:underline"
          >
            <ArrowLeft className="w-4 h-4" /> Exit Quiz
          </button>
          <div className="flex items-center gap-2">
            {timeLeft !== null && (
              <span
                className={`text-xs font-mono font-semibold px-3 py-1 rounded-full flex items-center gap-1 ${
                  timeLeft <= 60
                    ? "bg-red-50 dark:bg-red-950 text-red-600"
                    : "bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300"
                }`}
              >
                <Clock className="w-3.5 h-3.5" /> {mins}:{secs}
              </span>
            )}
            <span className="text-xs font-semibold px-3 py-1 rounded-full bg-brand-50 dark:bg-brand-950 text-brand-700 dark:text-brand-300">
              {Object.keys(answers).length} / {activeQuiz.questions.length} answered
            </span>
          </div>
        </div>

        {error && (
          <div className="p-3 rounded-xl bg-red-50 dark:bg-red-950/40 border border-red-200 dark:border-red-800 text-red-700 dark:text-red-300 text-sm">
            {error}
          </div>
        )}

        <div className="bg-white dark:bg-slate-900 rounded-2xl p-6 border border-slate-200 dark:border-slate-800">
          <h1 className="text-xl font-bold">{activeQuiz.title}</h1>
          <p className="text-sm text-slate-500">{activeQuiz.description}</p>
        </div>

        <div className="space-y-4">
          {activeQuiz.questions.map((q, idx) => (
            <div
              key={q.id}
              className="bg-white dark:bg-slate-900 rounded-2xl p-5 border border-slate-200 dark:border-slate-800 space-y-3"
            >
              <div className="flex justify-between gap-2">
                <p className="font-semibold text-sm">
                  {idx + 1}. {q.question}
                </p>
                <span className="text-xs px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 h-fit">
                  {q.difficulty}
                </span>
              </div>
              <div className="space-y-2">
                {q.options.map((opt, oIdx) => (
                  <label
                    key={oIdx}
                    className={`flex items-center gap-3 p-3 rounded-xl border cursor-pointer text-sm transition-all ${
                      answers[q.id] === oIdx
                        ? "border-brand-600 bg-brand-50/70 dark:bg-brand-950/40"
                        : "border-slate-200 dark:border-slate-800 hover:bg-slate-50 dark:hover:bg-slate-800/40"
                    }`}
                  >
                    <input
                      type="radio"
                      name={`q-${q.id}`}
                      checked={answers[q.id] === oIdx}
                      onChange={() => setAnswers((prev) => ({ ...prev, [q.id]: oIdx }))}
                      className="accent-brand-600"
                    />
                    <span>{opt}</span>
                  </label>
                ))}
              </div>
            </div>
          ))}
        </div>

        <button
          onClick={handleSubmit}
          disabled={submitting}
          className="w-full py-3 rounded-xl bg-brand-600 hover:bg-brand-700 disabled:opacity-60 text-white font-semibold text-sm shadow-md"
        >
          {submitting ? "Grading..." : "Submit Quiz"}
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <AIReadinessBanner />

      <div>
        <h1 className="text-2xl font-bold">Skill Quizzes</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Generate custom AI quizzes on any topic or practice core interview fundamentals.
        </p>
      </div>

      {error && (
        <div className="p-3 rounded-xl bg-red-50 dark:bg-red-950/40 border border-red-200 dark:border-red-800 text-red-700 dark:text-red-300 text-sm">
          {error}
        </div>
      )}

      {/* AI Quiz Generator */}
      <form
        onSubmit={handleGenerateQuiz}
        className="bg-white dark:bg-slate-900 rounded-2xl p-5 border border-brand-200 dark:border-brand-900/70 space-y-4 shadow-sm"
      >
        <div className="flex items-center gap-2">
          <Sparkles className="w-5 h-5 text-brand-500" />
          <h2 className="font-semibold text-base">Generate Custom AI Quiz</h2>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
          <input
            type="text"
            required
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            placeholder="Any topic (e.g. Kubernetes, React Hooks, SQL Joins)"
            className="md:col-span-2 px-3.5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm outline-none focus:ring-2 focus:ring-brand-500"
          />
          <select
            value={difficulty}
            onChange={(e) => setDifficulty(e.target.value)}
            className="px-3.5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm outline-none"
          >
            <option value="Mixed">Mixed Difficulty</option>
            <option value="Easy">Easy</option>
            <option value="Medium">Medium</option>
            <option value="Hard">Hard</option>
          </select>
          <select
            value={questionCount}
            onChange={(e) => setQuestionCount(Number(e.target.value))}
            className="px-3.5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm outline-none"
          >
            <option value={3}>3 Questions</option>
            <option value={5}>5 Questions</option>
            <option value={8}>8 Questions</option>
            <option value={10}>10 Questions</option>
          </select>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3">
          <label className="inline-flex items-center gap-2 text-xs text-slate-600 dark:text-slate-300 cursor-pointer">
            <input
              type="checkbox"
              checked={useResumeContext}
              onChange={(e) => setUseResumeContext(e.target.checked)}
              className="accent-brand-600"
            />
            Tailor questions to my latest uploaded resume
          </label>
          <button
            type="submit"
            disabled={generating || !topic.trim()}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-brand-600 hover:bg-brand-700 disabled:opacity-60 text-white text-sm font-semibold shadow-sm"
          >
            <Sparkles className="w-4 h-4" />
            {generating ? "Generating AI Quiz..." : "Generate & Start Quiz"}
          </button>
        </div>
      </form>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
        {quizzes.map((q) => (
          <div
            key={q.id}
            className="bg-white dark:bg-slate-900 rounded-2xl p-5 border border-slate-200 dark:border-slate-800 flex flex-col justify-between space-y-4 shadow-sm"
          >
            <div className="space-y-2">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-1.5 flex-wrap">
                  <span className="px-2.5 py-1 rounded-lg text-xs font-semibold bg-brand-50 dark:bg-brand-950 text-brand-700 dark:text-brand-300">
                    {q.category}
                  </span>
                  {q.is_ai_generated && (
                    <span className="px-2 py-0.5 rounded-md text-[11px] font-semibold bg-indigo-50 dark:bg-indigo-950 text-indigo-600 dark:text-indigo-300">
                      AI
                    </span>
                  )}
                </div>
                <span className="text-xs text-slate-500 flex items-center gap-1 shrink-0">
                  <Clock className="w-3.5 h-3.5" /> {Math.round(q.time_limit_seconds / 60)} min
                </span>
              </div>
              <h2 className="text-lg font-bold">{q.title}</h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">{q.description}</p>
            </div>

            <div className="flex items-center justify-between pt-3 border-t border-slate-100 dark:border-slate-800">
              <span className="text-xs font-medium text-slate-500 flex items-center gap-1">
                <HelpCircle className="w-3.5 h-3.5" /> {q.total_questions} Questions
              </span>
              <div className="flex items-center gap-2">
                {q.is_ai_generated && (
                  <button
                    onClick={() => handleDeleteQuiz(q.id)}
                    className="p-2 rounded-xl text-slate-400 hover:text-red-500 hover:bg-red-50 dark:hover:bg-red-950/30"
                    title="Delete custom AI quiz"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                )}
                <button
                  onClick={() => startQuiz(q.id)}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-brand-600 hover:bg-brand-700 text-white text-xs font-semibold"
                >
                  <Play className="w-3.5 h-3.5" /> Start
                </button>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
