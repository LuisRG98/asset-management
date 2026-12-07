
import { useMemo, useState } from "react";
import type { FormEvent } from "react";
import type { Material } from "../types";
import { api } from "../services/api";

type MaterialForm = {
  code: string;
  name: string;
  description: string;
  unit: string;
  initial_quantity: string;
  min_quantity: string;
};

const initialForm: MaterialForm = {
  code: "",
  name: "",
  description: "",
  unit: "",
  initial_quantity: "0",
  min_quantity: "0",
};

export default function MaterialsPage({
  materials,
  loading,
  roles,
  onMaterialCreated,
}: {
  materials: Material[];
  loading: boolean;
  roles: string[];
  onMaterialCreated: () => Promise<void>;
}) {
  const [search, setSearch] = useState("");
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState<MaterialForm>(initialForm);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const canCreate = roles.some((role) =>
    ["ADMIN", "WAREHOUSE"].includes(role),
  );

  const filteredMaterials = useMemo(() => {
    return materials.filter((material) =>
      `${material.code} ${material.name}`
        .toLowerCase()
        .includes(search.toLowerCase()),
    );
  }, [materials, search]);

  function updateField(
    field: keyof MaterialForm,
    value: string,
  ) {
    setForm((current) => ({
      ...current,
      [field]: value,
    }));
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setSuccess("");

    const initialQuantity = Number(form.initial_quantity);
    const minQuantity = Number(form.min_quantity);

    if (!Number.isFinite(initialQuantity) || initialQuantity < 0) {
      setError("El stock inicial debe ser un número mayor o igual a cero.");
      return;
    }

    if (!Number.isFinite(minQuantity) || minQuantity < 0) {
      setError("El stock mínimo debe ser un número mayor o igual a cero.");
      return;
    }

    setSubmitting(true);

    try {
      await api.createMaterial({
        code: form.code.trim().toUpperCase(),
        name: form.name.trim(),
        description: form.description.trim() || null,
        unit: form.unit.trim(),
        initial_quantity: initialQuantity,
        min_quantity: minQuantity,
      });

      await onMaterialCreated();

      setForm(initialForm);
      setShowForm(false);
      setSuccess("El material fue registrado correctamente.");
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "No se pudo registrar el material.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div>
      <div className="page-heading">
        <div>
          <p className="eyebrow">CATÁLOGO</p>
          <h1>Materiales</h1>
          <p className="page-subtitle">
            Consulta y administra los materiales registrados en el sistema.
          </p>
        </div>

        {canCreate && (
          <button
            type="button"
            className="primary-button material-create-button"
            onClick={() => {
              setShowForm((current) => !current);
              setError("");
              setSuccess("");
            }}
          >
            {showForm ? "Cancelar" : "+ Nuevo material"}
          </button>
        )}
      </div>

      {success && <div className="success-banner">{success}</div>}
      {error && <div className="error-banner">{error}</div>}

      {showForm && canCreate && (
        <section className="content-card material-form-card">
          <div className="section-heading">
            <div>
              <h2>Registrar nuevo material</h2>
              <p>
                Completa la información del material y su inventario inicial.
              </p>
            </div>
          </div>

          <form onSubmit={handleSubmit}>
            <div className="material-form-grid">
              <div className="form-field">
                <label htmlFor="material-code">Código *</label>
                <input
                  id="material-code"
                  value={form.code}
                  onChange={(event) =>
                    updateField("code", event.target.value)
                  }
                  placeholder="Ej. MAT-001"
                  maxLength={50}
                  required
                />
              </div>

              <div className="form-field">
                <label htmlFor="material-name">Nombre *</label>
                <input
                  id="material-name"
                  value={form.name}
                  onChange={(event) =>
                    updateField("name", event.target.value)
                  }
                  placeholder="Ej. Papel bond tamaño carta"
                  maxLength={150}
                  required
                />
              </div>

              <div className="form-field">
                <label htmlFor="material-unit">Unidad de medida *</label>
                <input
                  id="material-unit"
                  value={form.unit}
                  onChange={(event) =>
                    updateField("unit", event.target.value)
                  }
                  placeholder="Ej. Unidad, caja, paquete"
                  maxLength={30}
                  required
                />
              </div>

              <div className="form-field">
                <label htmlFor="material-initial">
                  Stock inicial *
                </label>
                <input
                  id="material-initial"
                  type="number"
                  min="0"
                  step="0.01"
                  value={form.initial_quantity}
                  onChange={(event) =>
                    updateField("initial_quantity", event.target.value)
                  }
                  required
                />
              </div>

              <div className="form-field">
                <label htmlFor="material-minimum">
                  Stock mínimo *
                </label>
                <input
                  id="material-minimum"
                  type="number"
                  min="0"
                  step="0.01"
                  value={form.min_quantity}
                  onChange={(event) =>
                    updateField("min_quantity", event.target.value)
                  }
                  required
                />
              </div>

              <div className="form-field form-field-full">
                <label htmlFor="material-description">
                  Descripción
                </label>
                <textarea
                  id="material-description"
                  value={form.description}
                  onChange={(event) =>
                    updateField("description", event.target.value)
                  }
                  placeholder="Información adicional del material..."
                  rows={3}
                />
              </div>
            </div>

            <div className="material-form-actions">
              <button
                type="button"
                className="secondary-button"
                onClick={() => {
                  setShowForm(false);
                  setForm(initialForm);
                  setError("");
                }}
                disabled={submitting}
              >
                Cancelar
              </button>

              <button
                type="submit"
                className="primary-button material-submit-button"
                disabled={submitting}
              >
                {submitting ? "Registrando..." : "Guardar material"}
              </button>
            </div>
          </form>
        </section>
      )}

      <section className="content-card">
        <div className="toolbar">
          <input
            className="search-input"
            placeholder="Buscar material..."
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />

          <span className="count-badge">
            {filteredMaterials.length} materiales
          </span>
        </div>

        {loading ? (
          <div className="info-banner">Cargando materiales...</div>
        ) : filteredMaterials.length === 0 ? (
          <div className="empty-state">
            <div className="empty-icon">▤</div>
            <h3>No se encontraron materiales</h3>
            <p>
              {search
                ? "Intenta con otro código o nombre."
                : "Todavía no hay materiales registrados."}
            </p>
          </div>
        ) : (
          <div className="table-wrapper">
            <table>
              <thead>
                <tr>
                  <th>Código</th>
                  <th>Nombre</th>
                  <th>Unidad</th>
                  <th>Stock</th>
                  <th>Stock mínimo</th>
                  <th>Estado</th>
                </tr>
              </thead>

              <tbody>
                {filteredMaterials.map((material) => (
                  <tr key={material.id}>
                    <td className="code-cell">{material.code}</td>
                    <td className="material-name">{material.name}</td>
                    <td>{material.unit}</td>
                    <td>{material.quantity}</td>
                    <td>{material.min_quantity}</td>
                    <td>
                      <span
                        className={
                          material.is_active
                            ? "status-pill success"
                            : "status-pill neutral"
                        }
                      >
                        {material.is_active ? "Activo" : "Inactivo"}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
