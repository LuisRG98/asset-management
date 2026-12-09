
import { useEffect, useMemo, useState } from "react";

import { api } from "../services/api";

type ReportsPageProps = {
  roles: string[];
};

type ReportDefinition = {
  id: string;
  title: string;
  description: string;
  dataEndpoint: string;
  pdfEndpoint: string;
  usesDates: boolean;
};

type ReportData = {
  report_key: string;
  title: string;
  generated_at: string;
  generated_by: string;
  date_from: string | null;
  date_to: string | null;
  total_records: number;
  summary: {
    requested: string;
    approved: string;
    delivered: string;
  };
  columns: {
    key: string;
    label: string;
  }[];
  rows: Record<string, string>[];
};

function formatPeriod(from: string, to: string) {
  if (!from && !to) {
    return "Todo el historial disponible";
  }

  return `${from || "Inicio"} al ${to || "Actualidad"}`;
}

export default function ReportsPage({ roles }: ReportsPageProps) {
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");

  const [selectedReportId, setSelectedReportId] = useState("");
  const [reportData, setReportData] = useState<ReportData | null>(null);

  const [loading, setLoading] = useState(false);
  const [downloading, setDownloading] = useState(false);

  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const isAdmin = roles.includes("ADMIN");
  const isSecretary = roles.includes("SECRETARY");
  const isSupervisor = roles.includes("SUPERVISOR");
  const isWarehouse = roles.includes("WAREHOUSE");

  const reports: ReportDefinition[] = useMemo(
    () => [
      {
        id: "my-requests",
        title: "Mis solicitudes",
        description:
          "Consulta tus solicitudes, estados, materiales y cantidades.",
        dataEndpoint: "/reports/my-requests/data",
        pdfEndpoint: "/reports/my-requests/pdf",
        usesDates: true,
      },
      ...(isSecretary || isAdmin
        ? [
            {
              id: "secretary-consolidations",
              title: "Consolidaciones de Secretaría",
              description:
                "Consulta las consolidaciones gestionadas, solicitantes y materiales.",
              dataEndpoint:
                "/reports/secretary/consolidations/data",
              pdfEndpoint:
                "/reports/secretary/consolidations/pdf",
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
                "Consulta las consolidaciones que aprobaste y sus detalles.",
              dataEndpoint:
                "/reports/supervisor/consolidations/data",
              pdfEndpoint:
                "/reports/supervisor/consolidations/pdf",
              usesDates: true,
            },
          ]
        : []),
      ...(isWarehouse || isAdmin
        ? [
            {
              id: "warehouse-inventory",
              title: "Existencias de almacén",
              description:
                "Consulta las existencias actuales y alertas de stock.",
              dataEndpoint:
                "/reports/warehouse/inventory/data",
              pdfEndpoint:
                "/reports/warehouse/inventory/pdf",
              usesDates: false,
            },
            {
              id: "warehouse-deliveries",
              title: "Materiales entregados",
              description:
                "Consulta las entregas realizadas y el stock restante.",
              dataEndpoint:
                "/reports/warehouse/deliveries/data",
              pdfEndpoint:
                "/reports/warehouse/deliveries/pdf",
              usesDates: true,
            },
          ]
        : []),
    ],
    [isAdmin, isSecretary, isSupervisor, isWarehouse],
  );

  const selectedReport = reports.find(
    (report) => report.id === selectedReportId,
  );

  useEffect(() => {
    if (
      !selectedReportId ||
      !reports.some((report) => report.id === selectedReportId)
    ) {
      setSelectedReportId(reports[0]?.id ?? "");
      setReportData(null);
    }
  }, [reports, selectedReportId]);

  async function handleConsult() {
    if (!selectedReport) {
      setError("Selecciona un tipo de reporte.");
      return;
    }

    if (
      selectedReport.usesDates &&
      dateFrom &&
      dateTo &&
      dateFrom > dateTo
    ) {
      setError(
        "La fecha inicial no puede ser posterior a la fecha final.",
      );
      return;
    }

    setLoading(true);
    setError("");
    setSuccess("");
    setReportData(null);

    try {
      const result = await api.getReportData(
        selectedReport.dataEndpoint,
        selectedReport.usesDates ? dateFrom || undefined : undefined,
        selectedReport.usesDates ? dateTo || undefined : undefined,
      );

      setReportData(result);
      setSuccess("Reporte consultado correctamente.");
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "No se pudo consultar el reporte.",
      );
    } finally {
      setLoading(false);
    }
  }

  async function handleDownloadPdf() {
    if (!selectedReport) return;

    if (!reportData) {
      setError("Primero debes consultar el reporte.");
      return;
    }

    setDownloading(true);
    setError("");
    setSuccess("");

    try {
      await api.downloadReport(
        selectedReport.pdfEndpoint,
        selectedReport.usesDates ? dateFrom || undefined : undefined,
        selectedReport.usesDates ? dateTo || undefined : undefined,
      );

      setSuccess("El PDF se generó correctamente.");
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "No se pudo generar el PDF.",
      );
    } finally {
      setDownloading(false);
    }
  }

  function handlePrint() {
    if (!reportData) {
      setError("Primero debes consultar el reporte.");
      return;
    }

    window.print();
  }

  function handleClearFilters() {
    setDateFrom("");
    setDateTo("");
    setReportData(null);
    setError("");
    setSuccess("");
  }

  return (
    <div className="reports-page">
      <div className="page-heading no-print">
        <div>
          <p className="eyebrow">INFORMACIÓN Y CONTROL</p>
          <h1>Reportes</h1>
          <p className="page-subtitle">
            Consulta, filtra, imprime y descarga información del sistema.
          </p>
        </div>
      </div>

      {error && (
        <div className="error-banner no-print">
          {error}
        </div>
      )}

      {success && (
        <div className="success-banner no-print">
          {success}
        </div>
      )}

      <section className="content-card report-filter-card no-print">
        <div className="section-heading">
          <div>
            <h2>Configuración del reporte</h2>
            <p>
              Selecciona el informe y el período que deseas consultar.
            </p>
          </div>
        </div>

        <div className="report-controls-grid">
          <div className="request-field">
            <label htmlFor="report-type">
              Tipo de reporte
            </label>

            <select
              id="report-type"
              value={selectedReportId}
              onChange={(event) => {
                setSelectedReportId(event.target.value);
                setReportData(null);
                setError("");
                setSuccess("");
              }}
            >
              {reports.map((report) => (
                <option key={report.id} value={report.id}>
                  {report.title}
                </option>
              ))}
            </select>
          </div>

          <div className="request-field">
            <label htmlFor="report-date-from">
              Desde
            </label>
            <input
              id="report-date-from"
              type="date"
              value={dateFrom}
              onChange={(event) => {
                setDateFrom(event.target.value);
                setReportData(null);
              }}
              disabled={!selectedReport?.usesDates}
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
              onChange={(event) => {
                setDateTo(event.target.value);
                setReportData(null);
              }}
              disabled={!selectedReport?.usesDates}
            />
          </div>
        </div>

        {selectedReport && (
          <p className="report-description">
            {selectedReport.description}
          </p>
        )}

        {!selectedReport?.usesDates && (
          <p className="field-help">
            Este informe muestra las existencias actuales del inventario.
            No utiliza un rango histórico de fechas.
          </p>
        )}

        <div className="report-toolbar">
          <button
            type="button"
            className="secondary-button"
            onClick={handleClearFilters}
          >
            Limpiar filtros
          </button>

          <button
            type="button"
            className="primary-action-button"
            onClick={() => void handleConsult()}
            disabled={loading || !selectedReport}
          >
            {loading ? "Consultando..." : "Consultar reporte"}
          </button>
        </div>
      </section>

      {reportData && (
        <section className="reports-print-area">
          <div className="report-document-heading">
            <div>
              <p className="eyebrow">ASSETFLOW · INFORME</p>
              <h2>{reportData.title}</h2>
              <p>
                Responsable: {reportData.generated_by}
              </p>
              <p>
                Período: {formatPeriod(
                  reportData.date_from ?? "",
                  reportData.date_to ?? "",
                )}
              </p>
              <p>
                Generado: {reportData.generated_at}
              </p>
            </div>

            <div className="report-document-mark">
              AF
            </div>
          </div>

          <div className="report-summary-grid">
            <article className="report-summary-card">
              <span>Registros</span>
              <strong>{reportData.total_records}</strong>
            </article>

            <article className="report-summary-card">
              <span>Cantidad solicitada</span>
              <strong>{reportData.summary.requested}</strong>
            </article>

            <article className="report-summary-card">
              <span>Cantidad aprobada</span>
              <strong>{reportData.summary.approved}</strong>
            </article>

            <article className="report-summary-card">
              <span>Cantidad entregada</span>
              <strong>{reportData.summary.delivered}</strong>
            </article>
          </div>

          <div className="report-table-heading">
            <div>
              <h3>Detalle del reporte</h3>
              <p>
                {reportData.total_records} registro(s) encontrados.
              </p>
            </div>

            <div className="report-print-actions no-print">
              <button
                type="button"
                className="secondary-button"
                onClick={handlePrint}
              >
                Imprimir reporte
              </button>

              <button
                type="button"
                className="primary-action-button"
                onClick={() => void handleDownloadPdf()}
                disabled={downloading}
              >
                {downloading ? "Generando PDF..." : "Descargar PDF"}
              </button>
            </div>
          </div>

          <div className="report-digital-table-wrapper">
            <table className="report-digital-table">
              <thead>
                <tr>
                  {reportData.columns.map((column) => (
                    <th key={column.key}>
                      {column.label}
                    </th>
                  ))}
                </tr>
              </thead>

              <tbody>
                {reportData.rows.length === 0 ? (
                  <tr>
                    <td
                      colSpan={reportData.columns.length}
                      className="report-empty-cell"
                    >
                      No existen registros para el período seleccionado.
                    </td>
                  </tr>
                ) : (
                  reportData.rows.map((row, index) => (
                    <tr key={`${reportData.report_key}-${index}`}>
                      {reportData.columns.map((column) => (
                        <td key={column.key}>
                          {column.key === "status" ? (
                            <span className="report-status">
                              {row[column.key] || "—"}
                            </span>
                          ) : (
                            row[column.key] || "—"
                          )}
                        </td>
                      ))}
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>

          <div className="report-document-footer">
            <span>AssetFlow · Sistema de gestión de materiales</span>
            <span>Documento generado digitalmente</span>
          </div>
        </section>
      )}

      {!reportData && !loading && (
        <section className="content-card report-empty-state no-print">
          <div className="report-empty-icon">▤</div>
          <h3>Consulta un reporte</h3>
          <p>
            Selecciona el tipo de informe, define el período y presiona
            “Consultar reporte” para visualizar los resultados.
          </p>
        </section>
      )}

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
