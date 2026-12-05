import { useEffect, useState } from "react";
import { api } from "./api.js";

// Semesters a review can name, the current one first: ["Fall 2026", "Summer 2026", ...]
export function useSemesters() {
  const [semesters, setSemesters] = useState([]);
  useEffect(() => {
    api("/semesters/").then(setSemesters).catch(() => setSemesters([]));
  }, []);
  return semesters;
}
