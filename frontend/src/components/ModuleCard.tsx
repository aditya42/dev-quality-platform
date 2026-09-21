type Props = {
  title: string;
  description: string;
  endpoint: string;
  state: string;
};

export function ModuleCard({ title, description, endpoint, state }: Props) {
  return (
    <article className="module-card">
      <div className="module-topline">
        <span>{title}</span>
        <span className="badge">{state}</span>
      </div>
      <p>{description}</p>
      <code>{endpoint}</code>
    </article>
  );
}
