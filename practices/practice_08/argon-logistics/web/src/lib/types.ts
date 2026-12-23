/** Wire contracts match Contracts/Dtos.cs and Core/Planning/DeliveryPlanner.cs. */
export type Product = { id: number; sku: string; name: string; description: string | null };
export type ProductInput = { sku: string; name: string; description?: string };
export type WarehouseBase = { id: number; name: string; address: string; mapX: number; mapY: number; capacity: number };
export type Warehouse = WarehouseBase & { totalQuantity: number; totalReserved: number; incomingQuantity: number };
export type PickupPoint = { id: number; name: string; address: string; isActive: boolean; mapX: number; mapY: number };
export type Route = { id: number; fromWarehouseId: number; toWarehouseId: number; minutes: number; reverse?: Route | null };
export type PickupLink = { pickupPointId: number; warehouseId: number; warehouseName: string; minutes: number };
export type Network = { warehouses: Warehouse[]; pickupPoints: PickupPoint[]; routes: Route[]; links: PickupLink[] };
export type StockLine = { productId: number; sku: string; name: string; quantity: number; reserved: number; available: number };
export type NodeKey = `w${number}` | `p${number}`;
export const warehouseKey = (id: number): NodeKey => `w${id}`;
export const pickupKey = (id: number): NodeKey => `p${id}`;
export const nodeKey = (type: 'warehouse' | 'pickupPoint', id: number): NodeKey => type === 'warehouse' ? warehouseKey(id) : pickupKey(id);
export type PlanNode = { type: 'warehouse' | 'pickupPoint'; id: number; name: string };
export type PlanLeg = { from: PlanNode; to: PlanNode; minutes: number };
export type PlanItem = { productId: number; sku: string; name: string; quantity: number };
export type PlanShipment = { warehouseId: number; warehouseName: string; totalMinutes: number; route: number[]; legs: PlanLeg[]; items: PlanItem[] };
export type DeliveryPlan = { estimatedMinutes: number; shipments: PlanShipment[] };
export type Shipment = PlanShipment & { id: number; status: 'Planned' | 'Dispatched' | 'Delivered' | 'Cancelled'; dispatchedAt: string | null; estimatedArrivalAt: string | null; deliveredAt: string | null };
export type ReturnShipment = Omit<Shipment, 'status'> & { status: 'Planned' | 'Dispatched' | 'Delivered'; createdAt: string };
export type Order = { id: number; userId: number; pickupPointId: number; pickupPointName: string; status: 'Planned' | 'InTransit' | 'ReadyForPickup' | 'Completed' | 'Cancelled' | 'Returned'; estimatedMinutes: number; createdAt: string; items: (PlanItem & { refusedQuantity: number })[]; shipments: Shipment[]; returns: ReturnShipment[] };
export type Simulation = { enabled: boolean; speedFactor: number; dispatchDelaySeconds: number; serverTime: string };
export const isActiveOrder = (order: Order) => ['Planned', 'InTransit', 'ReadyForPickup'].includes(order.status) || order.returns.some(r => r.status !== 'Delivered');
export class ApiError extends Error {
  constructor(public status: number, public code: string, message: string, public errors: Record<string, string[]> = {}, public details: Record<string, unknown> = {}) {
    super(message); this.name = 'ApiError';
  }
}
