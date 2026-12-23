"use client";
import { useEffect, useState } from 'react';
import useSWR, { mutate } from 'swr';
import { api } from './api';
import { syncClock } from './clock';
import type { Warehouse } from './types';
export const useProducts = () => useSWR('products', api.products);
export const useNetwork = () => useSWR('network', api.network, { refreshInterval: 3000 });
export const useOrders = () => useSWR('orders', api.orders, { refreshInterval: 2000 });
export const useMyOrders = (id: number | null) => useSWR(id ? ['myOrders', id] : null, () => api.myOrders(id!), { refreshInterval: 2000 });
export function useSimulation() {
  return useSWR('simulation', async () => { const data = await api.simulation(); syncClock(data.serverTime); return data; }, { refreshInterval: 10000 });
}
export const useStock = (id: number) => useSWR(['stock', id], () => api.stock(id));
export const useAllStock = (warehouses?: Warehouse[]) => useSWR(warehouses ? ['allStock', warehouses.map(w => `${w.id}:${w.totalQuantity}:${w.totalReserved}`).join(',')] : null,
  async () => Object.fromEntries(await Promise.all((warehouses ?? []).map(async w => [w.id, await api.stock(w.id)] as const))));
export const refreshNetwork = () => mutate('network');
export const refreshAll = () => mutate(() => true);
export function useTicker(enabled = true) {
  const [tick, setTick] = useState(0);
  useEffect(() => { if (!enabled) return; const timer = setInterval(() => setTick(t => t + 1), 1000); return () => clearInterval(timer); }, [enabled]);
  return tick;
}
