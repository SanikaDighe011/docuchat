import { useCallback, useEffect, useState } from "react";
import { apiRequest } from "./api";

export function useDocuments() {
  const [docs, setDocs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    try {
      setDocs(await apiRequest("/api/documents"));
      setError("");
    } catch (e) {
      setError(e.message);
    }
    setLoading(false);
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const busy = docs.some((d) => d.status === "uploaded" || d.status === "processing");

  useEffect(() => {
    if (!busy) return;
    const timer = setInterval(refresh, 2000);
    return () => clearInterval(timer);
  }, [busy, refresh]);

  return { docs, loading, error, refresh, busy };
}