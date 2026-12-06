import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api.js";
import ScoreCell from "../components/ScoreCell.jsx";
import { useSemesters } from "../semesters.js";

const MODES = {
  professors: { label: "Professors", placeholder: "Professor name", empty: "No professor with that name. Try part of the surname." },
  courses: { label: "Courses", placeholder: "Course code or title", empty: "No course with that code or title." },
};

// "SITE" or "SITE, BS"; a course that every school takes (History of Kazakhstan, English) shows "10 schools"
function schoolCodes(codes) {
  return codes.length > 3 ? `${codes.length} schools` : codes.join(", ");
}

export default function SearchPage() {
  // ?type=courses keeps the chosen tab when the student comes back from a course page
  const [searchParams, setSearchParams] = useSearchParams();
  const mode = searchParams.get("type") === "courses" ? "courses" : "professors";

  const [query, setQuery] = useState("");
  const [faculty, setFaculty] = useState("");
  const [semester, setSemester] = useState("");
  const semesters = useSemesters();
  const [ordering, setOrdering] = useState("name");
  const [faculties, setFaculties] = useState([]);
  const schoolNames = Object.fromEntries(faculties.map((school) => [school.code, school.name]));
  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api("/professors/faculties/").then(setFaculties).catch(() => setFaculties([]));
  }, []);

  function switchMode(next) {
    setItems([]);
    setSearchParams(next === "courses" ? { type: "courses" } : {});
  }

  function searchParamsFor(pageNumber) {
    const params = new URLSearchParams({ ordering });
    if (query.trim()) params.set("search", query.trim());
    if (semester) params.set("semester", semester);
    if (mode === "professors") {
      params.set("page", pageNumber);
      if (faculty) params.set("faculty", faculty);
    } else if (faculty) {
      params.set("school", faculty);
    }
    return params;
  }

  // Search waits 300 ms after the last keystroke, so we do not call the API on every letter
  useEffect(() => {
    let cancelled = false; // an older answer must not overwrite a newer search
    setLoading(true);
    const timer = setTimeout(() => {
      api(`/${mode}/?${searchParamsFor(1)}`)
        .then((data) => {
          if (cancelled) return;
          // Professors come in pages of 20; courses come as one list
          const results = Array.isArray(data) ? data : data.results;
          setItems(results);
          setTotal(Array.isArray(data) ? data.length : data.count);
          setPage(1);
          setError("");
        })
        .catch((apiError) => !cancelled && setError(apiError.message))
        .finally(() => !cancelled && setLoading(false));
    }, 300);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [mode, query, faculty, semester, ordering]);

  // "Show more" adds the next page of professors to the list
  function showMore() {
    setLoadingMore(true);
    api(`/professors/?${searchParamsFor(page + 1)}`)
      .then((data) => {
        setItems((current) => [...current, ...data.results]);
        setTotal(data.count);
        setPage(page + 1);
      })
      .catch((apiError) => setError(apiError.message))
      .finally(() => setLoadingMore(false));
  }

  return (
    <>
      <section className="hero">
        <h1>Who will teach your next course?</h1>
        <p>Ratings and comments from KBTU students who already studied with them.</p>
        <div className="tabs" role="tablist" aria-label="What to search">
          {Object.entries(MODES).map(([key, { label }]) => (
            <button
              key={key}
              type="button"
              role="tab"
              aria-selected={mode === key}
              className={mode === key ? "tab selected" : "tab"}
              onClick={() => switchMode(key)}
            >
              {label}
            </button>
          ))}
        </div>
        <input
          type="search"
          className="search-input"
          placeholder={MODES[mode].placeholder}
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          aria-label={`Search ${MODES[mode].label.toLowerCase()}`}
        />
      </section>

      <div className="toolbar">
        <select value={faculty} onChange={(event) => setFaculty(event.target.value)} aria-label="School">
          <option value="">All schools</option>
          {faculties.map((school) => (
            <option key={school.code} value={school.code}>{school.name}</option>
          ))}
        </select>
        <select value={semester} onChange={(event) => setSemester(event.target.value)} aria-label="Semester">
          <option value="">Any semester</option>
          {semesters.map((value) => (
            <option key={value} value={value}>Rated for {value}</option>
          ))}
        </select>
        <select value={ordering} onChange={(event) => setOrdering(event.target.value)} aria-label="Sort by">
          <option value="name">{mode === "courses" ? "Sort by code" : "Sort by name"}</option>
          <option value="rating">Highest rating first</option>
          <option value="reviews">Most reviews first</option>
        </select>
      </div>

      {error && <p className="error" role="alert">{error}</p>}
      {!error && !loading && items.length === 0 && (
        <p className="notice">
          {semester
            ? `Nothing was rated for ${semester} yet.`
            : faculty && !query.trim()
              ? `No ${MODES[mode].label.toLowerCase()} of ${schoolNames[faculty] || faculty} in the list yet.`
              : MODES[mode].empty}
        </p>
      )}

      <ul className={`results${loading ? " is-loading" : ""}`}>
        {mode === "professors"
          ? items.map((professor) => (
              <li key={professor.id}>
                <Link to={`/professors/${professor.id}`} className="result">
                  <span className="result-main">
                    <span className="result-title">{professor.full_name}</span>
                    <span className="result-meta" title={professor.faculty_name}>{professor.faculty}</span>
                  </span>
                  <ScoreCell score={professor.average_rating} count={professor.review_count} />
                </Link>
              </li>
            ))
          : items.map((course) => (
              <li key={course.id}>
                <Link to={`/courses/${course.id}`} className="result">
                  <span className="result-main">
                    <span className="result-code">{course.code}</span>
                    <span className="result-title">{course.title}</span>
                    <span className="result-meta" title={course.schools.map((code) => schoolNames[code] || code).join(", ")}>
                      {schoolCodes(course.schools)}
                    </span>
                  </span>
                  <ScoreCell score={course.average_rating} count={course.review_count} />
                </Link>
              </li>
            ))}
      </ul>

      {mode === "professors" && !loading && items.length > 0 && items.length < total && (
        <div className="show-more">
          <button type="button" className="button-secondary" onClick={showMore} disabled={loadingMore}>
            {loadingMore ? "Loading…" : "Show more"}
          </button>
          <span className="notice">Showing {items.length} of {total}</span>
        </div>
      )}
    </>
  );
}
