// Only KBTU addresses can sign up and log in. The backend checks this too;
// this check just gives a clear message before the request is sent.
export const KBTU_DOMAIN = (import.meta.env.VITE_ALLOWED_EMAIL_DOMAIN || "kbtu.kz").toLowerCase();

export function normalizeEmail(value) {
  return value.trim().toLowerCase();
}

export function isKbtuEmail(value) {
  const parts = normalizeEmail(value).split("@");
  return parts.length === 2 && parts[0].length > 0 && parts[1] === KBTU_DOMAIN;
}
