export default function Skeleton({ rows = 3, height = 16 }) {
  return (
    <div className="skeleton-group" aria-hidden="true">
      {Array.from({ length: rows }).map((_, i) => (
        <div
          key={i}
          className="skeleton"
          style={{ height, width: `${92 - (i % 3) * 14}%` }}
        />
      ))}
    </div>
  );
}