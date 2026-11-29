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
function extractErrorMessage(errorData: any, fallback: string): string {
  if (!errorData) return fallback;
  if (typeof errorData.detail === "string") return errorData.detail;
  if (Array.isArray(errorData.detail)) {
    const msgs = errorData.detail
      .map((item: any) => (typeof item?.msg === "string" ? item.msg : JSON.stringify(item)))
      .filter(Boolean);
    if (msgs.length > 0) return msgs.join(" ");
  }
  if (typeof errorData.message === "string") return errorData.message;
  return fallback;
}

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

        if (response.status === 404) {
          return {
            success: false,
            error: {
              code: "ENDPOINT_NOT_FOUND",
              message: "Authentication endpoint (/api/v1/auth/login) could not be reached.",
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
            ? "Sign-in request timed out. Ensure the FastAPI backend is running on port 8000."
            : "Cannot connect to the Lumina API server. Ensure the FastAPI backend is running on port 8000.",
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
              message: "An account with this email address already exists.",
            },
          };
        }

        if (response.status === 404) {
          return {
            success: false,
            error: {
              code: "ENDPOINT_NOT_FOUND",
              message: "Registration endpoint (/api/v1/auth/register) could not be reached.",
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
    } catch (networkError: unknown) {
      return {
        success: false,
        error: {
          code: "BACKEND_UNAVAILABLE",
          message:
            "Cannot connect to the Lumina API server at " +
            this.baseUrl +
            ". Ensure the FastAPI backend is running.",
        },
      };
    }
  }

  /**
   * Request password recovery link
   */
  async forgotPassword(payload: ForgotPasswordPayload): Promise<AuthResponse<void>> {
    const normalizedEmail = payload.email.trim().toLowerCase();

    try {
      const response = await fetch(`${this.baseUrl}/api/v1/auth/forgot-password`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Accept: "application/json",
        },
        body: JSON.stringify({
          email: normalizedEmail,
        }),
      });

      if (!response.ok) {
        if (response.status === 404) {
          return {
            success: false,
            error: {
              code: "ENDPOINT_NOT_FOUND",
              message:
                "Password recovery endpoint (/api/v1/auth/forgot-password) is pending deployment in Phase 2.",
            },
          };
        }
        return {
          success: false,
          error: {
            code: "REQUEST_FAILED",
            message: "Unable to process password reset request at this time.",
          },
        };
      }

      return {
        success: true,
        message: "If an account exists for this email, password reset instructions have been sent.",
      };
    } catch (networkError: unknown) {
      return {
        success: false,
        error: {
          code: "BACKEND_UNAVAILABLE",
          message:
            "Cannot connect to the Lumina API server at " +
            this.baseUrl +
            ". Ensure the FastAPI backend is running.",
        },
      };
    }
  }
}

export const authService = new AuthService();
