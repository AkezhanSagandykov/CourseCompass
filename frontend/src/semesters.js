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

// Moderation rules from the backend: { reviews_require_approval, reports_to_hide }
export function useSiteInfo() {
  const [info, setInfo] = useState({ reviews_require_approval: true, reports_to_hide: 3 });
  useEffect(() => {
    api("/site-info/").then(setInfo).catch(() => {});
  }, []);
  return info;
}
