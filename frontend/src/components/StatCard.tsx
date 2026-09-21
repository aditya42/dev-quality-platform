type Props = { label: string; value: string | number; hint: string };

export function StatCard({ label, value, hint }: Props) {
  return (
    <article className="stat-card">
      <span className="eyebrow">{label}</span>
      <strong>{value}</strong>
      <small>{hint}</small>
    </article>
  );
}
