import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api.js";

function ScoreCell({ score, count }) {
  if (!count) return <span className="score score-none">No reviews</span>;
  return (
    <span className="score">
      <strong>{score.toFixed(1)}</strong>
      <small>{count} {count === 1 ? "review" : "reviews"}</small>
    </span>
  );
}

export default function SearchPage() {
  const [query, setQuery] = useState("");
  const [faculty, setFaculty] = useState("");
  const [ordering, setOrdering] = useState("name");
  const [faculties, setFaculties] = useState([]);
  const [professors, setProfessors] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api("/professors/faculties/").then(setFaculties).catch(() => setFaculties([]));
  }, []);

  function searchParams(pageNumber) {
    const params = new URLSearchParams({ ordering, page: pageNumber });
    if (query.trim()) params.set("search", query.trim());
    if (faculty) params.set("faculty", faculty);
    return params;
  }

  // Search waits 300 ms after the last keystroke, so we do not call the API on every letter
  useEffect(() => {
    setLoading(true);
    const timer = setTimeout(() => {
      api(`/professors/?${searchParams(1)}`)
        .then((data) => {
          setProfessors(data.results);
          setTotal(data.count);
          setPage(1);
          setError("");
        })
        .catch((apiError) => setError(apiError.message))
        .finally(() => setLoading(false));
    }, 300);
    return () => clearTimeout(timer);
  }, [query, faculty, ordering]);

  // The API returns 20 professors per page; "Show more" adds the next page to the list
  function showMore() {
    setLoadingMore(true);
    api(`/professors/?${searchParams(page + 1)}`)
      .then((data) => {
        setProfessors((current) => [...current, ...data.results]);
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
        <input
          type="search"
          className="search-input"
          placeholder="Professor name"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          aria-label="Search professors"
        />
      </section>

      <div className="toolbar">
        <select value={faculty} onChange={(event) => setFaculty(event.target.value)} aria-label="School">
          <option value="">All schools</option>
          {faculties.map((school) => (
            <option key={school.code} value={school.code}>{school.name}</option>
          ))}
        </select>
        <select value={ordering} onChange={(event) => setOrdering(event.target.value)} aria-label="Sort by">
          <option value="name">Sort by name</option>
          <option value="rating">Highest rating first</option>
          <option value="reviews">Most reviews first</option>
        </select>
      </div>

      {error && <p className="error" role="alert">{error}</p>}
      {!error && !loading && professors.length === 0 && (
        <p className="notice">No professor with that name. Try part of the surname.</p>
      )}

      <ul className={`results${loading ? " is-loading" : ""}`}>
        {professors.map((professor) => (
          <li key={professor.id}>
            <Link to={`/professors/${professor.id}`} className="result">
              <span className="result-main">
                <span className="result-title">{professor.full_name}</span>
                <span className="result-meta" title={professor.faculty_name}>{professor.faculty}</span>
              </span>
              <ScoreCell score={professor.average_rating} count={professor.review_count} />
            </Link>
          </li>
        ))}
      </ul>

      {!loading && professors.length > 0 && professors.length < total && (
        <div className="show-more">
          <button type="button" className="button-secondary" onClick={showMore} disabled={loadingMore}>
            {loadingMore ? "Loading…" : "Show more"}
          </button>
          <span className="notice">Showing {professors.length} of {total}</span>
        </div>
      )}
    </>
  );
}
