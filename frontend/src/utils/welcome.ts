export function dayPart(hour: number) {
  if (hour < 12) return "morning";
  if (hour < 17) return "afternoon";
  return "evening";
}

// The account API currently returns a handle rather than a separate first name.
export function welcomeName(username: string) {
  const first = username.trim().split(/[._\s@-]/)[0].replace(/^(\p{L}{3,})\d+$/u, "$1");
  if (!first || /^(admin|ipc|sys|system|test|user|student|recruiter|alumni|nexus)$/i.test(first)
      || !/^\p{L}[\p{L}\p{M}']{1,23}$/u.test(first)) return "";
  return first.charAt(0).toLocaleUpperCase() + first.slice(1);
}
