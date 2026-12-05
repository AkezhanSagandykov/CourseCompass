import { useEffect, useState } from "react";
import { api } from "../api.js";
import ReviewList from "./ReviewList.jsx";

// Approved reviews of a professor or a course: 20 at a time, with a semester filter.
export default function ReviewSection({ endpoint, show, semesters, version = 0 }) {
  const [semester, setSemester] = useState("");
  const [ordering, setOrdering] = useState("helpful");
  const [reviews, setReviews] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  function load(pageNumber) {
    const params = new URLSearchParams({ page: pageNumber, ordering });
    if (semester) params.set("semester", semester);
    return api(`${endpoint}?${params}`);
  }

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    load(1)
      .then((data) => {
        if (cancelled) return;
        setReviews(data.results);
        setTotal(data.count);
        setPage(1);
        setError("");
      })
      .catch((apiError) => !cancelled && setError(apiError.message))
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
    };
  }, [endpoint, semester, ordering, version]);

  function showMore() {
    setLoading(true);
    load(page + 1)
      .then((data) => {
        setReviews((current) => [...current, ...data.results]);
        setPage(page + 1);
      })
      .catch((apiError) => setError(apiError.message))
      .finally(() => setLoading(false));
  }

  // Nothing to show yet and no filter chosen: the scorecard above already says there are no reviews
  if (!semester && total === 0 && !error) return null;

  return (
    <section className="detail-reviews">
      <div className="section-head">
        <h2>What students say</h2>
        <div className="section-filters">
          <select value={semester} onChange={(event) => setSemester(event.target.value)} aria-label="Semester">
            <option value="">All semesters</option>
            {semesters.map((value) => (
              <option key={value} value={value}>{value}</option>
            ))}
          </select>
          <select value={ordering} onChange={(event) => setOrdering(event.target.value)} aria-label="Order of reviews">
            <option value="helpful">Most helpful first</option>
            <option value="newest">Newest first</option>
          </select>
        </div>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {!loading && total === 0 && semester && <p className="notice">No reviews from {semester}.</p>}
      <ReviewList reviews={reviews} show={show} />
      {reviews.length < total && (
        <div className="show-more">
          <button type="button" className="button-secondary" onClick={showMore} disabled={loading}>
            {loading ? "Loading…" : "Show more reviews"}
          </button>
          <span className="notice">Showing {reviews.length} of {total}</span>
        </div>
      )}
    </section>
  );
}
