import { CRITERIA } from "../criteria.js";

// Average rating, how many students gave 5, 4, 3, 2 and 1, and the average of each criterion.
export default function RatingSummary({ item, emptyText }) {
  const { average_rating: average, review_count: count, rating_distribution: distribution } = item;
  const averages = item.criteria_averages ?? {};
  const rated = CRITERIA.filter(({ key }) => averages[key] != null);

  if (!count) {
    return (
      <section className="scorecard scorecard-empty">
        <p>{emptyText}</p>
      </section>
    );
  }

  return (
    <section className="scorecard" aria-label="Rating summary">
      <div className="overall">
        <span className="overall-number">{average.toFixed(1)}</span>
        <span className="overall-caption">
          out of 5, from {count} {count === 1 ? "review" : "reviews"}
        </span>
      </div>
      <dl className="bars">
        {[5, 4, 3, 2, 1].map((stars) => {
          const votes = distribution[String(stars)] ?? 0;
          return (
            <div className="bar-row bar-row-compact" key={stars}>
              <dt>{stars} out of 5</dt>
              <dd>
                <span className="bar-track">
                  <span className="bar-fill" style={{ width: `${(votes / count) * 100}%` }} />
                </span>
                <span className="bar-value">{votes}</span>
              </dd>
            </div>
          );
        })}
      </dl>
      {rated.length > 0 && (
        <dl className="bars criteria-bars" aria-label="Average by criterion">
          {rated.map(({ key, label, hint }) => (
            <div className="bar-row" key={key}>
              <dt>
                {label}
                <small>{hint}</small>
              </dt>
              <dd>
                <span className="bar-track">
                  <span className="bar-fill" style={{ width: `${(averages[key] / 5) * 100}%` }} />
                </span>
                <span className="bar-value">{averages[key].toFixed(1)}</span>
              </dd>
            </div>
          ))}
        </dl>
      )}
    </section>
  );
}
