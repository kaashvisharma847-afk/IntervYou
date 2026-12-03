import React, { useEffect, useState, useRef } from "react";
import { useParams, useNavigate } from "react-router-dom";
import {
  Clock,
  Send,
  ChevronRight,
  CheckCircle2,
  Sparkles,
  Flag,
  Mic,
  MicOff,
  Lightbulb,
  MessageSquarePlus,
} from "lucide-react";
import api from "../services/api";
import LoadingSpinner from "../components/LoadingSpinner";
import { AIReadinessBanner } from "../context/AIStatusContext";

export default function InterviewPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [interview, setInterview] = useState(null);
  const [currentIdx, setCurrentIdx] = useState(0);
  const [answerText, setAnswerText] = useState("");
  const [evaluation, setEvaluation] = useState(null);
  const [improvedTip, setImprovedTip] = useState(null);
  const [improving, setImproving] = useState(false);

  // Interactive AI Follow-up state
  const [followUpQuestion, setFollowUpQuestion] = useState("");
  const [followUpAnswer, setFollowUpAnswer] = useState("");
  const [followUpEval, setFollowUpEval] = useState(null);
  const [loadingFollowUp, setLoadingFollowUp] = useState(false);
  const [evaluatingFollowUp, setEvaluatingFollowUp] = useState(false);

  const [submitting, setSubmitting] = useState(false);
  const [finishing, setFinishing] = useState(false);
  const [elapsed, setElapsed] = useState(0);
  const [listening, setListening] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const recognitionRef = useRef(null);

  useEffect(() => {
    api
      .get(`/interview/${id}`)
      .then((res) => {
        setInterview(res.data);
        const answeredIds = new Set((res.data.answers || []).map((a) => a.question_id));
        const firstUnanswered = (res.data.questions || []).findIndex((q) => !answeredIds.has(q.id));
        if (firstUnanswered >= 0) setCurrentIdx(firstUnanswered);
      })
      .catch((err) => setError(err.friendlyMessage || "Could not load interview"))
      .finally(() => setLoading(false));
  }, [id]);

  useEffect(() => {
    const timer = setInterval(() => setElapsed((s) => s + 1), 1000);
    return () => clearInterval(timer);
  }, []);

  const currentQuestion = interview?.questions?.[currentIdx];

  useEffect(() => {
    if (!interview || !currentQuestion) return;
    const existing = (interview.answers || []).find((a) => a.question_id === currentQuestion.id);
    if (existing) {
      setAnswerText(existing.user_answer);
      setEvaluation(existing.evaluation || null);
    } else {
      setAnswerText("");
      setEvaluation(null);
    }
    setImprovedTip(null);
    setFollowUpQuestion("");
    setFollowUpAnswer("");
    setFollowUpEval(null);
  }, [currentIdx, interview?.id]);

  const toggleDictation = () => {
    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRec) {
      setError("Speech recognition is not supported in this browser. Please type your answer.");
      return;
    }
    if (listening) {
      recognitionRef.current?.stop();
      setListening(false);
      return;
    }
    const rec = new SpeechRec();
    rec.continuous = true;
    rec.interimResults = true;
    rec.lang = "en-US";
    rec.onresult = (event) => {
      let transcript = "";
      for (let i = 0; i < event.results.length; i++) {
        transcript += event.results[i][0].transcript + " ";
      }
      setAnswerText(transcript.trim());
    };
    rec.onerror = () => setListening(false);
    rec.onend = () => setListening(false);
    recognitionRef.current = rec;
    rec.start();
    setListening(true);
  };

  const handleSubmitAnswer = async () => {
    if (!answerText.trim() || !currentQuestion) return;
    if (listening) {
      recognitionRef.current?.stop();
      setListening(false);
    }
    setError("");
    setSubmitting(true);
    try {
      const res = await api.post(`/interview/${id}/answer`, {
        question_id: currentQuestion.id,
        user_answer: answerText.trim(),
        answer_type: "typed",
        audio_duration_seconds: 0,
      });
      setEvaluation(res.data.evaluation);
      setInterview((prev) => ({
        ...prev,
        answers: [
          ...(prev.answers || []).filter((a) => a.question_id !== currentQuestion.id),
          res.data,
        ],
      }));
    } catch (err) {
      setError(err.friendlyMessage || "Failed to evaluate answer");
    } finally {
      setSubmitting(false);
    }
  };

  const handleImprove = async () => {
    if (!answerText.trim() || !currentQuestion) return;
    setError("");
    setImproving(true);
    try {
      const res = await api.post("/ai/improve-answer", {
        question: currentQuestion.question,
        user_answer: answerText,
        job_role: interview?.job_role,
        experience_level: interview?.experience_level,
      });
      setImprovedTip(res.data);
    } catch (err) {
      setError(err.friendlyMessage || "Failed to generate AI answer rewrite");
    } finally {
      setImproving(false);
    }
  };

  const handleGenerateFollowUp = async () => {
    if (!answerText.trim() || !currentQuestion) return;
    setError("");
    setLoadingFollowUp(true);
    setFollowUpEval(null);
    setFollowUpAnswer("");
    try {
      const res = await api.post("/ai/follow-up", {
        question: currentQuestion.question,
        user_answer: answerText,
        job_role: interview?.job_role,
        experience_level: interview?.experience_level,
      });
      setFollowUpQuestion(res.data.follow_up_question);
    } catch (err) {
      setError(err.friendlyMessage || "Failed to generate follow-up question");
    } finally {
      setLoadingFollowUp(false);
    }
  };

  const handleEvaluateFollowUp = async () => {
    if (!followUpQuestion || !followUpAnswer.trim()) return;
    setError("");
    setEvaluatingFollowUp(true);
    try {
      const res = await api.post("/ai/evaluate-followup", {
        question: followUpQuestion,
        user_answer: followUpAnswer.trim(),
        job_role: interview?.job_role,
        experience_level: interview?.experience_level,
      });
      setFollowUpEval(res.data);
    } catch (err) {
      setError(err.friendlyMessage || "Failed to evaluate follow-up answer");
    } finally {
      setEvaluatingFollowUp(false);
    }
  };

  const handleComplete = async () => {
    setError("");
    setFinishing(true);
    try {
      if (answerText.trim() && currentQuestion) {
        const alreadySaved = (interview.answers || []).some(
          (a) => a.question_id === currentQuestion.id && a.user_answer === answerText.trim()
        );
        if (!alreadySaved) {
          await api.post(`/interview/${id}/answer`, {
            question_id: currentQuestion.id,
            user_answer: answerText.trim(),
            answer_type: "typed",
            audio_duration_seconds: 0,
          });
        }
      }
      await api.post(`/interview/${id}/complete?duration_seconds=${elapsed}`);
      navigate(`/results/${id}`);
    } catch (err) {
      setError(err.friendlyMessage || "Failed to complete interview");
      setFinishing(false);
    }
  };

  if (loading) {
    return (
      <div className="flex justify-center py-16">
        <LoadingSpinner />
      </div>
    );
  }

  if (!interview) {
    return <div className="text-center py-12 text-red-500">{error || "Interview not found"}</div>;
  }

  const questions = interview.questions || [];
  const mins = String(Math.floor(elapsed / 60)).padStart(2, "0");
  const secs = String(elapsed % 60).padStart(2, "0");

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <AIReadinessBanner />

      {/* Top Bar */}
      <div className="flex flex-wrap items-center justify-between gap-4 bg-white dark:bg-slate-900 p-4 rounded-2xl border border-slate-200 dark:border-slate-800">
        <div>
          <span className="text-xs font-semibold uppercase tracking-wider text-brand-600 dark:text-brand-400">
            {interview.interview_type.replace("_", " ")} · {interview.experience_level}
          </span>
          <h1 className="text-lg font-bold">{interview.job_role}</h1>
        </div>
        <div className="flex items-center gap-3">
          <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-slate-100 dark:bg-slate-800 text-sm font-mono">
            <Clock className="w-4 h-4 text-slate-500" />
            <span>{mins}:{secs}</span>
          </div>
          <button
            onClick={handleComplete}
            disabled={finishing}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 disabled:opacity-60 text-white text-sm font-semibold"
          >
            <Flag className="w-4 h-4" />
            {finishing ? "Generating AI Report..." : "Finish & Report"}
          </button>
        </div>
      </div>

      {/* Question Stepper */}
      <div className="flex gap-2 overflow-x-auto pb-1">
        {questions.map((q, idx) => {
          const isAnswered = (interview.answers || []).some((a) => a.question_id === q.id);
          return (
            <button
              key={q.id}
              onClick={() => setCurrentIdx(idx)}
              className={`px-3.5 py-2 rounded-xl text-xs font-semibold flex items-center gap-1.5 shrink-0 border transition-all ${
                idx === currentIdx
                  ? "bg-brand-600 text-white border-brand-600"
                  : isAnswered
                  ? "bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 border-emerald-200 dark:border-emerald-800"
                  : "bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-800"
              }`}
            >
              <span>Q{idx + 1}</span>
              {isAnswered && <CheckCircle2 className="w-3.5 h-3.5" />}
            </button>
          );
        })}
      </div>

      {error && (
        <div className="p-3 rounded-xl bg-red-50 dark:bg-red-950/40 border border-red-200 dark:border-red-800 text-red-700 dark:text-red-300 text-sm">
          {error}
        </div>
      )}

      {/* Question Card */}
      {currentQuestion && (
        <div className="bg-white dark:bg-slate-900 rounded-2xl p-6 border border-slate-200 dark:border-slate-800 space-y-5 shadow-sm">
          <div className="flex items-center justify-between gap-2">
            <span className="px-2.5 py-1 rounded-lg text-xs font-medium bg-indigo-50 dark:bg-indigo-950 text-indigo-700 dark:text-indigo-300">
              {currentQuestion.category}
            </span>
            <span className="px-2.5 py-1 rounded-lg text-xs font-medium bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300">
              {currentQuestion.difficulty}
            </span>
          </div>

          <h2 className="text-xl font-semibold leading-relaxed text-slate-900 dark:text-white">
            {currentQuestion.question}
          </h2>

          <div>
            <div className="flex items-center justify-between mb-2">
              <label className="text-sm font-medium text-slate-600 dark:text-slate-400">
                Your Answer
              </label>
              <button
                type="button"
                onClick={toggleDictation}
                className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-lg text-xs font-medium transition-colors ${
                  listening
                    ? "bg-red-100 text-red-700 dark:bg-red-950 dark:text-red-300 animate-pulse"
                    : "bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 hover:bg-slate-200"
                }`}
              >
                {listening ? <MicOff className="w-3.5 h-3.5" /> : <Mic className="w-3.5 h-3.5" />}
                {listening ? "Stop Dictation" : "Dictate Answer"}
              </button>
            </div>
            <textarea
              rows={6}
              value={answerText}
              onChange={(e) => setAnswerText(e.target.value)}
              placeholder="Structure your answer clearly. Mention concrete examples, trade-offs, and measurable outcomes..."
              className="w-full p-4 rounded-xl border border-slate-300 dark:border-slate-700 bg-slate-50/50 dark:bg-slate-800/50 text-sm outline-none focus:ring-2 focus:ring-brand-500"
            />
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={handleImprove}
                disabled={improving || !answerText.trim()}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-slate-200 dark:border-slate-700 text-xs font-semibold hover:bg-slate-100 dark:hover:bg-slate-800 disabled:opacity-50"
              >
                <Lightbulb className="w-4 h-4 text-amber-500" />
                {improving ? "Rewriting..." : "AI Rewrite Tip"}
              </button>
              <button
                type="button"
                onClick={handleGenerateFollowUp}
                disabled={loadingFollowUp || !answerText.trim()}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-slate-200 dark:border-slate-700 text-xs font-semibold hover:bg-slate-100 dark:hover:bg-slate-800 disabled:opacity-50"
              >
                <MessageSquarePlus className="w-4 h-4 text-indigo-500" />
                {loadingFollowUp ? "Thinking..." : "Ask AI Follow-Up"}
              </button>
            </div>

            <div className="flex items-center gap-2.5">
              <button
                type="button"
                onClick={handleSubmitAnswer}
                disabled={submitting || !answerText.trim()}
                className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-brand-600 hover:bg-brand-700 disabled:opacity-50 text-white text-sm font-semibold shadow-sm"
              >
                <Send className="w-4 h-4" />
                {submitting ? "Evaluating..." : "Submit & Evaluate"}
              </button>

              {currentIdx < questions.length - 1 ? (
                <button
                  type="button"
                  onClick={() => setCurrentIdx((i) => i + 1)}
                  className="inline-flex items-center gap-1 px-4 py-2.5 rounded-xl bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-700 text-sm font-semibold"
                >
                  Next <ChevronRight className="w-4 h-4" />
                </button>
              ) : (
                <button
                  type="button"
                  onClick={handleComplete}
                  disabled={finishing}
                  className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-sm font-semibold"
                >
                  View Final Report <ChevronRight className="w-4 h-4" />
                </button>
              )}
            </div>
          </div>

          {improvedTip && (
            <div className="p-4 rounded-xl bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-800 text-sm space-y-2">
              <p className="font-semibold text-amber-800 dark:text-amber-300">AI Polished Rewrite</p>
              <p className="whitespace-pre-line text-slate-700 dark:text-slate-300">
                {improvedTip.improved_answer}
              </p>
              {improvedTip.tip && (
                <p className="text-xs font-medium text-amber-700 dark:text-amber-400">
                  Coaching Tip: {improvedTip.tip}
                </p>
              )}
            </div>
          )}

          {followUpQuestion && (
            <div className="p-4 rounded-xl bg-indigo-50/70 dark:bg-indigo-950/30 border border-indigo-200 dark:border-indigo-800 space-y-3">
              <div>
                <span className="text-xs font-semibold uppercase tracking-wider text-indigo-600 dark:text-indigo-400">
                  AI Interviewer Follow-Up
                </span>
                <p className="font-semibold text-sm mt-1 text-slate-900 dark:text-white">
                  {followUpQuestion}
                </p>
              </div>
              <textarea
                rows={3}
                value={followUpAnswer}
                onChange={(e) => setFollowUpAnswer(e.target.value)}
                placeholder="Respond to the interviewer's follow-up..."
                className="w-full p-3 rounded-xl border border-indigo-200 dark:border-indigo-800 bg-white dark:bg-slate-900 text-sm outline-none focus:ring-2 focus:ring-indigo-500"
              />
              <div className="flex justify-end">
                <button
                  type="button"
                  onClick={handleEvaluateFollowUp}
                  disabled={evaluatingFollowUp || !followUpAnswer.trim()}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 disabled:opacity-50 text-white text-xs font-semibold"
                >
                  <Send className="w-3.5 h-3.5" />
                  {evaluatingFollowUp ? "Evaluating..." : "Evaluate Follow-Up"}
                </button>
              </div>
              {followUpEval && (
                <div className="p-3 rounded-xl bg-white dark:bg-slate-900 border border-indigo-100 dark:border-indigo-900 text-xs space-y-1.5">
                  <div className="flex justify-between font-bold text-sm">
                    <span>Follow-Up Score</span>
                    <span className="text-indigo-600">{followUpEval.score}/10</span>
                  </div>
                  <p className="text-slate-600 dark:text-slate-300">{followUpEval.improvement_tip}</p>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* Instant Evaluation Panel */}
      {evaluation && (
        <div className="bg-white dark:bg-slate-900 rounded-2xl p-6 border border-brand-200 dark:border-brand-900 space-y-4 shadow-sm">
          <div className="flex items-center justify-between">
            <h3 className="font-bold text-base flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-brand-500" /> Instant AI Evaluation
            </h3>
            <span className="px-3 py-1 rounded-full bg-brand-600 text-white text-sm font-bold">
              {evaluation.score} / 10
            </span>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-center">
            <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800">
              <div className="text-xs text-slate-500">Correctness</div>
              <div className="font-bold text-base">{evaluation.correctness}/10</div>
            </div>
            <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800">
              <div className="text-xs text-slate-500">Depth</div>
              <div className="font-bold text-base">{evaluation.technical_depth}/10</div>
            </div>
            <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800">
              <div className="text-xs text-slate-500">Clarity</div>
              <div className="font-bold text-base">{evaluation.clarity}/10</div>
            </div>
            <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800">
              <div className="text-xs text-slate-500">Confidence</div>
              <div className="font-bold text-base">{evaluation.confidence}/10</div>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
            <div>
              <p className="font-semibold text-emerald-700 dark:text-emerald-400 mb-1">Strengths</p>
              <ul className="list-disc pl-4 space-y-1 text-slate-600 dark:text-slate-300">
                {(evaluation.strengths || []).map((s, i) => (
                  <li key={i}>{s}</li>
                ))}
              </ul>
            </div>
            <div>
              <p className="font-semibold text-amber-700 dark:text-amber-400 mb-1">
                Improvements &amp; Missing Points
              </p>
              <ul className="list-disc pl-4 space-y-1 text-slate-600 dark:text-slate-300">
                {(evaluation.weaknesses || []).map((w, i) => (
                  <li key={i}>{w}</li>
                ))}
              </ul>
              {evaluation.missing_points?.length > 0 && (
                <p className="text-xs text-slate-500 mt-2">
                  <strong>Missed:</strong> {evaluation.missing_points.join(", ")}
                </p>
              )}
            </div>
          </div>

          <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/70 text-sm">
            <p className="font-semibold mb-1">Ideal Answer Framework</p>
            <p className="text-slate-600 dark:text-slate-300">{evaluation.ideal_answer}</p>
            <p className="mt-2 text-xs font-medium text-brand-600 dark:text-brand-400">
              Tip: {evaluation.improvement_tip}
            </p>
          </div>
        </div>
      )}
    </div>
  );
}
