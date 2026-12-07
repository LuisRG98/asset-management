
import type { ReactNode } from "react";
import Sidebar from "./Sidebar";

type Page = "dashboard" | "inventory" | "materials";

export default function AppLayout({
  page,
  onNavigate,
  userName,
  roles,
  onLogout,
  children,
}: {
  page: Page;
  onNavigate: (page: Page) => void;
  userName: string;
  roles: string[];
  onLogout: () => void;
  children: ReactNode;
}) {
  return (
    <div className="app-shell">
      <Sidebar
        page={page}
        onNavigate={onNavigate}
        userName={userName}
        roles={roles}
        onLogout={onLogout}
      />

      <main className="main-content">
        <header className="topbar">
          <div>
            <span className="topbar-label">Sistema empresarial</span>
          </div>

          <div className="topbar-actions">
            <div className="connection-status">
              <span className="online-dot" />
              Sistema conectado
            </div>

            <button
              type="button"
              className="topbar-logout"
              onClick={onLogout}
              title="Cerrar sesión"
            >
              <span aria-hidden="true">↪</span>
              Cerrar sesión
            </button>
          </div>
        </header>

        <div className="page-content">{children}</div>
      </main>
    </div>
  );
}
