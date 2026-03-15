/**
 * API Configuration for the LLM Evaluation Framework.
 * Centralizes the base URL to avoid hardcoding across components.
 */

// Default to localhost:8000 for local development.
// This can be overridden by environment variables in production.
const BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

export const API_ENDPOINTS = {
  STATS: `${BASE_URL}/api/stats`,
  CONTEXTS: `${BASE_URL}/api/contexts`,
  QUESTIONS: (contextId: number) => `${BASE_URL}/api/questions/${contextId}`,
  ANSWERS: (questionId: string) => `${BASE_URL}/api/answers/${questionId}`,
  EVALUATE_MANUAL: `${BASE_URL}/api/evaluate/manual`,
};

export default BASE_URL;
