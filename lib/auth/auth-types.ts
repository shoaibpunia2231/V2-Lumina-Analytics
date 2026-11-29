export type UserRole = "OWNER" | "ADMIN" | "MEMBER" | "VIEWER";

export interface UserProfile {
  id: string;
  email: string;
  fullName: string;
  role: UserRole;
  workspaceId: string;
  workspaceName: string;
  createdAt: string;
}

export interface SignInCredentials {
  email: string;
  password: string;
  rememberMe?: boolean;
}

export interface SignUpPayload {
  fullName: string;
  email: string;
  password: string;
  confirmPassword: string;
  agreedToTerms: boolean;
  selectedPlan?: "starter" | "professional" | "enterprise";
}

export interface ForgotPasswordPayload {
  email: string;
}

export interface AuthResponse<T = unknown> {
  success: boolean;
  message?: string;
  data?: T;
  error?: {
    code: string;
    message: string;
    details?: Record<string, string[]>;
  };
}

export interface AuthSession {
  user: UserProfile;
  expiresAt: string;
}
