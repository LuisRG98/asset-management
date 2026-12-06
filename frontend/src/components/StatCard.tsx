
type StatCardProps = {
  title: string;
  value: string | number;
  description: string;
  icon: string;
  variant?: "blue" | "green" | "orange" | "purple";
};

export default function StatCard({
  title,
  value,
  description,
  icon,
  variant = "blue",
}: StatCardProps) {
  return (
    <article className="stat-card">
      <div className="stat-card-top">
        <span className="stat-title">{title}</span>
        <div className={`stat-icon ${variant}`}>{icon}</div>
      </div>

      <div className="stat-value">{value}</div>
      <p className="stat-description">{description}</p>
    </article>
  );
}
