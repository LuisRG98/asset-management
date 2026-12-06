
import { useMemo, useState } from "react";
import type { InventoryItem } from "../types";

export default function InventoryPage({
  inventory,
  loading,
}: {
  inventory: InventoryItem[];
  loading: boolean;
}) {
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState("all");

  const filteredInventory = useMemo(() => {
    return inventory.filter((item) => {
      const text = `${item.material_code} ${item.material_name}`.toLowerCase();

      const matchesSearch = text.includes(search.toLowerCase());

      const matchesFilter =
        filter === "all" ||
        (filter === "low" && item.low_stock) ||
        (filter === "normal" && !item.low_stock);

      return matchesSearch && matchesFilter;
    });
  }, [inventory, search, filter]);

  return (
    <div>
      <div className="page-heading">
        <div>
          <p className="eyebrow">ALMACÉN</p>
          <h1>Inventario</h1>
          <p className="page-subtitle">
            Consulta las cantidades disponibles y el estado de cada material.
          </p>
        </div>
      </div>

      <section className="content-card">
        <div className="toolbar">
          <input
            className="search-input"
            placeholder="Buscar por código o material..."
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />

          <select
            className="filter-select"
            value={filter}
            onChange={(event) => setFilter(event.target.value)}
          >
            <option value="all">Todos los estados</option>
            <option value="normal">Stock normal</option>
            <option value="low">Stock bajo</option>
          </select>
        </div>

        {loading ? (
          <div className="info-banner">Cargando inventario...</div>
        ) : filteredInventory.length === 0 ? (
          <div className="empty-state">
            <h3>No se encontraron materiales</h3>
            <p>Prueba cambiando el filtro o el texto de búsqueda.</p>
          </div>
        ) : (
          <div className="table-wrapper">
            <table>
              <thead>
                <tr>
                  <th>Código</th>
                  <th>Material</th>
                  <th>Unidad</th>
                  <th>Stock actual</th>
                  <th>Stock mínimo</th>
                  <th>Estado</th>
                </tr>
              </thead>

              <tbody>
                {filteredInventory.map((item) => (
                  <tr key={item.material_id}>
                    <td className="code-cell">{item.material_code}</td>
                    <td className="material-name">{item.material_name}</td>
                    <td>{item.unit}</td>
                    <td className="quantity-cell">
                      {Number(item.quantity).toLocaleString("es-BO")}
                    </td>
                    <td>{item.min_quantity}</td>
                    <td>
                      <span
                        className={
                          item.low_stock
                            ? "status-pill warning"
                            : "status-pill success"
                        }
                      >
                        {item.low_stock ? "Stock bajo" : "Normal"}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        <div className="table-footer">
          Mostrando {filteredInventory.length} de {inventory.length} registros
        </div>
      </section>
    </div>
  );
}
