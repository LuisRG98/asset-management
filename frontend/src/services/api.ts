
import type {
  InventoryItem,
  LoginResponse,
  Material,
  User,
  UserCreated,
  UserCreatePayload,
  UserUpdatePayload,
  MaterialDelivery,
  MaterialRequest,
  MaterialRequestCreate,
  RequestDecision,
} from "../types";

const API_URL = (
  import.meta.env.VITE_API_URL || "http://127.0.0.1:8000/api/v1"
).replace(/\/+$/, "");

async function request<T>(
  endpoint: string,
  options: RequestInit = {},
): Promise<T> {
  const token = sessionStorage.getItem("access_token");

  let response: Response;

  try {
    response = await fetch(`${API_URL}${endpoint}`, {
      ...options,
      headers: {
        ...(options.body
          ? { "Content-Type": "application/json" }
          : {}),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...options.headers,
      },
    });
  } catch {
    throw new Error(
      `No se pudo conectar con el servidor (${API_URL}). Verifica que FastAPI esté ejecutándose.`,
    );
  }

  if (!response.ok) {
    let message = `Error HTTP ${response.status}`;

    try {
      const data = await response.json();

      message =
        typeof data.detail === "string"
          ? data.detail
          : JSON.stringify(data.detail ?? data);
    } catch {
      // La respuesta no contiene JSON.
    }

    throw new Error(message);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return response.json() as Promise<T>;
}


async function downloadPdf(
  endpoint: string,
  dateFrom?: string,
  dateTo?: string,
): Promise<void> {
  const token = sessionStorage.getItem("access_token");

  const query = new URLSearchParams();

  if (dateFrom) query.set("date_from", dateFrom);
  if (dateTo) query.set("date_to", dateTo);

  const queryString = query.toString();
  const url = `${API_URL}${endpoint}${
    queryString ? `?${queryString}` : ""
  }`;

  const response = await fetch(url, {
    method: "GET",
    headers: token
      ? { Authorization: `Bearer ${token}` }
      : {},
  });

  if (!response.ok) {
    let message = `Error HTTP ${response.status}`;

    try {
      const data = await response.json();
      message =
        typeof data.detail === "string"
          ? data.detail
          : JSON.stringify(data.detail ?? data);
    } catch {
      // La respuesta no contenía JSON.
    }

    throw new Error(message);
  }

  const blob = await response.blob();
  const objectUrl = URL.createObjectURL(blob);

  const filename =
    response.headers
      .get("Content-Disposition")
      ?.match(/filename="?([^"]+)"?/i)?.[1] ??
    "reporte.pdf";

  const link = document.createElement("a");
  link.href = objectUrl;
  link.download = filename;

  document.body.appendChild(link);
  link.click();
  link.remove();

  URL.revokeObjectURL(objectUrl);
}


export const api = {
  // --------------------------------------------------
  // AUTENTICACIÓN
  // --------------------------------------------------

  login(email: string, password: string) {
    return request<LoginResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify({
        email: email.trim().toLowerCase(),
        password,
      }),
    });
  },

  getMe() {
    return request<User>("/auth/me");
  },

  changePassword(currentPassword: string, newPassword: string) {
    return request<{ message: string }>("/auth/change-password", {
      method: "POST",
      body: JSON.stringify({
        current_password: currentPassword,
        new_password: newPassword,
      }),
    });
  },

  // --------------------------------------------------
  // INVENTARIO
  // --------------------------------------------------

  getInventory() {
    return request<InventoryItem[]>("/inventory");
  },

  // --------------------------------------------------
  // MATERIALES
  // --------------------------------------------------

  getMaterials() {
    return request<Material[]>(
      "/materials?is_active=true&skip=0&limit=100",
    );
  },

  createMaterial(data: {
    code: string;
    name: string;
    description: string | null;
    unit: string;
    initial_quantity: number;
    min_quantity: number;
  }) {
    return request<Material>("/materials", {
      method: "POST",
      body: JSON.stringify(data),
    });
  },

  // --------------------------------------------------
  // USUARIOS
  // --------------------------------------------------

  getUsers(params?: {
    search?: string;
    role?: string;
    active?: boolean;
    limit?: number;
    offset?: number;
  }) {
    const query = new URLSearchParams();

    if (params?.search) query.set("search", params.search);
    if (params?.role) query.set("role", params.role);

    if (params?.active !== undefined) {
      query.set("active", String(params.active));
    }

    query.set("limit", String(params?.limit ?? 100));
    query.set("offset", String(params?.offset ?? 0));

    return request<User[]>(`/users?${query.toString()}`);
  },

  getUser(userId: string) {
    return request<User>(`/users/${userId}`);
  },

  getSupervisors() {
    return request<User[]>("/users/supervisors");
  },

  getSecretaries() {
    return request<User[]>("/users/secretaries");
  },

  createUser(data: UserCreatePayload) {
    return request<UserCreated>("/users", {
      method: "POST",
      body: JSON.stringify(data),
    });
  },

  updateUser(userId: string, data: UserUpdatePayload) {
    return request<User>(`/users/${userId}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    });
  },

  updateUserStatus(userId: string, isActive: boolean) {
    return request<User>(`/users/${userId}/status`, {
      method: "PATCH",
      body: JSON.stringify({
        is_active: isActive,
      }),
    });
  },

  updateApprovalAvailability(
    userId: string,
    isAvailable: boolean,
  ) {
    return request<User>(
      `/users/${userId}/approval-availability`,
      {
        method: "PATCH",
        body: JSON.stringify({
          is_available_for_approvals: isAvailable,
        }),
      },
    );
  },

  // --------------------------------------------------
  // SOLICITUDES DE MATERIALES
  // --------------------------------------------------

  createMaterialRequest(data: MaterialRequestCreate) {
    return request<MaterialRequest>("/material-requests", {
      method: "POST",
      body: JSON.stringify(data),
    });
  },

  getMyRequests() {
    return request<MaterialRequest[]>("/material-requests/mine");
  },

  getPendingApprovals() {
    return request<MaterialRequest[]>(
      "/material-requests/pending-approval",
    );
  },

  decideMaterialRequest(
    requestId: string,
    data: RequestDecision,
  ) {
    return request<MaterialRequest>(
      `/material-requests/${requestId}/decision`,
      {
        method: "PATCH",
        body: JSON.stringify(data),
      },
    );
  },

  getWarehouseRequests() {
    return request<MaterialRequest[]>("/material-requests/warehouse");
  },

  registerMaterialDelivery(
    requestId: string,
    data: MaterialDelivery,
  ) {
    return request<MaterialRequest>(
      `/material-requests/${requestId}/deliveries`,
      {
        method: "POST",
        body: JSON.stringify(data),
      },
    );
  },


  // --------------------------------------------------
  // REPORTES PDF
  // --------------------------------------------------

  downloadReport(
    endpoint: string,
    dateFrom?: string,
    dateTo?: string,
  ) {
    return downloadPdf(endpoint, dateFrom, dateTo);
  },

};
