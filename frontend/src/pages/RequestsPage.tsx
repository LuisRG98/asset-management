
import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";

import { api } from "../services/api";

import type {
  Material,
  MaterialDelivery,
  MaterialRequest,
  ConsolidatedRequest,
  RequestItemInput,
} from "../types";

type Props = {
  materials: Material[];
  roles: string[];
};

type DraftItem = {
  material_id: string;
  quantity_requested: string;
  notes: string;
};

function formatDate(value: string) {
  return new Date(value).toLocaleString("es-BO", {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

function statusLabel(status: string) {
  const labels: Record<string, string> = {
    PENDING_SECRETARY: "Pendiente de Secretaría",
    IN_CONSOLIDATION: "En consolidación",
    CONSOLIDATED: "Consolidada",
    CORRECTION_REQUESTED: "Requiere corrección",
    PENDING_APPROVAL: "Pendiente de supervisión",
    APPROVED: "Aprobada",
    REJECTED: "Rechazada",
    PARTIALLY_DELIVERED: "Entrega parcial",
    DELIVERED: "Entregada",
    CANCELLED: "Cancelada",
  };

  return labels[status] ?? status;
}

function statusClass(status: string) {
  if (status === "REJECTED" || status === "CANCELLED") {
    return "warning";
  }

  if (status === "DELIVERED" || status === "APPROVED") {
    return "success";
  }

  return "neutral";
}

export default function RequestsPage({ materials, roles }: Props) {
  const isSecretary =
    roles.includes("SECRETARY") && !roles.includes("WAREHOUSE");

  const isSupervisor =
    roles.includes("SUPERVISOR") && !roles.includes("WAREHOUSE");

  const isWarehouse =
    roles.includes("WAREHOUSE") || roles.includes("ADMIN");

  const [myRequests, setMyRequests] = useState<MaterialRequest[]>([]);
  const [secretaryInbox, setSecretaryInbox] = useState<MaterialRequest[]>([]);
  const [pendingConsolidations, setPendingConsolidations] = useState<
    ConsolidatedRequest[]
  >([]);
  const [warehouseRequests, setWarehouseRequests] = useState<
    MaterialRequest[]
  >([]);

  const [purpose, setPurpose] = useState("");
  const [draftItems, setDraftItems] = useState<DraftItem[]>([
    {
      material_id: "",
      quantity_requested: "1",
      notes: "",
    },
  ]);

  const [selectedRequests, setSelectedRequests] = useState<string[]>([]);
  const [consolidationPurpose, setConsolidationPurpose] = useState("");

  const [rejectionReasons, setRejectionReasons] = useState<
    Record<string, string>
  >({});

  const [deliveryQuantities, setDeliveryQuantities] = useState<
    Record<string, string>
  >({});

  const [deliveryNotes, setDeliveryNotes] = useState<
    Record<string, string>
  >({});

  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const loadRequests = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      const [
        mine,
        secretaryRequests,
        supervisorRequests,
        warehouse,
      ] = await Promise.all([
        api.getMyRequests(),
        isSecretary
          ? api.getSecretaryInbox()
          : Promise.resolve([]),
        isSupervisor
          ? api.getPendingConsolidations()
          : Promise.resolve([]),
        isWarehouse
          ? api.getWarehouseRequests()
          : Promise.resolve([]),
      ]);

      setMyRequests(mine);
      setSecretaryInbox(secretaryRequests);
      setPendingConsolidations(supervisorRequests);
      setWarehouseRequests(warehouse);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "No se pudieron cargar las solicitudes.",
      );
    } finally {
      setLoading(false);
    }
  }, [isSecretary, isSupervisor, isWarehouse]);

  useEffect(() => {
    void loadRequests();
  }, [loadRequests]);

  function updateDraftItem(
    index: number,
    field: keyof DraftItem,
    value: string,
  ) {
    setDraftItems((current) =>
      current.map((item, itemIndex) =>
        itemIndex === index
          ? { ...item, [field]: value }
          : item,
      ),
    );
  }

  function addDraftItem() {
    setDraftItems((current) => [
      ...current,
      {
        material_id: "",
        quantity_requested: "1",
        notes: "",
      },
    ]);
  }

  function removeDraftItem(index: number) {
    setDraftItems((current) =>
      current.filter((_, itemIndex) => itemIndex !== index),
    );
  }

  async function submitRequest(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setSuccess("");

    if (purpose.trim().length < 5) {
      setError("Explica el motivo de la solicitud.");
      return;
    }

    const invalidItem = draftItems.some(
      (item) =>
        !item.material_id ||
        !Number.isFinite(Number(item.quantity_requested)) ||
        Number(item.quantity_requested) <= 0,
    );

    if (invalidItem) {
      setError(
        "Selecciona un material e indica una cantidad válida en cada fila.",
      );
      return;
    }

    const materialIds = draftItems.map((item) => item.material_id);

    if (new Set(materialIds).size !== materialIds.length) {
      setError("No puedes agregar el mismo material más de una vez.");
      return;
    }

    const items: RequestItemInput[] = draftItems.map((item) => ({
      material_id: item.material_id,
      quantity_requested: Number(item.quantity_requested),
      notes: item.notes.trim() || null,
    }));

    setSubmitting(true);

    try {
      await api.createMaterialRequest({
        purpose: purpose.trim(),
        items,
      });

      setPurpose("");
      setDraftItems([
        {
          material_id: "",
          quantity_requested: "1",
          notes: "",
        },
      ]);

      setSuccess(
        "Solicitud enviada a Secretaría. Todavía no ha sido enviada a Supervisión ni a Almacenes.",
      );

      await loadRequests();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "No se pudo crear la solicitud.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  function toggleSelectedRequest(requestId: string) {
    setSelectedRequests((current) =>
      current.includes(requestId)
        ? current.filter((id) => id !== requestId)
        : [...current, requestId],
    );
  }

  async function submitConsolidation(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setSuccess("");

    if (selectedRequests.length === 0) {
      setError("Selecciona al menos una solicitud para consolidar.");
      return;
    }

    if (consolidationPurpose.trim().length < 5) {
      setError("Describe el motivo de esta consolidación.");
      return;
    }

    setSubmitting(true);

    try {
      await api.createConsolidation({
        request_ids: selectedRequests,
        purpose: consolidationPurpose.trim(),
      });

      setSelectedRequests([]);
      setConsolidationPurpose("");

      setSuccess(
        "Consolidación creada y enviada al supervisor correspondiente.",
      );

      await loadRequests();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "No se pudo crear la consolidación.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  async function decideConsolidation(
    consolidation: ConsolidatedRequest,
    decision: "APPROVE" | "REJECT",
  ) {
    const reason = rejectionReasons[consolidation.id]?.trim();

    if (decision === "REJECT" && (!reason || reason.length < 3)) {
      setError("Debes indicar el motivo del rechazo.");
      return;
    }

    setError("");
    setSuccess("");
    setSubmitting(true);

    try {
      await api.decideConsolidation(
        consolidation.id,
        {
          decision,
          rejection_reason:
            decision === "REJECT" ? reason : undefined,
        },
      );

      setSuccess(
        decision === "APPROVE"
          ? "Consolidación aprobada. Las solicitudes ya pueden aparecer en Almacenes."
          : "Consolidación rechazada. Se registró el motivo del rechazo.",
      );

      await loadRequests();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "No se pudo procesar la consolidación.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  async function submitDelivery(request: MaterialRequest) {
    setError("");
    setSuccess("");

    const items = request.items
      .map((item) => ({
        request_item_id: item.id,
        quantity_delivered: Number(
          deliveryQuantities[item.id] ?? "0",
        ),
      }))
      .filter((item) => item.quantity_delivered > 0);

    if (items.length === 0) {
      setError("Indica al menos una cantidad para entregar.");
      return;
    }

    const data: MaterialDelivery = {
      items,
      notes: deliveryNotes[request.id]?.trim() || undefined,
    };

    setSubmitting(true);

    try {
      await api.registerMaterialDelivery(request.id, data);

      setDeliveryQuantities({});
      setDeliveryNotes((current) => ({
        ...current,
        [request.id]: "",
      }));

      setSuccess(
        "Entrega registrada correctamente y el inventario fue actualizado.",
      );

      await loadRequests();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "No se pudo registrar la entrega.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div>
      <div className="page-heading">
        <div>
          <p className="eyebrow">GESTIÓN DE MATERIALES</p>
          <h1>Solicitudes</h1>
          <p className="page-subtitle">
            Solicitudes individuales, consolidaciones, aprobaciones y entregas.
          </p>
        </div>

        <button
          type="button"
          className="secondary-button"
          onClick={() => void loadRequests()}
          disabled={loading}
        >
          Actualizar
        </button>
      </div>

      {error && <div className="error-banner">{error}</div>}
      {success && <div className="info-banner">{success}</div>}

      {/* CREAR SOLICITUD INDIVIDUAL */}

      <section className="content-card request-section">
        <div className="section-heading">
          <div>
            <h2>Nueva solicitud</h2>
            <p>
              Tu solicitud será enviada primero a Secretaría.
            </p>
          </div>
        </div>

        <form onSubmit={submitRequest}>
          <label className="field-label" htmlFor="request-purpose">
            Motivo de la solicitud
          </label>

          <textarea
            id="request-purpose"
            className="request-textarea"
            value={purpose}
            onChange={(event) => setPurpose(event.target.value)}
            placeholder="Describe para qué necesitas estos materiales..."
            minLength={5}
            maxLength={2000}
            required
          />

          <div className="request-items-heading">
            <strong>Materiales solicitados</strong>
            <span>{draftItems.length} artículos</span>
          </div>

          {draftItems.map((item, index) => {
            const selectedIds = draftItems
              .filter((_, itemIndex) => itemIndex !== index)
              .map((draft) => draft.material_id);

            return (
              <div className="request-draft-row" key={index}>
                <div className="request-field material-field">
                  <label>Material</label>
                  <select
                    value={item.material_id}
                    onChange={(event) =>
                      updateDraftItem(
                        index,
                        "material_id",
                        event.target.value,
                      )
                    }
                    required
                  >
                    <option value="">Selecciona un material</option>
                    {materials
                      .filter(
                        (material) =>
                          material.is_active &&
                          !selectedIds.includes(material.id),
                      )
                      .map((material) => (
                        <option key={material.id} value={material.id}>
                          {material.code} — {material.name}
                        </option>
                      ))}
                  </select>
                </div>

                <div className="request-field quantity-field">
                  <label>Cantidad</label>
                  <input
                    type="number"
                    min="0.01"
                    step="0.01"
                    value={item.quantity_requested}
                    onChange={(event) =>
                      updateDraftItem(
                        index,
                        "quantity_requested",
                        event.target.value,
                      )
                    }
                    required
                  />
                </div>

                <div className="request-field notes-field">
                  <label>Observación (opcional)</label>
                  <input
                    type="text"
                    maxLength={1000}
                    value={item.notes}
                    onChange={(event) =>
                      updateDraftItem(index, "notes", event.target.value)
                    }
                    placeholder="Detalle adicional"
                  />
                </div>

                <button
                  type="button"
                  className="remove-item-button"
                  onClick={() => removeDraftItem(index)}
                  disabled={draftItems.length === 1}
                  title="Eliminar material"
                >
                  ×
                </button>
              </div>
            );
          })}

          <div className="request-form-actions">
            <button
              type="button"
              className="secondary-button"
              onClick={addDraftItem}
              disabled={draftItems.length >= 50}
            >
              + Agregar material
            </button>

            <button
              type="submit"
              className="primary-action-button"
              disabled={submitting || materials.length === 0}
            >
              {submitting ? "Enviando..." : "Enviar a Secretaría"}
            </button>
          </div>

          {materials.length === 0 && (
            <p className="field-help">
              No hay materiales activos disponibles para solicitar.
            </p>
          )}
        </form>
      </section>

      {/* HISTORIAL PERSONAL */}

      <section className="content-card request-section">
        <div className="section-heading">
          <div>
            <h2>Mis solicitudes</h2>
            <p>Consulta el estado de las solicitudes que has creado.</p>
          </div>
          <span className="count-badge">{myRequests.length}</span>
        </div>

        {loading ? (
          <div className="info-banner">Cargando solicitudes...</div>
        ) : myRequests.length === 0 ? (
          <div className="empty-state">
            <h3>Aún no tienes solicitudes</h3>
            <p>Cuando envíes una solicitud aparecerá en esta sección.</p>
          </div>
        ) : (
          <div className="request-list">
            {myRequests.map((request) => (
              <article className="request-card" key={request.id}>
                <div className="request-card-header">
                  <div>
                    <strong>
                      Solicitud #{request.id.slice(0, 8).toUpperCase()}
                    </strong>
                    <p>{formatDate(request.created_at)}</p>
                  </div>
                  <span className={`status-pill ${statusClass(request.status)}`}>
                    {statusLabel(request.status)}
                  </span>
                </div>

                <p className="request-purpose">{request.purpose}</p>

                <div className="table-wrapper">
                  <table>
                    <thead>
                      <tr>
                        <th>Material</th>
                        <th>Solicitado</th>
                        <th>Aprobado</th>
                        <th>Entregado</th>
                      </tr>
                    </thead>
                    <tbody>
                      {request.items.map((item) => (
                        <tr key={item.id}>
                          <td>
                            <strong>{item.material_name}</strong>
                            <div className="field-help">
                              {item.material_code}
                            </div>
                          </td>
                          <td>{item.quantity_requested} {item.unit}</td>
                          <td>
                            {item.quantity_approved ?? "Pendiente"}
                          </td>
                          <td>{item.quantity_delivered} {item.unit}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                {request.approved_by_name && (
                  <p className="field-help">
                    Procesada por: {request.approved_by_name}
                  </p>
                )}

                {request.rejection_reason && (
                  <div className="error-banner">
                    Motivo del rechazo: {request.rejection_reason}
                  </div>
                )}
              </article>
            ))}
          </div>
        )}
      </section>

      {/* BANDEJA DE SECRETARÍA */}

      {isSecretary && (
        <section className="content-card request-section">
          <div className="section-heading">
            <div>
              <h2>Bandeja de Secretaría</h2>
              <p>
                Selecciona solicitudes de los usuarios asignados a tu Secretaría.
              </p>
            </div>
            <span className="count-badge">{secretaryInbox.length}</span>
          </div>

          {secretaryInbox.length === 0 ? (
            <div className="empty-state">
              <h3>No hay solicitudes pendientes</h3>
              <p>
                Las nuevas solicitudes asignadas a tu Secretaría aparecerán aquí.
              </p>
            </div>
          ) : (
            <>
              <form onSubmit={submitConsolidation}>
                <div className="request-list">
                  {secretaryInbox.map((request) => (
                    <article className="request-card" key={request.id}>
                      <div className="request-card-header">
                        <div>
                          <label className="consolidation-select">
                            <input
                              type="checkbox"
                              checked={selectedRequests.includes(request.id)}
                              onChange={() =>
                                toggleSelectedRequest(request.id)
                              }
                            />
                            <strong>{request.requester_name}</strong>
                          </label>
                          <p>
                            Solicitud #{request.id.slice(0, 8).toUpperCase()}
                            {" · "}
                            {formatDate(request.created_at)}
                          </p>
                        </div>
                        <span className="status-pill neutral">
                          Pendiente
                        </span>
                      </div>

                      <p className="request-purpose">{request.purpose}</p>

                      <ul className="request-material-list">
                        {request.items.map((item) => (
                          <li key={item.id}>
                            <span>
                              {item.material_name} ({item.material_code})
                            </span>
                            <strong>
                              {item.quantity_requested} {item.unit}
                            </strong>
                          </li>
                        ))}
                      </ul>
                    </article>
                  ))}
                </div>

                <div className="request-field consolidation-purpose">
                  <label htmlFor="consolidation-purpose">
                    Motivo o referencia de la consolidación
                  </label>
                  <textarea
                    id="consolidation-purpose"
                    className="request-textarea"
                    value={consolidationPurpose}
                    onChange={(event) =>
                      setConsolidationPurpose(event.target.value)
                    }
                    placeholder="Ej. Consolidación de requerimientos de diciembre..."
                    minLength={5}
                    maxLength={2000}
                    required
                  />
                </div>

                <div className="request-form-actions">
                  <span className="field-help">
                    {selectedRequests.length} solicitud(es) seleccionada(s)
                  </span>

                  <button
                    type="submit"
                    className="primary-action-button"
                    disabled={submitting || selectedRequests.length === 0}
                  >
                    {submitting
                      ? "Enviando..."
                      : "Crear y enviar consolidación"}
                  </button>
                </div>
              </form>
            </>
          )}
        </section>
      )}

      {/* BANDEJA DE SUPERVISIÓN */}

      {isSupervisor && (
        <section className="content-card request-section">
          <div className="section-heading">
            <div>
              <h2>Consolidaciones pendientes de aprobación</h2>
              <p>
                Solo se muestran consolidaciones de las Secretarías que tienes asignadas.
              </p>
            </div>
            <span className="count-badge">
              {pendingConsolidations.length}
            </span>
          </div>

          {pendingConsolidations.length === 0 ? (
            <div className="empty-state">
              <h3>No tienes consolidaciones pendientes</h3>
              <p>
                Las consolidaciones enviadas por Secretaría aparecerán aquí.
              </p>
            </div>
          ) : (
            <div className="request-list">
              {pendingConsolidations.map((consolidation) => (
                <article className="request-card" key={consolidation.id}>
                  <div className="request-card-header">
                    <div>
                      <strong>
                        Consolidación #
                        {consolidation.id.slice(0, 8).toUpperCase()}
                      </strong>
                      <p>
                        Secretaría: {consolidation.secretary_name ?? "—"}
                        {" · "}
                        {formatDate(consolidation.created_at)}
                      </p>
                    </div>
                    <span className="status-pill neutral">
                      Pendiente de aprobación
                    </span>
                  </div>

                  <p className="request-purpose">
                    {consolidation.purpose}
                  </p>

                  {consolidation.requests.map((request) => (
                    <div
                      className="consolidated-request-group"
                      key={request.request_id}
                    >
                      <div className="consolidated-request-heading">
                        <strong>{request.requester_name}</strong>
                        <span>
                          Solicitud #{request.request_id.slice(0, 8).toUpperCase()}
                        </span>
                      </div>

                      <div className="table-wrapper">
                        <table>
                          <thead>
                            <tr>
                              <th>Material</th>
                              <th>Código</th>
                              <th>Solicitado</th>
                              <th>Unidad</th>
                            </tr>
                          </thead>
                          <tbody>
                            {request.items.map((item) => (
                              <tr key={item.request_item_id}>
                                <td>{item.material_name}</td>
                                <td>{item.material_code}</td>
                                <td>{item.quantity_requested}</td>
                                <td>{item.unit}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  ))}

                  <div className="request-field">
                    <label>
                      Motivo del rechazo (obligatorio si rechazas)
                    </label>
                    <input
                      type="text"
                      value={rejectionReasons[consolidation.id] ?? ""}
                      onChange={(event) =>
                        setRejectionReasons((current) => ({
                          ...current,
                          [consolidation.id]: event.target.value,
                        }))
                      }
                      placeholder="Explica el motivo del rechazo"
                    />
                  </div>

                  <div className="request-form-actions">
                    <button
                      type="button"
                      className="danger-action-button"
                      onClick={() =>
                        void decideConsolidation(consolidation, "REJECT")
                      }
                      disabled={submitting}
                    >
                      Rechazar consolidación
                    </button>

                    <button
                      type="button"
                      className="primary-action-button"
                      onClick={() =>
                        void decideConsolidation(consolidation, "APPROVE")
                      }
                      disabled={submitting}
                    >
                      Aprobar consolidación
                    </button>
                  </div>
                </article>
              ))}
            </div>
          )}
        </section>
      )}

      {/* BANDEJA DE ALMACENES */}

      {isWarehouse && (
        <section className="content-card request-section">
          <div className="section-heading">
            <div>
              <h2>Solicitudes autorizadas para entregar</h2>
              <p>
                Solo aparecen solicitudes incluidas en consolidaciones aprobadas.
              </p>
            </div>
            <span className="count-badge">
              {warehouseRequests.length}
            </span>
          </div>

          {warehouseRequests.length === 0 ? (
            <div className="empty-state">
              <h3>No hay entregas pendientes</h3>
              <p>
                Cuando Supervisión apruebe una consolidación, sus solicitudes aparecerán aquí.
              </p>
            </div>
          ) : (
            <div className="request-list">
              {warehouseRequests.map((request) => (
                <article className="request-card" key={request.id}>
                  <div className="request-card-header">
                    <div>
                      <strong>{request.requester_name}</strong>
                      <p>
                        Solicitud #{request.id.slice(0, 8).toUpperCase()}
                        {" · "}
                        {formatDate(request.created_at)}
                      </p>
                    </div>
                    <span className={`status-pill ${statusClass(request.status)}`}>
                      {statusLabel(request.status)}
                    </span>
                  </div>

                  <p className="request-purpose">{request.purpose}</p>

                  <div className="table-wrapper">
                    <table>
                      <thead>
                        <tr>
                          <th>Material</th>
                          <th>Aprobado</th>
                          <th>Entregado</th>
                          <th>Pendiente</th>
                          <th>Entregar ahora</th>
                        </tr>
                      </thead>
                      <tbody>
                        {request.items.map((item) => {
                          const approved = item.quantity_approved ?? 0;
                          const remaining = Math.max(
                            0,
                            approved - item.quantity_delivered,
                          );

                          return (
                            <tr key={item.id}>
                              <td>{item.material_name}</td>
                              <td>{approved} {item.unit}</td>
                              <td>{item.quantity_delivered} {item.unit}</td>
                              <td>{remaining} {item.unit}</td>
                              <td>
                                <input
                                  className="delivery-quantity-input"
                                  type="number"
                                  min="0"
                                  max={remaining}
                                  step="0.01"
                                  value={deliveryQuantities[item.id] ?? ""}
                                  onChange={(event) =>
                                    setDeliveryQuantities((current) => ({
                                      ...current,
                                      [item.id]: event.target.value,
                                    }))
                                  }
                                  disabled={remaining <= 0}
                                />
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>

                  <div className="request-field">
                    <label>Observaciones de la entrega (opcional)</label>
                    <input
                      type="text"
                      value={deliveryNotes[request.id] ?? ""}
                      onChange={(event) =>
                        setDeliveryNotes((current) => ({
                          ...current,
                          [request.id]: event.target.value,
                        }))
                      }
                      placeholder="Ej. Primera entrega parcial"
                    />
                  </div>

                  <div className="request-form-actions">
                    <button
                      type="button"
                      className="primary-action-button"
                      onClick={() => void submitDelivery(request)}
                      disabled={submitting}
                    >
                      {submitting ? "Registrando..." : "Registrar entrega"}
                    </button>
                  </div>
                </article>
              ))}
            </div>
          )}
        </section>
      )}
    </div>
  );
}
