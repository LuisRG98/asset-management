
export type User = {
  id: string;
  full_name: string;
  email: string;
  is_active: boolean;
  must_change_password: boolean;
  is_available_for_approvals?: boolean;
  roles: string[];
  primary_supervisor_id?: string | null;
  alternate_supervisor_id?: string | null;
  secretary_id?: string | null;
  created_at?: string;
  updated_at?: string;
};

export type UserCreated = User & {
  temporary_password: string;
};

export type UserCreatePayload = {
  full_name: string;
  email: string;
  roles: string[];
  primary_supervisor_id: string | null;
  alternate_supervisor_id: string | null;
  secretary_id: string | null;
};

export type UserUpdatePayload = Partial<UserCreatePayload>;

export type InventoryItem = {
  material_id: string;
  material_code: string;
  material_name: string;
  unit: string;
  quantity: number;
  min_quantity: number;
  low_stock: boolean;
  is_active: boolean;
};

export type Material = {
  id: string;
  code: string;
  name: string;
  description: string | null;
  unit: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
  quantity: number;
  min_quantity: number;
  low_stock: boolean;
};

export type LoginResponse = {
  access_token: string;
  token_type: string;
  must_change_password: boolean;
};

export type ApiError = {
  detail?: string;
};

export type RequestItemInput = {
  material_id: string;
  quantity_requested: number;
  notes?: string | null;
};

export type MaterialRequestCreate = {
  purpose: string;
  items: RequestItemInput[];
};

export type RequestItem = {
  id: string;
  material_id: string;
  material_code: string;
  material_name: string;
  unit: string;
  quantity_requested: number;
  quantity_approved: number | null;
  quantity_delivered: number;
  notes: string | null;
};

export type MaterialRequest = {
  id: string;
  requester_id: string;
  requester_name: string;
  primary_supervisor_id: string | null;
  alternate_supervisor_id: string | null;
  approved_by_id: string | null;
  approved_by_name: string | null;
  status: string;
  purpose: string;
  rejection_reason: string | null;
  created_at: string;
  approved_at: string | null;
  items: RequestItem[];
};

export type RequestDecision = {
  decision: "APPROVE" | "REJECT";
  rejection_reason?: string;
};

export type MaterialDelivery = {
  items: {
    request_item_id: string;
    quantity_delivered: number;
  }[];
  notes?: string;
};

export type ConsolidatedRequestItem = {
  request_item_id: string;
  material_id: string;
  material_code: string;
  material_name: string;
  unit: string;
  quantity_requested: number;
  quantity_approved: number | null;
  quantity_delivered: number;
  notes: string | null;
};

export type ConsolidatedRequestGroup = {
  request_id: string;
  requester_id: string;
  requester_name: string;
  purpose: string;
  created_at: string;
  items: ConsolidatedRequestItem[];
};

export type ConsolidatedRequest = {
  id: string;
  secretary_id: string;
  secretary_name: string | null;
  primary_supervisor_id: string | null;
  alternate_supervisor_id: string | null;
  approved_by_id: string | null;
  approved_by_name: string | null;
  status: string;
  purpose: string;
  rejection_reason: string | null;
  correction_reason: string | null;
  created_at: string;
  approved_at: string | null;
  requests: ConsolidatedRequestGroup[];
};

export type ConsolidatedRequestCreate = {
  request_ids: string[];
  purpose: string;
};

export type ConsolidatedRequestDecision = {
  decision: "APPROVE" | "REJECT";
  rejection_reason?: string;
};

export type Page =
  | "dashboard"
  | "inventory"
  | "materials"
  | "requests"
  | "users"
  | "reports";
