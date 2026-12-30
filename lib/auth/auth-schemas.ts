export interface ValidationResult {
  isValid: boolean;
  errors: Record<string, string>;
}

/** Same minimum as the backend, which also rejects common passwords. */
export const PASSWORD_MIN_LENGTH = 12;

export const EMAIL_REGEX = /^[a-zA-Z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?(?:\.[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)+$/;

export function validateEmail(email: string): string | null {
  const normalized = email.trim();
  if (!normalized) {
    return "Email address is required.";
  }
  if (!EMAIL_REGEX.test(normalized)) {
    return "Please enter a valid email address (e.g., name@company.com).";
  }
  return null;
}

export function validatePassword(password: string, isSignUp: boolean = false): string | null {
  if (!password) {
    return "Password is required.";
  }
  if (isSignUp) {
    if (password.length < PASSWORD_MIN_LENGTH) {
      return `Password must be at least ${PASSWORD_MIN_LENGTH} characters.`;
    }
  }
  return null;
}

export function validateFullName(name: string): string | null {
  const trimmed = name.trim();
  if (!trimmed) {
    return "Full name is required.";
  }
  if (trimmed.length < 2) {
    return "Full name must be at least 2 characters.";
  }
  return null;
}

/** A rough guide from length and variety. Length counts most; no character type is required. */
export function calculatePasswordStrength(password: string): {
  score: number; // 0 to 4
  label: "Too short" | "Weak" | "Fair" | "Good" | "Strong";
} {
  if (password.length < PASSWORD_MIN_LENGTH) return { score: 0, label: "Too short" };
  const kinds = [/[a-z]/, /[A-Z]/, /\d/, /[^a-zA-Z0-9]/].filter((kind) => kind.test(password)).length;
  let score = 1;
  if (password.length >= 16) score += 1;
  if (password.length >= 20) score += 1;
  if (kinds >= 3) score += 1;
  if (new Set(password).size < 6) score = 1;
  return { score, label: (["Too short", "Weak", "Fair", "Good", "Strong"] as const)[score] };
}
