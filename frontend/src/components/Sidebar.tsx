
import type { Page } from "../types";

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
  const isAdmin = roles.includes("ADMIN");

  function navClass(target: Page) {
    return page === target ? "nav-link active" : "nav-link";
  }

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
          type="button"
          className={navClass("dashboard")}
          onClick={() => onNavigate("dashboard")}
        >
          <span className="nav-icon">▦</span>
          Dashboard
        </button>

        <button
          type="button"
          className={navClass("materials")}
          onClick={() => onNavigate("materials")}
        >
          <span className="nav-icon">▤</span>
          Materiales
        </button>

        <button
          type="button"
          className={navClass("requests")}
          onClick={() => onNavigate("requests")}
        >
          <span className="nav-icon">▧</span>
          Solicitudes
        </button>

        <button
          type="button"
          className={navClass("inventory")}
          onClick={() => onNavigate("inventory")}
        >
          <span className="nav-icon">▣</span>
          Inventario
        </button>

        <button
          type="button"
          className={navClass("reports")}
          onClick={() => onNavigate("reports")}
        >
          <span className="nav-icon">▥</span>
          Reportes
        </button>

        {isAdmin && (
          <>
            <div className="sidebar-section-label user-nav-label">
              ADMINISTRACIÓN
            </div>

            <button
              type="button"
              className={navClass("users")}
              onClick={() => onNavigate("users")}
            >
              <span className="nav-icon">♙</span>
              Usuarios
            </button>
          </>
        )}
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

        <button
          type="button"
          className="logout-button"
          onClick={onLogout}
        >
          ↪ Cerrar sesión
        </button>
      </div>
    </aside>
  );
}
