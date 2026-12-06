
import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";
import AppLayout from "./components/AppLayout";
import DashboardPage from "./pages/DashboardPage";
import InventoryPage from "./pages/InventoryPage";
import MaterialsPage from "./pages/MaterialsPage";
import { api } from "./services/api";
import type { InventoryItem, Material, User } from "./types";
import "./App.css";

type Page = "dashboard" | "inventory" | "materials";

function Login({
  onLogin,
}: {
  onLogin: (token: string, mustChangePassword: boolean) => void;
}) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setLoading(true);

    try {
      const response = await api.login(email, password);
      onLogin(response.access_token, response.must_change_password);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error de conexión");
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

  const logout = useCallback(() => {
    sessionStorage.removeItem("access_token");
    setToken(null);
    setUser(null);
    setInventory([]);
    setMaterials([]);
  }, []);

  const loadData = useCallback(async () => {
    if (!token) return;

    setLoading(true);
    setError("");

    try {
      const [userData, inventoryData, materialsData] = await Promise.all([
        api.getMe(),
        api.getInventory(),
        api.getMaterials(),
      ]);

      if (userData.must_change_password) {
        setError(
          "Tu usuario requiere cambiar la contraseña. Esta pantalla se incorporará en el siguiente paso.",
        );
      }

      setUser(userData);
      setInventory(inventoryData);
      setMaterials(materialsData);
    } catch (err) {
      const message =
        err instanceof Error ? err.message : "No se pudo cargar la información.";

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

  function handleLogin(accessToken: string, mustChangePassword: boolean) {
    sessionStorage.setItem("access_token", accessToken);
    setToken(accessToken);

    if (mustChangePassword) {
      setError(
        "Tu cuenta requiere cambiar la contraseña antes de continuar. La pantalla de cambio de contraseña la agregaremos en el siguiente paso.",
      );
    }
  }

  if (!token) {
    return <Login onLogin={handleLogin} />;
  }

  let content;

  switch (page) {
    case "inventory":
      content = (
        <InventoryPage inventory={inventory} loading={loading} />
      );
      break;

    case "materials":
      content = (
        <MaterialsPage materials={materials} loading={loading} />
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
      roles={user?.roles ?? []}
      onLogout={logout}
    >
      {error && (
        <div className="error-banner page-error">
          {error}
          <button onClick={() => void loadData()}>Reintentar</button>
        </div>
      )}

      {content}
    </AppLayout>
  );
}

export default App;
