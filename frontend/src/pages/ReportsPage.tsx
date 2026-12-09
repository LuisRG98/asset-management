
import { useState } from "react";

import { api } from "../services/api";

type ReportsPageProps = {
  roles: string[];
};

type ReportDefinition = {
  id: string;
  title: string;
  description: string;
  endpoint: string;
  usesDates: boolean;
};

export default function ReportsPage({
  roles,
}: ReportsPageProps) {
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [downloading, setDownloading] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const isAdmin = roles.includes("ADMIN");
  const isSecretary = roles.includes("SECRETARY");
  const isSupervisor = roles.includes("SUPERVISOR");
  const isWarehouse = roles.includes("WAREHOUSE");

  const reports: ReportDefinition[] = [
    {
      id: "my-requests",
      title: "Mis solicitudes",
      description:
        "Historial de tus solicitudes, materiales, cantidades solicitadas, aprobadas y entregadas.",
      endpoint: "/reports/my-requests/pdf",
      usesDates: true,
    },
    ...(isSecretary || isAdmin
      ? [
          {
            id: "secretary-consolidations",
            title: "Consolidaciones gestionadas",
            description:
              "Consolidaciones asociadas a tu usuario, con sus solicitantes, materiales, cantidades y fechas.",
            endpoint: "/reports/secretary/consolidations/pdf",
            usesDates: true,
          },
        ]
      : []),
    ...(isSupervisor || isAdmin
      ? [
          {
            id: "supervisor-consolidations",
            title: "Consolidaciones aprobadas",
            description:
              "Consolidaciones que aprobaste, con secretario responsable, usuarios, materiales y cantidades.",
            endpoint: "/reports/supervisor/consolidations/pdf",
            usesDates: true,
          },
        ]
      : []),
    ...(isWarehouse || isAdmin
      ? [
          {
            id: "warehouse-inventory",
            title: "Materiales disponibles",
            description:
              "Existencias actuales, códigos, unidades, cantidades mínimas y alertas de stock.",
            endpoint: "/reports/warehouse/inventory/pdf",
            usesDates: false,
          },
          {
            id: "warehouse-deliveries",
            title: "Materiales entregados",
            description:
              "Historial de entregas reales, solicitante, material, cantidad y stock restante.",
            endpoint: "/reports/warehouse/deliveries/pdf",
            usesDates: true,
          },
        ]
      : []),
  ];

  async function handleDownload(report: ReportDefinition) {
    setError("");
    setSuccess("");

    if (
      report.usesDates &&
      dateFrom &&
      dateTo &&
      dateFrom > dateTo
    ) {
      setError(
        "La fecha inicial no puede ser posterior a la fecha final.",
      );
      return;
    }

    setDownloading(report.id);

    try {
      await api.downloadReport(
        report.endpoint,
        report.usesDates ? dateFrom || undefined : undefined,
        report.usesDates ? dateTo || undefined : undefined,
      );

      setSuccess(
        `El reporte "${report.title}" se generó correctamente.`,
      );
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "No se pudo generar el reporte.",
      );
    } finally {
      setDownloading(null);
    }
  }

  return (
    <div>
      <div className="page-heading">
        <div>
          <p className="eyebrow">INFORMACIÓN Y CONTROL</p>
          <h1>Reportes</h1>
          <p className="page-subtitle">
            Genera reportes PDF según tus permisos y responsabilidades.
          </p>
        </div>
      </div>

      {error && (
        <div className="error-banner">
          {error}
        </div>
      )}

      {success && (
        <div className="success-banner">
          {success}
        </div>
      )}

      <section className="content-card report-filter-card">
        <div className="section-heading">
          <div>
            <h2>Período del reporte</h2>
            <p>
              Selecciona un rango de fechas. Si dejas los campos vacíos,
              se incluirá todo el historial disponible.
            </p>
          </div>
        </div>

        <div className="report-date-grid">
          <div className="request-field">
            <label htmlFor="report-date-from">
              Desde
            </label>
            <input
              id="report-date-from"
              type="date"
              value={dateFrom}
              onChange={(event) =>
                setDateFrom(event.target.value)
              }
            />
          </div>

          <div className="request-field">
            <label htmlFor="report-date-to">
              Hasta
            </label>
            <input
              id="report-date-to"
              type="date"
              value={dateTo}
              onChange={(event) =>
                setDateTo(event.target.value)
              }
            />
          </div>

          <div className="report-filter-action">
            <button
              type="button"
              className="secondary-button"
              onClick={() => {
                setDateFrom("");
                setDateTo("");
              }}
            >
              Limpiar fechas
            </button>
          </div>
        </div>
      </section>

      <div className="reports-grid">
        {reports.map((report) => (
          <section className="content-card report-card" key={report.id}>
            <div className="report-card-icon" aria-hidden="true">
              PDF
            </div>

            <div className="report-card-content">
              <h2>{report.title}</h2>
              <p>{report.description}</p>

              <button
                type="button"
                className="primary-action-button report-download-button"
                onClick={() => void handleDownload(report)}
                disabled={downloading !== null}
              >
                {downloading === report.id
                  ? "Generando PDF..."
                  : "Generar y descargar PDF"}
              </button>
            </div>
          </section>
        ))}
      </div>

      {reports.length === 0 && (
        <section className="content-card empty-state">
          <h3>No hay reportes disponibles</h3>
          <p>
            Tu cuenta no tiene permisos para consultar estos reportes.
          </p>
        </section>
      )}
    </div>
  );
}
