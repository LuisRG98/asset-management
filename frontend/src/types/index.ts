
export type User = {
  id: string;
  full_name: string;
  email: string;
  is_active: boolean;
  must_change_password: boolean;
  roles: string[];
};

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
