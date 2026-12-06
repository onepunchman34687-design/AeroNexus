// The API returns naive ISO strings, e.g. "2025-08-15T10:45:00".
// Slicing keeps the stored wall-clock time instead of shifting it into the
// browser's timezone, which would misrepresent the simulated schedule.

export function formatTime(iso) {
  if (!iso) return "—";
  return iso.slice(11, 16) || "—";
}

export function formatDate(iso) {
  return iso ? iso.slice(0, 10) : "—";
}

export function formatDateTime(iso) {
  if (!iso) return "—";
  const time = iso.slice(11, 16);
  return time ? `${iso.slice(0, 10)} ${time}` : iso.slice(0, 10);
}
