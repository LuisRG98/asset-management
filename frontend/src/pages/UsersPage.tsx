
import { useCallback, useEffect, useMemo, useState } from "react";
import type { FormEvent } from "react";

import { api } from "../services/api";
import type {
  User,
  UserCreatePayload,
  UserCreated,
} from "../types";

const AVAILABLE_ROLES = [
  { value: "EMPLOYEE", label: "Empleado" },
  { value: "SUPERVISOR", label: "Supervisor" },
  { value: "SECRETARY", label: "Secretario" },
  { value: "WAREHOUSE", label: "Almacén" },
  { value: "ADMIN", label: "Administrador" },
];

type UserForm = {
  full_name: string;
  email: string;
  roles: string[];
  primary_supervisor_id: string;
  alternate_supervisor_id: string;
  secretary_id: string;
};

const EMPTY_FORM: UserForm = {
  full_name: "",
  email: "",
  roles: ["EMPLOYEE"],
  primary_supervisor_id: "",
  alternate_supervisor_id: "",
  secretary_id: "",
};

export default function UsersPage() {
  const [users, setUsers] = useState<User[]>([]);
  const [supervisors, setSupervisors] = useState<User[]>([]);
  const [secretaries, setSecretaries] = useState<User[]>([]);

  const [form, setForm] = useState<UserForm>(EMPTY_FORM);
  const [editingUser, setEditingUser] = useState<User | null>(null);

  const [search, setSearch] = useState("");
  const [roleFilter, setRoleFilter] = useState("");
  const [activeFilter, setActiveFilter] = useState("all");

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [createdUser, setCreatedUser] = useState<UserCreated | null>(null);

  const isWarehouse = form.roles.includes("WAREHOUSE");

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      const [usersData, supervisorsData, secretariesData] =
        await Promise.all([
          api.getUsers({ limit: 100, offset: 0 }),
          api.getSupervisors(),
          api.getSecretaries(),
        ]);

      setUsers(usersData);
      setSupervisors(supervisorsData);
      setSecretaries(secretariesData);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "No se pudieron cargar los usuarios.",
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const filteredUsers = useMemo(() => {
    const normalizedSearch = search.trim().toLowerCase();

    return users.filter((user) => {
      const matchesSearch =
        !normalizedSearch ||
        user.full_name.toLowerCase().includes(normalizedSearch) ||
        user.email.toLowerCase().includes(normalizedSearch);

      const matchesRole =
        !roleFilter || user.roles.includes(roleFilter);

      const matchesStatus =
        activeFilter === "all" ||
        (activeFilter === "active" && user.is_active) ||
        (activeFilter === "inactive" && !user.is_active);

      return matchesSearch && matchesRole && matchesStatus;
    });
  }, [users, search, roleFilter, activeFilter]);

  function updateField<K extends keyof UserForm>(
    field: K,
    value: UserForm[K],
  ) {
    setForm((current) => ({
      ...current,
      [field]: value,
    }));
  }

  function toggleRole(role: string) {
    setForm((current) => {
      const alreadySelected = current.roles.includes(role);

      let nextRoles = alreadySelected
        ? current.roles.filter((item) => item !== role)
        : [...current.roles, role];

      // El backend no permite combinar WAREHOUSE con SUPERVISOR
      // ni con SECRETARY.
      if (nextRoles.includes("WAREHOUSE")) {
        nextRoles = nextRoles.filter(
          (item) =>
            item !== "SUPERVISOR" &&
            item !== "SECRETARY",
        );
      }

      if (
        role === "SUPERVISOR" ||
        role === "SECRETARY"
      ) {
        nextRoles = nextRoles.filter(
          (item) => item !== "WAREHOUSE",
        );
      }

      return {
        ...current,
        roles: nextRoles,
        primary_supervisor_id:
          nextRoles.includes("WAREHOUSE")
            ? ""
            : current.primary_supervisor_id,
        alternate_supervisor_id:
          nextRoles.includes("WAREHOUSE")
            ? ""
            : current.alternate_supervisor_id,
        secretary_id:
          nextRoles.includes("WAREHOUSE")
            ? ""
            : current.secretary_id,
      };
    });
  }

  function resetForm() {
    setForm(EMPTY_FORM);
    setEditingUser(null);
    setCreatedUser(null);
    setError("");
    setSuccess("");
  }

  function startEditing(user: User) {
    setEditingUser(user);
    setCreatedUser(null);
    setSuccess("");
    setError("");

    setForm({
      full_name: user.full_name,
      email: user.email,
      roles: user.roles,
      primary_supervisor_id:
        user.primary_supervisor_id ?? "",
      alternate_supervisor_id:
        user.alternate_supervisor_id ?? "",
      secretary_id: user.secretary_id ?? "",
    });

    window.scrollTo({
      top: 0,
      behavior: "smooth",
    });
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    setError("");
    setSuccess("");
    setCreatedUser(null);

    if (!form.roles.length) {
      setError("Debes seleccionar al menos un rol.");
      return;
    }

    if (
      form.roles.includes("WAREHOUSE") &&
      (
        form.roles.includes("SUPERVISOR") ||
        form.roles.includes("SECRETARY")
      )
    ) {
      setError(
        "El personal de almacén no puede ser supervisor ni secretario.",
      );
      return;
    }

    if (
      form.primary_supervisor_id &&
      form.primary_supervisor_id === form.alternate_supervisor_id
    ) {
      setError(
        "El supervisor alternativo debe ser diferente del principal.",
      );
      return;
    }

    const payload: UserCreatePayload = {
      full_name: form.full_name.trim(),
      email: form.email.trim().toLowerCase(),
      roles: form.roles,
      primary_supervisor_id:
        form.primary_supervisor_id || null,
      alternate_supervisor_id:
        form.alternate_supervisor_id || null,
      secretary_id: form.secretary_id || null,
    };

    setSaving(true);

    try {
      if (editingUser) {
        await api.updateUser(editingUser.id, payload);
        setSuccess("Los datos del usuario se actualizaron correctamente.");
      } else {
        const result = await api.createUser(payload);
        setCreatedUser(result);
        setSuccess("El usuario fue creado correctamente.");
      }

      await loadData();

      if (editingUser) {
        resetForm();
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "No se pudo guardar el usuario.",
      );
    } finally {
      setSaving(false);
    }
  }

  async function toggleUserStatus(user: User) {
    const action = user.is_active ? "desactivar" : "activar";

    if (
      !window.confirm(
        `¿Estás seguro de que deseas ${action} a ${user.full_name}?`,
      )
    ) {
      return;
    }

    setError("");
    setSuccess("");

    try {
      await api.updateUserStatus(user.id, !user.is_active);
      setSuccess(
        `La cuenta de ${user.full_name} fue actualizada.`,
      );
      await loadData();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "No se pudo cambiar el estado del usuario.",
      );
    }
  }

  const availableSupervisors = supervisors.filter(
    (supervisor) => supervisor.id !== editingUser?.id,
  );

  const availableSecretaries = secretaries.filter(
    (secretary) => secretary.id !== editingUser?.id,
  );

  return (
    <div>
      <div className="page-heading">
        <div>
          <p className="eyebrow">ADMINISTRACIÓN</p>
          <h1>Usuarios</h1>
          <p className="page-subtitle">
            Administra las cuentas, roles y responsables de cada usuario.
          </p>
        </div>

        <span className="count-badge">
          {users.length} usuarios
        </span>
      </div>

      {error && (
        <div className="error-banner">
          {error}
        </div>
      )}

      {success && (
        <div className="info-banner">
          {success}
        </div>
      )}

      {createdUser && (
        <section className="content-card temporary-password-card">
          <h2>Usuario creado</h2>
          <p>
            Guarda esta contraseña temporal y entrégasela al usuario.
            No volverá a mostrarse después de cerrar esta pantalla.
          </p>

          <div className="temporary-password">
            <strong>{createdUser.temporary_password}</strong>
            <button
              type="button"
              className="secondary-button"
              onClick={() => {
                void navigator.clipboard.writeText(
                  createdUser.temporary_password,
                );
                setSuccess("Contraseña copiada al portapapeles.");
              }}
            >
              Copiar contraseña
            </button>
          </div>
        </section>
      )}

      <section className="content-card user-form-card">
        <div className="section-heading">
          <div>
            <h2>
              {editingUser ? "Editar usuario" : "Crear usuario"}
            </h2>
            <p>
              Completa los datos y define sus responsables.
            </p>
          </div>

          {editingUser && (
            <button
              type="button"
              className="secondary-button"
              onClick={resetForm}
            >
              Cancelar edición
            </button>
          )}
        </div>

        <form onSubmit={handleSubmit}>
          <div className="user-form-grid">
            <div className="request-field">
              <label htmlFor="user-full-name">
                Nombre completo
              </label>
              <input
                id="user-full-name"
                value={form.full_name}
                onChange={(event) =>
                  updateField("full_name", event.target.value)
                }
                minLength={2}
                maxLength={150}
                required
              />
            </div>

            <div className="request-field">
              <label htmlFor="user-email">
                Correo electrónico
              </label>
              <input
                id="user-email"
                type="email"
                value={form.email}
                onChange={(event) =>
                  updateField("email", event.target.value)
                }
                required
              />
            </div>
          </div>

          <div className="user-roles-section">
            <span className="field-label">Roles del usuario</span>

            <div className="user-role-options">
              {AVAILABLE_ROLES.map((role) => (
                <label
                  className="user-role-option"
                  key={role.value}
                >
                  <input
                    type="checkbox"
                    checked={form.roles.includes(role.value)}
                    onChange={() => toggleRole(role.value)}
                  />
                  <span>{role.label}</span>
                </label>
              ))}
            </div>

            {isWarehouse && (
              <p className="user-form-hint">
                El personal de almacén no puede tener asignaciones
                de supervisor ni secretario.
              </p>
            )}
          </div>

          {!isWarehouse && (
            <div className="user-form-grid user-assignment-grid">
              <div className="request-field">
                <label htmlFor="primary-supervisor">
                  Supervisor principal
                </label>
                <select
                  id="primary-supervisor"
                  value={form.primary_supervisor_id}
                  onChange={(event) =>
                    updateField(
                      "primary_supervisor_id",
                      event.target.value,
                    )
                  }
                >
                  <option value="">Sin asignar</option>
                  {availableSupervisors.map((supervisor) => (
                    <option
                      key={supervisor.id}
                      value={supervisor.id}
                    >
                      {supervisor.full_name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="request-field">
                <label htmlFor="alternate-supervisor">
                  Supervisor alternativo
                </label>
                <select
                  id="alternate-supervisor"
                  value={form.alternate_supervisor_id}
                  onChange={(event) =>
                    updateField(
                      "alternate_supervisor_id",
                      event.target.value,
                    )
                  }
                >
                  <option value="">Sin asignar</option>
                  {availableSupervisors.map((supervisor) => (
                    <option
                      key={supervisor.id}
                      value={supervisor.id}
                    >
                      {supervisor.full_name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="request-field">
                <label htmlFor="assigned-secretary">
                  Secretario asignado
                </label>
                <select
                  id="assigned-secretary"
                  value={form.secretary_id}
                  onChange={(event) =>
                    updateField("secretary_id", event.target.value)
                  }
                >
                  <option value="">Sin asignar</option>
                  {availableSecretaries.map((secretary) => (
                    <option
                      key={secretary.id}
                      value={secretary.id}
                    >
                      {secretary.full_name}
                    </option>
                  ))}
                </select>
              </div>
            </div>
          )}

          <div className="user-form-actions">
            <button
              type="submit"
              className="primary-action-button"
              disabled={saving}
            >
              {saving
                ? "Guardando..."
                : editingUser
                  ? "Guardar cambios"
                  : "Crear usuario"}
            </button>

            {!editingUser && (
              <button
                type="button"
                className="secondary-button"
                onClick={resetForm}
              >
                Limpiar formulario
              </button>
            )}
          </div>
        </form>
      </section>

      <section className="content-card users-list-card">
        <div className="section-heading">
          <div>
            <h2>Usuarios registrados</h2>
            <p>
              Consulta y administra las cuentas del sistema.
            </p>
          </div>
          <button
            type="button"
            className="secondary-button"
            onClick={() => void loadData()}
            disabled={loading}
          >
            Actualizar
          </button>
        </div>

        <div className="toolbar user-toolbar">
          <input
            className="search-input"
            placeholder="Buscar por nombre o correo..."
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />

          <select
            className="filter-select"
            value={roleFilter}
            onChange={(event) => setRoleFilter(event.target.value)}
          >
            <option value="">Todos los roles</option>
            {AVAILABLE_ROLES.map((role) => (
              <option key={role.value} value={role.value}>
                {role.label}
              </option>
            ))}
          </select>

          <select
            className="filter-select"
            value={activeFilter}
            onChange={(event) => setActiveFilter(event.target.value)}
          >
            <option value="all">Todos los estados</option>
            <option value="active">Activos</option>
            <option value="inactive">Inactivos</option>
          </select>
        </div>

        {loading ? (
          <div className="empty-state">
            <p>Cargando usuarios...</p>
          </div>
        ) : filteredUsers.length === 0 ? (
          <div className="empty-state">
            <h3>No se encontraron usuarios</h3>
            <p>Prueba modificando los filtros de búsqueda.</p>
          </div>
        ) : (
          <div className="table-wrapper">
            <table>
              <thead>
                <tr>
                  <th>Usuario</th>
                  <th>Correo</th>
                  <th>Roles</th>
                  <th>Supervisor principal</th>
                  <th>Supervisor alternativo</th>
                  <th>Secretario</th>
                  <th>Estado</th>
                  <th>Acciones</th>
                </tr>
              </thead>

              <tbody>
                {filteredUsers.map((user) => {
                  const primary = supervisors.find(
                    (item) =>
                      item.id === user.primary_supervisor_id,
                  );

                  const alternate = supervisors.find(
                    (item) =>
                      item.id === user.alternate_supervisor_id,
                  );

                  const secretary = secretaries.find(
                    (item) => item.id === user.secretary_id,
                  );

                  return (
                    <tr key={user.id}>
                      <td className="material-name">
                        {user.full_name}
                      </td>
                      <td>{user.email}</td>
                      <td>
                        <div className="user-role-tags">
                          {user.roles.map((role) => (
                            <span
                              className="user-role-tag"
                              key={role}
                            >
                              {role}
                            </span>
                          ))}
                        </div>
                      </td>
                      <td>{primary?.full_name ?? "—"}</td>
                      <td>{alternate?.full_name ?? "—"}</td>
                      <td>{secretary?.full_name ?? "—"}</td>
                      <td>
                        <span
                          className={
                            user.is_active
                              ? "status-pill success"
                              : "status-pill warning"
                          }
                        >
                          {user.is_active ? "Activo" : "Inactivo"}
                        </span>
                      </td>
                      <td>
                        <div className="user-row-actions">
                          <button
                            type="button"
                            className="secondary-button"
                            onClick={() => startEditing(user)}
                          >
                            Editar
                          </button>

                          <button
                            type="button"
                            className={
                              user.is_active
                                ? "danger-action-button"
                                : "primary-action-button"
                            }
                            onClick={() =>
                              void toggleUserStatus(user)
                            }
                          >
                            {user.is_active ? "Desactivar" : "Activar"}
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}

        <p className="table-footer">
          Mostrando {filteredUsers.length} de {users.length} usuarios.
        </p>
      </section>
    </div>
  );
}
