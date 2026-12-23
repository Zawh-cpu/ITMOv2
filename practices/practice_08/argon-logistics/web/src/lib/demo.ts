import { api } from './api';
/** Demo is opt-in and only seeds an empty network; existing data is preserved. */
export async function seedDemo() {
  const network = await api.network();
  if (network.warehouses.length || network.pickupPoints.length) throw new Error('Сеть уже содержит объекты');
  const a = await api.createWarehouse({ name: 'Северный склад', address: 'Северная, 1', mapX: -180, mapY: -120, capacity: 1000 });
  const b = await api.createWarehouse({ name: 'Центральный склад', address: 'Центральная, 8', mapX: 120, mapY: -80, capacity: 1000 });
  const c = await api.createWarehouse({ name: 'Южный склад', address: 'Южная, 3', mapX: -80, mapY: 180, capacity: 1000 });
  const p = await api.createPickupPoint({ name: 'ПВЗ Невский', address: 'Невский, 42', isActive: true, mapX: 360, mapY: 80 });
  const q = await api.createPickupPoint({ name: 'ПВЗ Литейный', address: 'Литейный, 15', isActive: true, mapX: 220, mapY: 260 });
  await api.createRoute(a.id, b.id, 30, true); await api.createRoute(c.id, b.id, 40, true);
  await api.putLink(p.id, b.id, 15); await api.putLink(q.id, c.id, 25);
  const products = await api.products();
  for (const [sku, name] of [['ARG-101', 'Керамическая кружка'], ['ARG-102', 'Хлопковый шопер'], ['ARG-103', 'Блокнот в точку']]) {
    const product = products.find(x => x.sku === sku) ?? await api.createProduct({ sku, name, description: 'Товар демонстрационной сети' });
    await api.addStock(a.id, product.id, 30); await api.addStock(c.id, product.id, 20);
  }
}
