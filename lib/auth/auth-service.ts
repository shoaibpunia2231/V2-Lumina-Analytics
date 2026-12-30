import {
  SignInCredentials,
  SignUpPayload,
  ForgotPasswordPayload,
  AuthResponse,
  AuthSession,
} from "./auth-types";
import { getApiBaseUrl } from "@/lib/config/env";

/**
 * Lumina Analytics Authentication Service
 * Communicates with FastAPI /api/v1/auth endpoints using credentials and HttpOnly cookies.
 */
interface ErrorBody {
  detail?: unknown;
  message?: unknown;
  errors?: { msg?: string }[];
}

function extractErrorMessage(errorData: ErrorBody | null, fallback: string): string {
  if (!errorData) return fallback;
  if (Array.isArray(errorData.errors) && errorData.errors.length > 0) {
    const messages = errorData.errors
      .map((item) => String(item?.msg || "").replace(/^Value error, /, ""))
      .filter(Boolean);
    if (messages.length > 0) return messages.join(" ");
  }
  if (typeof errorData.detail === "string") return errorData.detail;
  if (Array.isArray(errorData.detail)) {
    const msgs = errorData.detail
      .map((item: { msg?: unknown }) => (typeof item?.msg === "string" ? item.msg : JSON.stringify(item)))
      .filter(Boolean);
    if (msgs.length > 0) return msgs.join(" ");
  }
  if (typeof errorData.message === "string") return errorData.message;
  return fallback;
}

function csrfHeader(): Record<string, string> {
  const match = document.cookie.match(/(?:^|;\s*)lumina_csrf=([^;]+)/);
  return match ? { "X-CSRF-Token": decodeURIComponent(match[1]) } : {};
}

const UNREACHABLE = "The server cannot be reached right now. Please try again in a moment.";

/** The API answers errors with JSON; a 5xx without it comes from the proxy in front of a stopped API. */
const isProxyFailure = (response: Response) =>
  response.status >= 500 && !response.headers.get("content-type")?.includes("json");

class AuthService {
  private get baseUrl(): string {
    return getApiBaseUrl();
  }

  /**
   * Authenticate existing user with email and password
   */
  async signIn(credentials: SignInCredentials): Promise<AuthResponse<AuthSession>> {
    const normalizedEmail = credentials.email.trim().toLowerCase();
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 15000);

    try {
      const response = await fetch(`${this.baseUrl}/api/v1/auth/login`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Accept: "application/json",
        },
        credentials: "include",
        signal: controller.signal,
        body: JSON.stringify({
          email: normalizedEmail,
          password: credentials.password,
          remember_me: credentials.rememberMe ?? false,
        }),
      });
      clearTimeout(timer);

      if (!response.ok) {
        const errorData = await response.json().catch(() => null);
        if (response.status === 401 || response.status === 403) {
          return {
            success: false,
            error: {
              code: "INVALID_CREDENTIALS",
              message: extractErrorMessage(
                errorData,
                "Invalid email or password. Please verify your credentials."
              ),
            },
          };
        }

        if (response.status === 404 || isProxyFailure(response)) {
          return {
            success: false,
            error: {
              code: "ENDPOINT_NOT_FOUND",
              message: UNREACHABLE,
            },
          };
        }

        return {
          success: false,
          error: {
            code: "AUTH_ERROR",
            message: extractErrorMessage(
              errorData,
              `Authentication failed (HTTP ${response.status}). Please try again.`
            ),
          },
        };
      }

      const data = await response.json();
      return {
        success: true,
        data,
      };
    } catch (networkError: unknown) {
      clearTimeout(timer);
      const isTimeout = networkError instanceof Error && networkError.name === "AbortError";
      return {
        success: false,
        error: {
          code: "BACKEND_UNAVAILABLE",
          message: isTimeout
            ? "The server took too long to answer. Please try again."
            : UNREACHABLE,
        },
      };
    }
  }

  /**
   * Register a new user and provision personal workspace
   */
  async signUp(payload: SignUpPayload): Promise<AuthResponse<{ userId: string; emailVerificationRequired: boolean }>> {
    const normalizedEmail = payload.email.trim().toLowerCase();
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 15000);

    try {
      const response = await fetch(`${this.baseUrl}/api/v1/auth/register`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Accept: "application/json",
        },
        credentials: "include",
        signal: controller.signal,
        body: JSON.stringify({
          full_name: payload.fullName.trim(),
          email: normalizedEmail,
          password: payload.password,
          plan: payload.selectedPlan || "starter",
          agreed_to_terms: payload.agreedToTerms,
        }),
      });
      clearTimeout(timer);

      if (!response.ok) {
        const errorData = await response.json().catch(() => null);
        if (response.status === 409) {
          return {
            success: false,
            error: {
              code: "EMAIL_EXISTS",
              message: "An account with this email address already exists. Sign in, or reset your password.",
            },
          };
        }

        if (response.status === 404 || isProxyFailure(response)) {
          return {
            success: false,
            error: {
              code: "ENDPOINT_NOT_FOUND",
              message: UNREACHABLE,
            },
          };
        }

        return {
          success: false,
          error: {
            code: "REGISTRATION_FAILED",
            message: extractErrorMessage(
              errorData,
              `Unable to complete registration (HTTP ${response.status}). Please try again.`
            ),
          },
        };
      }

      const data = await response.json();
      return {
        success: true,
        data: {
          userId: data.id || data.user_id,
          emailVerificationRequired: Boolean(data.email_verification_required),
        },
      };
    } catch {
      return {
        success: false,
        error: {
          code: "BACKEND_UNAVAILABLE",
          message: UNREACHABLE,
        },
      };
    }
  }

  private async post<T>(path: string, body: unknown): Promise<AuthResponse<T>> {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 15000);
    try {
      const response = await fetch(`${this.baseUrl}/api/v1/auth/${path}`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json", ...csrfHeader() },
        credentials: "include",
        signal: controller.signal,
        body: JSON.stringify(body),
      });
      const data = await response.json().catch(() => null);
      if (!response.ok) {
        return {
          success: false,
          error: { code: "REQUEST_FAILED", message: extractErrorMessage(data, "The request could not be processed. Please try again.") },
        };
      }
      return { success: true, message: data?.message, data };
    } catch {
      return { success: false, error: { code: "BACKEND_UNAVAILABLE", message: UNREACHABLE } };
    } finally {
      clearTimeout(timer);
    }
  }

  /** The answer is the same whether or not the address has an account. */
  async forgotPassword(payload: ForgotPasswordPayload): Promise<AuthResponse<{ email_delivery_enabled: boolean }>> {
    return this.post("forgot-password", { email: payload.email.trim().toLowerCase() });
  }

  async resetPassword(token: string, password: string): Promise<AuthResponse<{ message: string }>> {
    return this.post("reset-password", { token, password });
  }
}

export const authService = new AuthService();
