import type { Order, Shipment, ReturnShipment } from './types';
export const formatMinutes = (n: number) => n >= 60 ? `${Math.floor(n / 60)} ч ${Math.ceil(n % 60)} мин` : `${Math.ceil(Math.max(0, n))} мин`;
export const pluralize = (n: number, one: string, few: string, many: string) => n % 100 >= 11 && n % 100 <= 14 ? many : n % 10 === 1 ? one : n % 10 >= 2 && n % 10 <= 4 ? few : many;
export const orderTotalItems = (o: Order) => o.items.reduce((s, i) => s + i.quantity, 0);
export const orderRefusedItems = (o: Order) => o.items.reduce((s, i) => s + i.refusedQuantity, 0);
export const RETURN_COLOR = '#b45309';
export const orderColor = (id: number) => ['#6750a4', '#006a6a', '#9c4146', '#476810', '#845400'][Math.abs(id) % 5];
export const ORDER_STATUS = {
  Planned: { label: 'Запланирован', icon: 'schedule', tone: 'planned' },
  InTransit: { label: 'В пути', icon: 'local_shipping', tone: 'transit' },
  ReadyForPickup: { label: 'Готов к выдаче', icon: 'storefront', tone: 'ready' },
  Completed: { label: 'Получен', icon: 'task_alt', tone: 'done' },
  Cancelled: { label: 'Отменён', icon: 'cancel', tone: 'cancelled' },
  Returned: { label: 'Возврат', icon: 'undo', tone: 'returned' },
} as const;
export const ORDER_STEPS = [
  { status: 'Planned', label: 'Принят', icon: 'receipt_long' },
  { status: 'InTransit', label: 'В пути', icon: 'local_shipping' },
  { status: 'ReadyForPickup', label: 'В ПВЗ', icon: 'storefront' },
  { status: 'Completed', label: 'Получен', icon: 'task_alt' },
];
export const SHIPMENT_STATUS = { Planned: 'Ожидает отгрузки', Dispatched: 'В пути', Delivered: 'Доставлена', Cancelled: 'Отменена' };
export const RETURN_STATUS = { Planned: 'Ожидает отгрузки', Dispatched: 'В пути', Delivered: 'Принят складом' };
export function remainingMinutes(s: Shipment | ReturnShipment, speed: number, now: number) {
  if (s.status === 'Delivered' || s.status === 'Cancelled') return 0;
  if (!s.dispatchedAt) return null;
  return Math.max(0, s.totalMinutes - (now - Date.parse(s.dispatchedAt)) / 1000 * speed);
}
export function shipmentProgress(s: Shipment | ReturnShipment, speed: number, now: number) {
  if (s.status === 'Delivered') return 1;
  if (!s.dispatchedAt || s.totalMinutes <= 0) return 0;
  return Math.max(0, Math.min(1, (now - Date.parse(s.dispatchedAt)) / 1000 * speed / s.totalMinutes));
}
