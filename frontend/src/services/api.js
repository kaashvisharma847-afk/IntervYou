import axios from "axios";
import { auth } from "../firebase";

const rawBaseUrl = (
  import.meta.env.VITE_API_BASE_URL ||
  import.meta.env.VITE_API_URL ||
  ""
).trim();

const normalizedBaseUrl = rawBaseUrl
  ? (rawBaseUrl.startsWith("http://") || rawBaseUrl.startsWith("https://")
      ? rawBaseUrl
      : `https://${rawBaseUrl}`
    ).replace(/\/+$/, "")
  : "";

const api = axios.create({
  baseURL: `${normalizedBaseUrl}/api`,
  timeout: 90000,
});

api.interceptors.request.use(async (config) => {
  let token = null;
  if (auth?.currentUser) {
    try {
      token = await auth.currentUser.getIdToken();
      localStorage.setItem("token", token);
    } catch {
      token = localStorage.getItem("token");
    }
  } else {
    token = localStorage.getItem("token");
  }

  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;
    if (
      error.response?.status === 401 &&
      !originalRequest?._retry &&
      auth?.currentUser
    ) {
      originalRequest._retry = true;
      try {
        const freshToken = await auth.currentUser.getIdToken(true);
        localStorage.setItem("token", freshToken);
        originalRequest.headers.Authorization = `Bearer ${freshToken}`;
        return api(originalRequest);
      } catch {
        // Fall through to error formatting
      }
    }

    let message = "Something went wrong. Please try again later.";
    if (error.response) {
      const status = error.response.status;
      const detail = error.response.data?.detail;
      if (typeof detail === "string" && detail) {
        message = detail;
      } else {
        switch (status) {
          case 400:
            message = "Bad request. Please check your input.";
            break;
          case 401:
            message = "Session expired or unauthorized. Please sign in again.";
            break;
          case 403:
            message = "Forbidden. You don't have permission.";
            break;
          case 404:
            message = "Resource not found.";
            break;
          case 422:
            message = "Validation error. Please check the form fields.";
            break;
          case 429:
            message = "Too many requests. Please wait a moment.";
            break;
          case 500:
            message = "Server error. Please try again later.";
            break;
          case 502:
          case 503:
          case 504:
            message = "AI service unavailable or timed out. Check your AI key in Settings.";
            break;
          default:
            break;
        }
      }
    } else if (error.request) {
      message = "Network error. Please ensure the backend server is running.";
    }
    return Promise.reject({ ...error, friendlyMessage: message });
  }
);

export default api;
