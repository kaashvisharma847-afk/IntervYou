// src/App.jsx
import React from "react";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { AIStatusProvider } from "./context/AIStatusContext";
import { ThemeProvider } from "./context/ThemeContext";
import MainLayout from "./layouts/MainLayout";
import LoginPage from "./pages/Login";
import RegisterPage from "./pages/Register";
import DashboardPage from "./pages/Dashboard";
import ResumePage from "./pages/Resume";
import InterviewConfigPage from "./pages/InterviewConfig";
import InterviewPage from "./pages/Interview";
import VoiceInterviewPage from "./pages/VoiceInterview";
import HRInterviewPage from "./pages/HRInterview";
import QuizPage from "./pages/Quiz";
import ResultsPage from "./pages/Results";
import HistoryPage from "./pages/History";
import ProgressPage from "./pages/Progress";
import ProfilePage from "./pages/Profile";
import SettingsPage from "./pages/Settings";
import LoadingSpinner from "./components/LoadingSpinner";

// Simple protected route wrapper
const ProtectedRoute = ({ children }) => {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50 dark:bg-slate-950">
        <LoadingSpinner />
      </div>
    );
  }
  return user ? children : <Navigate to="/login" replace />;
};

export default function App() {
  return (
    <AuthProvider>
      <AIStatusProvider>
        <ThemeProvider>
          <BrowserRouter>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />
            <Route
              path="/*"
              element={
                <ProtectedRoute>
                  <MainLayout />
                </ProtectedRoute>
              }
            >
              <Route index element={<DashboardPage />} />
              <Route path="dashboard" element={<DashboardPage />} />
              <Route path="resume" element={<ResumePage />} />
              <Route path="interview" element={<InterviewConfigPage />} />
              <Route path="interview/start/:id" element={<InterviewPage />} />
              <Route path="voice-interview" element={<VoiceInterviewPage />} />
              <Route path="hr-interview" element={<HRInterviewPage />} />
              <Route path="quiz" element={<QuizPage />} />
              <Route path="results/:id" element={<ResultsPage />} />
              <Route path="history" element={<HistoryPage />} />
              <Route path="progress" element={<ProgressPage />} />
              <Route path="profile" element={<ProfilePage />} />
              <Route path="settings" element={<SettingsPage />} />
            </Route>
          </Routes>
        </BrowserRouter>
        </ThemeProvider>
      </AIStatusProvider>
    </AuthProvider>
  );
}
