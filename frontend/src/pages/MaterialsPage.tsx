
import { useMemo, useState } from "react";
import type { Material } from "../types";

export default function MaterialsPage({
  materials,
  loading,
}: {
  materials: Material[];
  loading: boolean;
}) {
  const [search, setSearch] = useState("");

  const filteredMaterials = useMemo(() => {
    return materials.filter((material) =>
      `${material.code} ${material.name}`
        .toLowerCase()
        .includes(search.toLowerCase()),
    );
  }, [materials, search]);

  return (
    <div>
      <div className="page-heading">
        <div>
          <p className="eyebrow">CATÁLOGO</p>
          <h1>Materiales</h1>
          <p className="page-subtitle">
            Consulta los materiales registrados en el sistema.
          </p>
        </div>
      </div>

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
