
type Page =
  | "dashboard"
  | "inventory"
  | "materials"
  | "requests";

type SidebarProps = {
  page: Page;
  onNavigate: (page: Page) => void;
  userName: string;
  roles: string[];
  onLogout: () => void;
};

export default function Sidebar({
  page,
  onNavigate,
  userName,
  roles,
  onLogout,
}: SidebarProps) {
  return (
    <aside className="sidebar">
      <div className="brand">
        <div className="brand-icon">A</div>
        <div>
          <strong>AssetFlow</strong>
          <span>Asset Management</span>
        </div>
      </div>

      <div className="sidebar-section-label">GENERAL</div>

      <nav className="navigation">
        <button
          className={page === "dashboard" ? "nav-link active" : "nav-link"}
          onClick={() => onNavigate("dashboard")}
        >
          <span className="nav-icon">▦</span>
          Dashboard
        </button>

        <button
          className={page === "materials" ? "nav-link active" : "nav-link"}
          onClick={() => onNavigate("materials")}
        >
          <span className="nav-icon">▤</span>
          Materiales
        </button>

        <button
          className={page === "requests" ? "nav-link active" : "nav-link"}
          onClick={() => onNavigate("requests")}
        >
          <span className="nav-icon">▧</span>
          Solicitudes
        </button>

        <button
          className={page === "inventory" ? "nav-link active" : "nav-link"}
          onClick={() => onNavigate("inventory")}
        >
          <span className="nav-icon">▣</span>
          Inventario
        </button>
      </nav>

      <div className="sidebar-footer">
        <div className="profile">
          <div className="profile-avatar">
            {userName.charAt(0).toUpperCase()}
          </div>

          <div className="profile-info">
            <strong>{userName}</strong>
            <span>{roles.join(", ")}</span>
          </div>
        </div>

        <button className="logout-button" onClick={onLogout}>
          ↪ Cerrar sesión
        </button>
      </div>
    </aside>
  );
}
