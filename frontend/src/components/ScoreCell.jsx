// Average rating with the number of reviews, or "No reviews".
export default function ScoreCell({ score, count }) {
  if (!count) return <span className="score score-none">No reviews</span>;
  return (
    <span className="score">
      <strong>{score.toFixed(1)}</strong>
      <small>{count} {count === 1 ? "review" : "reviews"}</small>
    </span>
  );
}
