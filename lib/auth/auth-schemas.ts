export interface ValidationResult {
  isValid: boolean;
  errors: Record<string, string>;
}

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
    if (password.length < 8) {
      return "Password must be at least 8 characters.";
    }
    if (!/\d/.test(password)) {
      return "Password must contain at least one number.";
    }
    if (!/[a-zA-Z]/.test(password)) {
      return "Password must contain at least one letter.";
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

export function calculatePasswordStrength(password: string): {
  score: number; // 0 to 4
  label: "Too short" | "Weak" | "Fair" | "Good" | "Strong";
  checks: {
    length: boolean;
    hasNumber: boolean;
    hasMixedCase: boolean;
    hasSpecial: boolean;
  };
} {
  const checks = {
    length: password.length >= 8,
    hasNumber: /\d/.test(password),
    hasMixedCase: /[a-z]/.test(password) && /[A-Z]/.test(password),
    hasSpecial: /[^a-zA-Z0-9]/.test(password),
  };

  let score = 0;
  if (checks.length) score += 1;
  if (checks.hasNumber) score += 1;
  if (checks.hasMixedCase) score += 1;
  if (checks.hasSpecial) score += 1;

  const labels: Array<"Too short" | "Weak" | "Fair" | "Good" | "Strong"> = [
    "Too short",
    "Weak",
    "Fair",
    "Good",
    "Strong",
  ];

  return {
    score,
    label: labels[score] || "Weak",
    checks,
  };
}
