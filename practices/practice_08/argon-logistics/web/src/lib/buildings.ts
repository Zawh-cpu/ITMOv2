import { api } from './api';
import { nodeKey, type Network, type NodeKey } from './types';
import type { Pt } from './geometry';
export type BuildingType = 'warehouse' | 'pickupPoint';
export const ADD_BUILDING_EVENT = 'argon:add-building';
export const BUILDING_MIME = 'application/x-argon-building';
export const isBuildingType = (type: unknown): type is BuildingType => type === 'warehouse' || type === 'pickupPoint';
export async function createBuilding(type: BuildingType, at: Pt, network?: Network): Promise<NodeKey> {
  const existing = type === 'warehouse' ? network?.warehouses : network?.pickupPoints;
  const prefix = type === 'warehouse' ? 'Склад' : 'ПВЗ';
  let n = 1;
  while (existing?.some(x => x.name === `${prefix} ${n}`)) n++;
  const data = { name: `${prefix} ${n}`, address: 'Укажите адрес', mapX: at.x, mapY: at.y };
  const result = type === 'warehouse' ? await api.createWarehouse({ ...data, capacity: 10000 }) : await api.createPickupPoint({ ...data, isActive: true });
  return nodeKey(type, result.id);
}
