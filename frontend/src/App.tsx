
import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";

import AppLayout from "./components/AppLayout";
import DashboardPage from "./pages/DashboardPage";
import InventoryPage from "./pages/InventoryPage";
import MaterialsPage from "./pages/MaterialsPage";
import RequestsPage from "./pages/RequestsPage";
import UsersPage from "./pages/UsersPage";
import ReportsPage from "./pages/ReportsPage";

import { api } from "./services/api";

import type {
  InventoryItem,
  Material,
  User,
  Page,
} from "./types";

import "./App.css";

function Login({
  onLogin,
}: {
  onLogin: (token: string) => void;
}) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setLoading(true);

    try {
      const response = await api.login(email, password);
      onLogin(response.access_token);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Error de conexión",
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="login-page">
      <form className="login-card" onSubmit={submit}>
        <div className="brand-icon login-brand">A</div>
        <p className="eyebrow">ASSETFLOW</p>
        <h1>Iniciar sesión</h1>
        <p className="page-subtitle">
          Ingresa con tu cuenta empresarial.
        </p>

        <label htmlFor="email">Correo electrónico</label>
        <input
          id="email"
          type="email"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          autoComplete="username"
          required
        />

        <label htmlFor="password">Contraseña</label>
        <input
          id="password"
          type="password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          autoComplete="current-password"
          required
        />

        {error && <div className="error-banner">{error}</div>}

        <button className="primary-button" disabled={loading}>
          {loading ? "Validando..." : "Ingresar al sistema"}
        </button>

        <p className="login-note">
          Plataforma de gestión de materiales e inventario
        </p>
      </form>
    </div>
  );
}

function ChangePasswordPage({
  onPasswordChanged,
  onLogout,
}: {
  onPasswordChanged: () => Promise<void>;
  onLogout: () => void;
}) {
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [loading, setLoading] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setSuccess("");

    if (newPassword.length < 12) {
      setError("La nueva contraseña debe tener al menos 12 caracteres.");
      return;
    }

    if (newPassword !== confirmPassword) {
      setError("Las contraseñas nuevas no coinciden.");
      return;
    }

    if (currentPassword === newPassword) {
      setError("La nueva contraseña debe ser diferente a la actual.");
      return;
    }

    setLoading(true);

    try {
      const response = await api.changePassword(
        currentPassword,
        newPassword,
      );

      setSuccess(response.message);
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");

      await onPasswordChanged();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "No se pudo actualizar la contraseña.",
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="login-page">
      <form className="login-card" onSubmit={submit}>
        <div className="brand-icon login-brand">A</div>
        <p className="eyebrow">SEGURIDAD DE LA CUENTA</p>
        <h1>Cambia tu contraseña</h1>
        <p className="page-subtitle">
          Antes de continuar, debes establecer una contraseña personal.
        </p>

        <label htmlFor="current-password">
          Contraseña temporal actual
        </label>
        <input
          id="current-password"
          type="password"
          value={currentPassword}
          onChange={(event) => setCurrentPassword(event.target.value)}
          autoComplete="current-password"
          required
        />

        <label htmlFor="new-password">Nueva contraseña</label>
        <input
          id="new-password"
          type="password"
          value={newPassword}
          onChange={(event) => setNewPassword(event.target.value)}
          autoComplete="new-password"
          minLength={12}
          maxLength={128}
          required
        />

        <label htmlFor="confirm-password">
          Confirmar nueva contraseña
        </label>
        <input
          id="confirm-password"
          type="password"
          value={confirmPassword}
          onChange={(event) => setConfirmPassword(event.target.value)}
          autoComplete="new-password"
          minLength={12}
          maxLength={128}
          required
        />

        {error && <div className="error-banner">{error}</div>}
        {success && <div className="info-banner">{success}</div>}

        <button className="primary-button" disabled={loading}>
          {loading ? "Actualizando..." : "Guardar nueva contraseña"}
        </button>

        <button
          type="button"
          className="logout-button"
          onClick={onLogout}
          style={{ color: "#64748b", marginTop: "12px" }}
        >
          Cerrar sesión
        </button>
      </form>
    </div>
  );
}

function App() {
  const [token, setToken] = useState(
    sessionStorage.getItem("access_token"),
  );

  const [user, setUser] = useState<User | null>(null);
  const [inventory, setInventory] = useState<InventoryItem[]>([]);
  const [materials, setMaterials] = useState<Material[]>([]);
  const [page, setPage] = useState<Page>("dashboard");

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [mustChangePassword, setMustChangePassword] = useState(false);

  const logout = useCallback(() => {
    sessionStorage.removeItem("access_token");

    setToken(null);
    setUser(null);
    setInventory([]);
    setMaterials([]);
    setMustChangePassword(false);
    setError("");
    setPage("dashboard");
  }, []);

  const loadData = useCallback(async () => {
    if (!token) return;

    setLoading(true);
    setError("");

    try {
      const userData = await api.getMe();
      setUser(userData);

      if (userData.must_change_password) {
        setMustChangePassword(true);
        setInventory([]);
        setMaterials([]);
        return;
      }

      setMustChangePassword(false);

      const [inventoryData, materialsData] = await Promise.all([
        api.getInventory(),
        api.getMaterials(),
      ]);

      setInventory(inventoryData);
      setMaterials(materialsData);
    } catch (err) {
      const message =
        err instanceof Error
          ? err.message
          : "No se pudo cargar la información.";

      setError(message);

      if (message.includes("401")) {
        logout();
      }
    } finally {
      setLoading(false);
    }
  }, [token, logout]);

  useEffect(() => {
    if (token) {
      void loadData();
    } else {
      setLoading(false);
    }
  }, [token, loadData]);

  function handleLogin(accessToken: string) {
    sessionStorage.setItem("access_token", accessToken);
    setToken(accessToken);
  }

  async function handlePasswordChanged() {
    await loadData();
  }

  if (!token) {
    return <Login onLogin={handleLogin} />;
  }

  if (loading && !user) {
    return (
      <div className="login-page">
        <div className="login-card">
          <p>Verificando tu cuenta...</p>
        </div>
      </div>
    );
  }

  if (mustChangePassword) {
    return (
      <ChangePasswordPage
        onPasswordChanged={handlePasswordChanged}
        onLogout={logout}
      />
    );
  }

  const roles = user?.roles ?? [];
  const isAdmin = roles.includes("ADMIN");

  let content;

  switch (page) {
    case "inventory":
      content = (
        <InventoryPage
          inventory={inventory}
          loading={loading}
        />
      );
      break;

    case "materials":
      content = (
        <MaterialsPage
          materials={materials}
          loading={loading}
          roles={roles}
          onMaterialCreated={async () => {
            const [inventoryData, materialsData] =
              await Promise.all([
                api.getInventory(),
                api.getMaterials(),
              ]);

            setInventory(inventoryData);
            setMaterials(materialsData);
          }}
        />
      );
      break;

    case "requests":
      content = (
        <RequestsPage
          materials={materials}
          roles={roles}
        />
      );
      break;
    
    case "reports":
      content = <ReportsPage roles={roles} />;
      break;

    case "users":
      content = isAdmin
        ? <UsersPage />
        : (
          <div className="error-banner">
            No tienes permisos para administrar usuarios.
          </div>
        );
      break;

    default:
      content = (
        <DashboardPage
          inventory={inventory}
          materials={materials}
          userName={user?.full_name ?? "Usuario"}
          loading={loading}
        />
      );
  }

  return (
    <AppLayout
      page={page}
      onNavigate={setPage}
      userName={user?.full_name ?? "Usuario"}
      roles={roles}
      onLogout={logout}
    >
      {error && (
        <div className="error-banner page-error">
          {error}
          <button onClick={() => void loadData()}>
            Reintentar
          </button>
        </div>
      )}

      {content}
    </AppLayout>
  );
}

export default App;
