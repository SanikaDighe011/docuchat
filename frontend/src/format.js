export function fmtSize(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

export function fmtDate(iso) {
  const hasZone = /(Z|[+-]\d\d:\d\d)$/.test(iso);
  const d = new Date(hasZone ? iso : iso + "Z");
  return d.toLocaleString([], { dateStyle: "medium", timeStyle: "short" });
}