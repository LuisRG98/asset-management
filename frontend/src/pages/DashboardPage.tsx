
import type { InventoryItem, Material } from "../types";
import StatCard from "../components/StatCard";

type DashboardPageProps = {
  inventory: InventoryItem[];
  materials: Material[];
  userName: string;
  loading: boolean;
};

export default function DashboardPage({
  inventory,
  materials,
  userName,
  loading,
}: DashboardPageProps) {
  const lowStock = inventory.filter((item) => item.low_stock);
  const totalStock = inventory.reduce(
    (total, item) => total + Number(item.quantity),
    0,
  );

  return (
    <div>
      <div className="page-heading">
        <div>
          <p className="eyebrow">RESUMEN GENERAL</p>
          <h1>Dashboard</h1>
          <p className="page-subtitle">
            Bienvenido, {userName}. Aquí tienes el estado de tu almacén.
          </p>
        </div>
      </div>

      {loading && <div className="info-banner">Cargando información...</div>}

      <div className="stats-grid">
        <StatCard
          title="Materiales activos"
          value={materials.length}
          description="Materiales registrados"
          icon="▤"
          variant="blue"
        />

        <StatCard
          title="Productos en inventario"
          value={inventory.length}
          description="Materiales con registro de stock"
          icon="▣"
          variant="green"
        />

        <StatCard
          title="Unidades disponibles"
          value={totalStock.toLocaleString("es-BO")}
          description="Suma de cantidades actuales"
          icon="◈"
          variant="purple"
        />

        <StatCard
          title="Stock bajo"
          value={lowStock.length}
          description="Materiales que requieren atención"
          icon="⚠"
          variant="orange"
        />
      </div>

      <section className="content-card">
        <div className="section-heading">
          <div>
            <h2>Alertas de inventario</h2>
            <p>Materiales que están por debajo del mínimo configurado.</p>
          </div>
          <span className="count-badge">{lowStock.length}</span>
        </div>

        {lowStock.length === 0 ? (
          <div className="empty-state">
            <div className="empty-icon">✓</div>
            <h3>Todo está en orden</h3>
            <p>No hay materiales con stock bajo actualmente.</p>
          </div>
        ) : (
          <div className="table-wrapper">
            <table>
              <thead>
                <tr>
                  <th>Código</th>
                  <th>Material</th>
                  <th>Stock actual</th>
                  <th>Stock mínimo</th>
                  <th>Estado</th>
                </tr>
              </thead>
              <tbody>
                {lowStock.slice(0, 6).map((item) => (
                  <tr key={item.material_id}>
                    <td className="code-cell">{item.material_code}</td>
                    <td>{item.material_name}</td>
                    <td>
                      {item.quantity} {item.unit}
                    </td>
                    <td>
                      {item.min_quantity} {item.unit}
                    </td>
                    <td>
                      <span className="status-pill warning">Stock bajo</span>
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
