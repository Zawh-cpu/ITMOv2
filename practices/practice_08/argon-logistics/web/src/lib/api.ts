import { ApiError, type Product, type ProductInput, type Network, type Order, type DeliveryPlan, type WarehouseBase, type PickupPoint, type Route, type StockLine, type Simulation } from './types';

export async function request<T>(path: string, method = 'GET', body?: unknown, userId?: number): Promise<T> {
  const headers: Record<string, string> = { Accept: 'application/json' };
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (userId !== undefined) headers['X-User-Id'] = String(userId);
  let response: Response;
  try {
    response = await fetch(new URL('/api' + path, window.location.origin), { method, headers, body: body === undefined ? undefined : JSON.stringify(body), cache: 'no-store' });
  } catch {
    throw new ApiError(0, 'network_error', 'Не удалось связаться с сервером. Проверьте соединение и повторите попытку.');
  }
  if (!response.ok) {
    const problem = await response.json().catch(() => ({}));
    throw new ApiError(response.status, problem.code ?? 'request_failed', problem.detail ?? 'Сервер не смог выполнить запрос. Повторите попытку.', problem.errors ?? {}, problem);
  }
  if (response.status === 204) return undefined as T;
  return response.json();
}
type Items = { productId: number; quantity: number }[];
export const api = {
  products: () => request<Product[]>('/products'),
  createProduct: (body: ProductInput) => request<Product>('/products', 'POST', body),
  updateProduct: (id: number, body: ProductInput) => request<Product>(`/products/${id}`, 'PUT', body),
  deleteProduct: (id: number) => request<void>(`/products/${id}`, 'DELETE'),
  network: () => request<Network>('/network'),
  simulation: () => request<Simulation>('/simulation'),
  orders: () => request<Order[]>('/orders'),
  myOrders: (id: number) => request<Order[]>('/me/orders', 'GET', undefined, id),
  createUser: (name: string, email: string) => request<{ id: number; name: string; email: string }>('/users', 'POST', { name, email }),
  plan: (pickupPointId: number, items: Items) => request<DeliveryPlan>('/plans', 'POST', { pickupPointId, items }),
  createOrder: (id: number, pickupPointId: number, items: Items) => request<Order>('/me/orders', 'POST', { pickupPointId, items }, id),
  cancelOrder: (userId: number, id: number) => request<Order>(`/me/orders/${id}/cancel`, 'POST', undefined, userId),
  pickup: (id: number) => request<Order>(`/orders/${id}/pickup`, 'POST'),
  dispatch: (id: number) => request<unknown>(`/shipments/${id}/dispatch`, 'POST'),
  deliver: (id: number) => request<unknown>(`/shipments/${id}/deliver`, 'POST'),
  planReturn: (pickupPointId: number, items: Items) => request<DeliveryPlan>('/return-plans', 'POST', { pickupPointId, items }),
  refuse: (userId: number, id: number, items: Items) => request<Order>(`/me/orders/${id}/returns`, 'POST', { items }, userId),
  dispatchReturn: (id: number) => request<unknown>(`/returns/${id}/dispatch`, 'POST'),
  deliverReturn: (id: number) => request<unknown>(`/returns/${id}/deliver`, 'POST'),
  createWarehouse: (body: Omit<WarehouseBase, 'id' | 'capacity'> & { capacity?: number }) => request<WarehouseBase>('/warehouses', 'POST', body),
  updateWarehouse: (id: number, body: { name: string; address: string; capacity: number }) => request<WarehouseBase>(`/warehouses/${id}`, 'PUT', body),
  deleteWarehouse: (id: number) => request<void>(`/warehouses/${id}`, 'DELETE'),
  moveWarehouse: (id: number, x: number, y: number) => request<WarehouseBase>(`/warehouses/${id}/position`, 'PUT', { x, y }),
  createPickupPoint: (body: Omit<PickupPoint, 'id'>) => request<PickupPoint>('/pickup-points', 'POST', body),
  updatePickupPoint: (id: number, body: { name: string; address: string; isActive: boolean }) => request<PickupPoint>(`/pickup-points/${id}`, 'PUT', body),
  deletePickupPoint: (id: number) => request<void>(`/pickup-points/${id}`, 'DELETE'),
  movePickupPoint: (id: number, x: number, y: number) => request<PickupPoint>(`/pickup-points/${id}/position`, 'PUT', { x, y }),
  createRoute: (fromWarehouseId: number, toWarehouseId: number, minutes: number, bidirectional: boolean) => request<Route>('/routes', 'POST', { fromWarehouseId, toWarehouseId, minutes, bidirectional }),
  updateRoute: (id: number, minutes: number) => request<Route>(`/routes/${id}`, 'PUT', { minutes }),
  deleteRoute: (id: number) => request<void>(`/routes/${id}`, 'DELETE'),
  putLink: (point: number, warehouse: number, minutes: number) => request<unknown>(`/pickup-points/${point}/links/${warehouse}`, 'PUT', { minutes }),
  deleteLink: (point: number, warehouse: number) => request<void>(`/pickup-points/${point}/links/${warehouse}`, 'DELETE'),
  stock: (id: number) => request<StockLine[]>(`/warehouses/${id}/stock`),
  addStock: (id: number, productId: number, quantity: number) => request<StockLine>(`/warehouses/${id}/stock`, 'POST', { productId, quantity }),
  setStock: (id: number, product: number, quantity: number) => request<StockLine>(`/warehouses/${id}/stock/${product}`, 'PUT', { quantity }),
  removeStock: (id: number, product: number) => request<void>(`/warehouses/${id}/stock/${product}`, 'DELETE'),
};
export function describeError(error: unknown, _products?: Product[]): string {
  if (error instanceof ApiError) return error.message;
  return 'Не удалось выполнить действие. Повторите попытку.';
}
