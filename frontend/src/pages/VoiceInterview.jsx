import React, { useEffect, useState, useRef } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import {
  Mic,
  MicOff,
  Volume2,
  VolumeX,
  Play,
  Send,
  Flag,
  ChevronRight,
  CheckCircle2,
  RotateCcw,
  Radio,
  Sparkles,
} from "lucide-react";
import api from "../services/api";
import { useAuth } from "../context/AuthContext";
import LoadingSpinner from "../components/LoadingSpinner";
import { AIReadinessBanner } from "../context/AIStatusContext";

export default function VoiceInterviewPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const initialId = searchParams.get("id");

  const [interview, setInterview] = useState(null);
  const [currentIdx, setCurrentIdx] = useState(0);
  const [transcript, setTranscript] = useState("");
  const [interimText, setInterimText] = useState("");
  const [recording, setRecording] = useState(false);
  const [audioRecording, setAudioRecording] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const [recordSeconds, setRecordSeconds] = useState(0);
  const [totalElapsed, setTotalElapsed] = useState(0);
  const [speechMetrics, setSpeechMetrics] = useState(null);
  const [evaluation, setEvaluation] = useState(null);
  const [ttsEnabled, setTtsEnabled] = useState(true);
  const [loading, setLoading] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const recognitionRef = useRef(null);
  const mediaRecorderRef = useRef(null);
  const audioChunksRef = useRef([]);
  const wantRecordingRef = useRef(false);
  const baseTextRef = useRef("");

  useEffect(() => {
    if (initialId) {
      setLoading(true);
      api
        .get(`/interview/${initialId}`)
        .then((res) => setInterview(res.data))
        .catch((err) => setError(err.friendlyMessage || "Could not load voice interview"))
        .finally(() => setLoading(false));
    }
  }, [initialId]);

  useEffect(() => {
    if (!interview) return;
    const t = setInterval(() => setTotalElapsed((s) => s + 1), 1000);
    return () => clearInterval(t);
  }, [interview?.id]);

  useEffect(() => {
    if (!recording && !audioRecording) return;
    const t = setInterval(() => setRecordSeconds((s) => s + 1), 1000);
    return () => clearInterval(t);
  }, [recording, audioRecording]);

  const currentQuestion = interview?.questions?.[currentIdx];

  const speakQuestion = (text) => {
    if (!text || !("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    utter.rate = 1.0;
    window.speechSynthesis.speak(utter);
  };

  useEffect(() => {
    if (!interview || !currentQuestion) return;
    const existing = (interview.answers || []).find((a) => a.question_id === currentQuestion.id);
    if (existing) {
      setTranscript(existing.user_answer);
      setEvaluation(existing.evaluation || null);
    } else {
      setTranscript("");
      setEvaluation(null);
    }
    setInterimText("");
    setSpeechMetrics(null);
    if (ttsEnabled) {
      speakQuestion(currentQuestion.question);
    }
    return () => {
      if ("speechSynthesis" in window) window.speechSynthesis.cancel();
    };
  }, [currentQuestion?.id, interview?.id]);

  const startNewVoiceSession = async () => {
    setError("");
    setLoading(true);
    try {
      const res = await api.post("/interview/start", {
        interview_type: "voice",
        job_role: user?.target_role || "Full Stack Developer",
        experience_level: user?.experience_level || "Junior",
        question_count: 5,
      });
      setInterview(res.data);
      setCurrentIdx(0);
    } catch (err) {
      setError(err.friendlyMessage || "Failed to start voice interview");
    } finally {
      setLoading(false);
    }
  };

  const analyzeTranscriptSpeech = async (text, seconds) => {
    if (!text.trim()) return;
    try {
      const res = await api.post("/speech/analyze", {
        transcript: text.trim(),
        duration_seconds: Math.max(seconds, 5),
      });
      setSpeechMetrics(res.data);
    } catch (err) {
      setError(err.friendlyMessage || "Speech analysis unavailable");
    }
  };

  const stopRecognition = () => {
    wantRecordingRef.current = false;
    try {
      recognitionRef.current?.stop();
    } catch {
      // ignore
    }
    setRecording(false);
    setInterimText("");
  };

  const toggleRecording = () => {
    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (recording) {
      stopRecognition();
      const combined = (transcript + " " + interimText).trim();
      setTranscript(combined);
      if (combined) {
        analyzeTranscriptSpeech(combined, recordSeconds);
      }
      return;
    }

    if (!SpeechRec) {
      toggleAudioUploadRecording();
      return;
    }

    setError("");
    setRecordSeconds(0);
    setSpeechMetrics(null);
    baseTextRef.current = transcript.trim();
    wantRecordingRef.current = true;

    const startRec = () => {
      const rec = new SpeechRec();
      rec.continuous = true;
      rec.interimResults = true;
      rec.lang = "en-US";

      rec.onresult = (event) => {
        let finalPart = "";
        let interimPart = "";
        for (let i = 0; i < event.results.length; i++) {
          const piece = event.results[i][0].transcript;
          if (event.results[i].isFinal) {
            finalPart += piece + " ";
          } else {
            interimPart += piece + " ";
          }
        }
        const merged = [baseTextRef.current, finalPart.trim()].filter(Boolean).join(" ");
        setTranscript(merged);
        setInterimText(interimPart.trim());
      };

      rec.onerror = (e) => {
        if (e.error === "not-allowed" || e.error === "service-not-allowed") {
          setError("Microphone permission denied. Please allow mic access or type your answer.");
          wantRecordingRef.current = false;
          setRecording(false);
        }
      };

      rec.onend = () => {
        if (wantRecordingRef.current) {
          setTranscript((prev) => {
            baseTextRef.current = prev.trim();
            return prev;
          });
          try {
            rec.start();
          } catch {
            wantRecordingRef.current = false;
            setRecording(false);
          }
        } else {
          setRecording(false);
        }
      };

      recognitionRef.current = rec;
      rec.start();
    };

    try {
      startRec();
      setRecording(true);
    } catch {
      setError("Could not start microphone. Try AI Audio Recording or type manually.");
    }
  };

  const toggleAudioUploadRecording = async () => {
    if (audioRecording && mediaRecorderRef.current) {
      mediaRecorderRef.current.stop();
      setAudioRecording(false);
      return;
    }

    if (!navigator.mediaDevices?.getUserMedia) {
      setError("Microphone recording is not supported in this browser. Please type your response.");
      return;
    }

    setError("");
    setRecordSeconds(0);
    setSpeechMetrics(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      audioChunksRef.current = [];
      recorder.ondataavailable = (ev) => {
        if (ev.data.size > 0) audioChunksRef.current.push(ev.data);
      };
      recorder.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        const blob = new Blob(audioChunksRef.current, { type: recorder.mimeType || "audio/webm" });
        if (blob.size === 0) return;
        setTranscribing(true);
        try {
          const formData = new FormData();
          formData.append("file", blob, "voice-answer.webm");
          const res = await api.post("/speech/transcribe", formData, {
            headers: { "Content-Type": "multipart/form-data" },
          });
          const text = (res.data.transcript || "").trim();
          const combined = [transcript.trim(), text].filter(Boolean).join(" ");
          setTranscript(combined);
          if (combined) {
            await analyzeTranscriptSpeech(combined, recordSeconds);
          }
        } catch (err) {
          setError(err.friendlyMessage || "AI audio transcription failed");
        } finally {
          setTranscribing(false);
        }
      };
      mediaRecorderRef.current = recorder;
      recorder.start();
      setAudioRecording(true);
    } catch {
      setError("Microphone permission denied. Allow microphone access or type your answer.");
    }
  };

  const submitCurrentAnswer = async () => {
    const finalAnswer = (transcript + " " + interimText).trim();
    if (!finalAnswer || !currentQuestion) return null;
    if (recording) stopRecognition();

    setError("");
    setSubmitting(true);
    try {
      const res = await api.post(`/interview/${interview.id}/answer`, {
        question_id: currentQuestion.id,
        user_answer: finalAnswer,
        answer_type: "voice",
        audio_duration_seconds: recordSeconds || 25,
      });
      setEvaluation(res.data.evaluation);
      setInterview((prev) => ({
        ...prev,
        answers: [
          ...(prev.answers || []).filter((a) => a.question_id !== currentQuestion.id),
          res.data,
        ],
      }));
      return res.data;
    } catch (err) {
      setError(err.friendlyMessage || "Failed to submit voice answer");
      return null;
    } finally {
      setSubmitting(false);
    }
  };

  const handleNext = async () => {
    if (recording) stopRecognition();
    const hasUnsaved = (transcript + " " + interimText).trim();
    const alreadySaved = (interview.answers || []).some(
      (a) => a.question_id === currentQuestion?.id && a.user_answer === hasUnsaved
    );
    if (hasUnsaved && !alreadySaved) {
      const saved = await submitCurrentAnswer();
      if (!saved) return;
    }
    if (currentIdx < (interview.questions?.length || 0) - 1) {
      setCurrentIdx((i) => i + 1);
    }
  };

  const handleFinish = async () => {
    if (recording) stopRecognition();
    const hasUnsaved = (transcript + " " + interimText).trim();
    const alreadySaved = (interview.answers || []).some(
      (a) => a.question_id === currentQuestion?.id && a.user_answer === hasUnsaved
    );
    if (hasUnsaved && !alreadySaved) {
      const saved = await submitCurrentAnswer();
      if (!saved) return;
    }
    setLoading(true);
    try {
      await api.post(`/interview/${interview.id}/complete?duration_seconds=${totalElapsed}`);
      navigate(`/results/${interview.id}`);
    } catch (err) {
      setError(err.friendlyMessage || "Failed to finalize");
      setLoading(false);
    }
  };

  if (loading && !interview) {
    return (
      <div className="flex justify-center py-16">
        <LoadingSpinner />
      </div>
    );
  }

  if (!interview) {
    return (
      <div className="max-w-2xl mx-auto space-y-6">
        <AIReadinessBanner />
        <div className="bg-white dark:bg-slate-900 rounded-2xl p-8 border border-slate-200 dark:border-slate-800 text-center space-y-5 shadow-sm">
          <div className="w-16 h-16 rounded-2xl bg-brand-50 dark:bg-brand-950 text-brand-600 dark:text-brand-400 flex items-center justify-center mx-auto">
            <Mic className="w-8 h-8" />
          </div>
          <h1 className="text-2xl font-bold">AI Voice Interview Simulator</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Practice speaking your answers out loud. Questions are read aloud, transcribed via live browser dictation or AI audio transcription, and analyzed for pacing (WPM), filler words, tone, and technical depth.
          </p>
          {error && <p className="text-sm text-red-500">{error}</p>}
          <button
            onClick={startNewVoiceSession}
            className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-brand-600 hover:bg-brand-700 text-white font-semibold text-sm shadow-md"
          >
            <Play className="w-4 h-4" /> Start Voice Interview
          </button>
        </div>
      </div>
    );
  }

  const questions = interview.questions || [];
  const displayedTranscript = [transcript, interimText].filter(Boolean).join(" ");
  const liveWordCount = displayedTranscript ? displayedTranscript.trim().split(/\s+/).length : 0;

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <AIReadinessBanner />

      <div className="flex flex-wrap items-center justify-between gap-3 bg-white dark:bg-slate-900 p-4 rounded-2xl border border-slate-200 dark:border-slate-800">
        <div>
          <span className="text-xs font-semibold uppercase text-brand-600">
            Voice Question {currentIdx + 1} of {questions.length}
          </span>
          <h1 className="text-lg font-bold">{interview.job_role}</h1>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => speakQuestion(currentQuestion?.question)}
            className="p-2 rounded-xl border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
            title="Replay question audio"
          >
            <RotateCcw className="w-4 h-4" />
          </button>
          <button
            onClick={() => setTtsEnabled(!ttsEnabled)}
            className="p-2 rounded-xl border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
            title="Toggle auto-read"
          >
            {ttsEnabled ? <Volume2 className="w-4 h-4" /> : <VolumeX className="w-4 h-4" />}
          </button>
          <button
            onClick={handleFinish}
            disabled={submitting || loading}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-sm font-semibold"
          >
            <Flag className="w-4 h-4" /> Finish &amp; Report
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
              onClick={() => {
                if (recording) stopRecognition();
                setCurrentIdx(idx);
              }}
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
        <div className="p-3 rounded-xl bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 text-amber-800 dark:text-amber-300 text-sm">
          {error}
        </div>
      )}

      {currentQuestion && (
        <div className="bg-white dark:bg-slate-900 rounded-2xl p-6 border border-slate-200 dark:border-slate-800 space-y-5">
          <div className="flex items-center justify-between text-xs">
            <span className="px-2.5 py-1 rounded-lg bg-indigo-50 dark:bg-indigo-950 text-indigo-700 dark:text-indigo-300 font-medium">
              {currentQuestion.category}
            </span>
            <span className="px-2.5 py-1 rounded-lg bg-slate-100 dark:bg-slate-800 text-slate-500 font-medium">
              {currentQuestion.difficulty}
            </span>
          </div>

          <h2 className="text-xl font-semibold">{currentQuestion.question}</h2>

          {/* Mic Controls */}
          <div className="flex flex-col items-center py-6 bg-slate-50 dark:bg-slate-800/50 rounded-2xl border border-dashed border-slate-300 dark:border-slate-700 space-y-3">
            <div className="flex items-center gap-4">
              <button
                type="button"
                onClick={toggleRecording}
                disabled={audioRecording || transcribing}
                className={`w-16 h-16 rounded-full flex items-center justify-center text-white shadow-lg transition-all disabled:opacity-50 ${
                  recording ? "bg-red-600 animate-pulse scale-105" : "bg-brand-600 hover:bg-brand-700"
                }`}
                title="Live browser speech dictation"
              >
                {recording ? <MicOff className="w-7 h-7" /> : <Mic className="w-7 h-7" />}
              </button>
              <button
                type="button"
                onClick={toggleAudioUploadRecording}
                disabled={recording || transcribing}
                className={`inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl text-xs font-semibold border transition-all disabled:opacity-50 ${
                  audioRecording
                    ? "bg-red-600 text-white border-red-600 animate-pulse"
                    : "bg-white dark:bg-slate-900 border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
                }`}
                title="Record audio and transcribe via AI (works in all browsers)"
              >
                <Radio className="w-4 h-4" />
                {transcribing
                  ? "Transcribing via AI..."
                  : audioRecording
                  ? `Stop AI Audio (${recordSeconds}s)`
                  : "Record for AI Transcription"}
              </button>
            </div>
            <p className="text-sm font-medium">
              {recording
                ? `Listening... ${recordSeconds}s · ${liveWordCount} words (Click mic to stop)`
                : audioRecording
                ? `Recording audio... ${recordSeconds}s (Click Stop to transcribe via AI)`
                : "Click mic for live dictation, or Record for AI Transcription"}
            </p>
          </div>

          <div>
            <div className="flex justify-between text-xs text-slate-500 mb-1.5">
              <span>Transcript (editable)</span>
              <span>{liveWordCount} words</span>
            </div>
            <textarea
              rows={4}
              value={displayedTranscript}
              onChange={(e) => {
                setTranscript(e.target.value);
                setInterimText("");
                baseTextRef.current = e.target.value;
              }}
              placeholder="Your spoken transcript will appear here in real time (or type manually)..."
              className="w-full p-3.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm outline-none focus:ring-2 focus:ring-brand-500"
            />
          </div>

          <div className="flex flex-wrap justify-between items-center gap-3">
            <button
              type="button"
              onClick={() => analyzeTranscriptSpeech(displayedTranscript, recordSeconds || 30)}
              disabled={!displayedTranscript.trim()}
              className="px-3.5 py-2 rounded-xl border border-slate-200 dark:border-slate-700 text-xs font-semibold hover:bg-slate-100 dark:hover:bg-slate-800 disabled:opacity-50"
            >
              Analyze Speech Delivery
            </button>
            <div className="flex flex-wrap gap-3">
              <button
                onClick={submitCurrentAnswer}
                disabled={!displayedTranscript.trim() || submitting}
                className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-brand-600 hover:bg-brand-700 disabled:opacity-50 text-white text-sm font-semibold"
              >
                <Send className="w-4 h-4" /> {submitting ? "Evaluating..." : "Submit & Evaluate"}
              </button>
              {currentIdx < questions.length - 1 ? (
                <button
                  onClick={handleNext}
                  disabled={submitting}
                  className="inline-flex items-center gap-1 px-4 py-2.5 rounded-xl bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-700 text-sm font-semibold"
                >
                  Save &amp; Next <ChevronRight className="w-4 h-4" />
                </button>
              ) : (
                <button
                  onClick={handleFinish}
                  disabled={submitting}
                  className="inline-flex items-center gap-1 px-4 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-sm font-semibold"
                >
                  Finish &amp; View Report <ChevronRight className="w-4 h-4" />
                </button>
              )}
            </div>
          </div>
        </div>
      )}

      {speechMetrics && (
        <div className="bg-white dark:bg-slate-900 rounded-2xl p-5 border border-slate-200 dark:border-slate-800 space-y-4">
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 text-center">
            <div>
              <div className="text-xs text-slate-500">Speaking Pace</div>
              <div className="text-lg font-bold">{speechMetrics.wpm} WPM</div>
            </div>
            <div>
              <div className="text-xs text-slate-500">Filler Words</div>
              <div className="text-lg font-bold">{speechMetrics.total_fillers}</div>
            </div>
            <div>
              <div className="text-xs text-slate-500">Clarity</div>
              <div className="text-lg font-bold">{speechMetrics.clarity_score}/10</div>
            </div>
            <div>
              <div className="text-xs text-slate-500">Tone</div>
              <div className="text-sm font-bold">{speechMetrics.tone_assessment || "Clear"}</div>
            </div>
          </div>
          <p className="text-xs text-slate-600 dark:text-slate-300">{speechMetrics.pacing_feedback}</p>
          {speechMetrics.delivery_tips?.length > 0 && (
            <ul className="list-disc pl-4 text-xs text-slate-600 dark:text-slate-300 space-y-1">
              {speechMetrics.delivery_tips.map((tip, i) => (
                <li key={i}>{tip}</li>
              ))}
            </ul>
          )}
        </div>
      )}

      {evaluation && (
        <div className="bg-white dark:bg-slate-900 rounded-2xl p-5 border border-brand-200 dark:border-brand-900 space-y-3">
          <div className="flex justify-between font-bold">
            <span className="flex items-center gap-1.5">
              <Sparkles className="w-4 h-4 text-brand-500" /> AI Answer Score
            </span>
            <span className="text-brand-600">{evaluation.score}/10</span>
          </div>
          <p className="text-sm text-slate-600 dark:text-slate-300">{evaluation.improvement_tip}</p>
          {evaluation.strengths?.length > 0 && (
            <p className="text-xs text-emerald-700 dark:text-emerald-400">
              <strong>Strengths:</strong> {evaluation.strengths.join("; ")}
            </p>
          )}
          {evaluation.ideal_answer && (
            <p className="text-xs text-slate-500 dark:text-slate-400">
              <strong>Ideal Framing:</strong> {evaluation.ideal_answer}
            </p>
          )}
        </div>
      )}
    </div>
  );
}
