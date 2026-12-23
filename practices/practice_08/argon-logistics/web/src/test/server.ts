import { http, HttpResponse } from 'msw';
import { setupServer } from 'msw/node';
import type { Product, ProductInput, Network } from '@/lib/types';
export const origin = 'http://localhost:3000';
export let products: Product[] = [];
export let requests: { method: string; body: ProductInput }[] = [];
export const emptyNetwork: Network = { warehouses: [], pickupPoints: [], routes: [], links: [] };
export function resetData() { products = []; requests = []; }
export const server = setupServer(
  http.get(origin + '/api/products', () => HttpResponse.json(products)),
  http.get(origin + '/api/network', () => HttpResponse.json(emptyNetwork)),
  http.post(origin + '/api/products', async ({ request }) => {
    const body = await request.json() as ProductInput;
    requests.push({ method: 'POST', body });
    const product: Product = { id: products.length + 1, ...body, description: body.description ?? null };
    products.push(product);
    return HttpResponse.json(product, { status: 201 });
  }),
);
