import type { UserRole, Weekday } from "@/types/api";

// Must match AUTH_COOKIE_NAME in the backend settings.
export const AUTH_COOKIE = "tn_access_token";

export const ROLE_HOME: Record<UserRole, string> = {
  student: "/student",
  teacher: "/teacher",
  admin: "/admin",
};

export const WEEKDAYS: { value: Weekday; label: string }[] = [
  { value: "mon", label: "Mon" },
  { value: "tue", label: "Tue" },
  { value: "wed", label: "Wed" },
  { value: "thu", label: "Thu" },
  { value: "fri", label: "Fri" },
  { value: "sat", label: "Sat" },
  { value: "sun", label: "Sun" },
];

export const MODE_LABEL: Record<string, string> = {
  online: "Online",
  offline: "Home tuition",
  both: "Online or home",
};
