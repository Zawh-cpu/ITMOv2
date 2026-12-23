import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import { http, HttpResponse, delay } from 'msw';
import { SWRConfig } from 'swr';
import { ThemeProvider } from '@mui/material';
import { theme } from '@/theme';
import { CatalogView } from './CatalogView';
import { origin, products, requests, server } from '@/test/server';
import type { ProductInput } from '@/lib/types';

function renderCatalog() {
  return render(<ThemeProvider theme={theme}><SWRConfig value={{ provider: () => new Map(), dedupingInterval: 0, shouldRetryOnError: false, revalidateOnFocus: false, refreshInterval: 0 }}><CatalogView /></SWRConfig></ThemeProvider>);
}
async function openForm() {
  const user = userEvent.setup(); renderCatalog();
  await screen.findByText('Товаров пока нет');
  await user.click(screen.getByRole('button', { name: 'Новый товар' }));
  return user;
}
async function fillForm(user: ReturnType<typeof userEvent.setup>, sku = 'ARG-101') {
  await user.type(screen.getByRole('textbox', { name: /^SKU/ }), sku);
  await user.type(screen.getByRole('textbox', { name: /^Название/ }), 'Керамическая кружка');
}
const createButton = () => screen.getByRole('button', { name: 'Создать товар' });

describe('Catalog: visible user behavior over HTTP', () => {
  it('displays the empty state after an actual empty HTTP response', async () => {
    renderCatalog(); expect(await screen.findByText('Товаров пока нет')).toBeVisible();
    expect(screen.queryByRole('article')).not.toBeInTheDocument();
  });
  it('shows loading while GET is delayed, then renders the products', async () => {
    server.use(http.get(origin + '/api/products', async () => { await delay(120); return HttpResponse.json([{ id: 8, sku: 'P-8', name: 'Шопер', description: null }]); }));
    renderCatalog(); expect(screen.getByRole('status', { name: 'Загрузка каталога' })).toBeVisible();
    expect(await screen.findByRole('article', { name: 'Шопер' })).toBeVisible();
    expect(screen.queryByRole('status', { name: 'Загрузка каталога' })).not.toBeInTheDocument();
  });
  it('shows GET failure and retries without claiming that the catalog is empty', async () => {
    let count = 0;
    server.use(http.get(origin + '/api/products', () => ++count === 1 ? HttpResponse.json({ code: 'api_unreachable', detail: 'API недоступен' }, { status: 502 }) : HttpResponse.json([])));
    const user = userEvent.setup(); renderCatalog();
    expect(await screen.findByRole('alert')).toHaveTextContent('Не удалось загрузить каталог');
    expect(screen.queryByText('Товаров пока нет')).not.toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Повторить загрузку' }));
    expect(await screen.findByText('Товаров пока нет')).toBeVisible();
    expect(count).toBe(2);
  });
  it('opens the labelled dialog, focuses SKU and restores focus on Escape', async () => {
    const user = await openForm();
    expect(screen.getByRole('dialog', { name: 'Новый товар' })).toBeVisible();
    expect(screen.getByRole('textbox', { name: /^SKU/ })).toHaveFocus();
    await user.keyboard('{Escape}');
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
    expect(screen.getByRole('button', { name: 'Новый товар' })).toHaveFocus();
  });
  it('closes on Cancel without making a mutation', async () => {
    const user = await openForm(); await user.click(screen.getByRole('button', { name: 'Отмена' }));
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument()); expect(requests).toHaveLength(0);
  });
  it('keeps Tab navigation inside the dialog', async () => {
    const user = await openForm();
    for (let i = 0; i < 9; i++) { await user.tab(); expect(screen.getByRole('dialog')).toContainElement(document.activeElement as HTMLElement); }
  });
  it('shows required errors and does not send an empty form', async () => {
    const user = await openForm(); await user.click(createButton());
    expect(screen.getByText('Укажите SKU')).toBeVisible(); expect(screen.getByText('Укажите название')).toBeVisible();
    const sku = screen.getByRole('textbox', { name: /^SKU/ }); expect(sku).toHaveAttribute('aria-invalid', 'true'); expect(sku).toHaveFocus();
    expect(sku).toHaveAccessibleDescription('Укажите SKU'); expect(requests).toHaveLength(0);
  });
  it('rejects whitespace-only required fields', async () => {
    const user = await openForm(); await user.type(screen.getByRole('textbox', { name: /^SKU/ }), '   ');
    await user.type(screen.getByRole('textbox', { name: /^Название/ }), '  '); await user.click(createButton());
    expect(screen.getByText('Укажите SKU')).toBeVisible(); expect(requests).toHaveLength(0);
  });
  it.each([['sku', 65, 'SKU: не более 64 символов'], ['name', 201, 'Название: не более 200 символов'], ['description', 1001, 'Описание: не более 1000 символов']])('rejects %s beyond the backend limit even if native maxlength is bypassed', async (field, length, message) => {
    const user = await openForm(); await fillForm(user);
    fireEvent.change(document.getElementById('product-' + field)!, { target: { value: 'x'.repeat(Number(length)) } });
    await user.click(createButton()); expect(screen.getByText(String(message))).toBeVisible(); expect(requests).toHaveLength(0);
  });
  it('completes the full client flow: input → POST → acknowledged card and success', async () => {
    const user = await openForm(); await fillForm(user, '  ARG-101  ');
    await user.type(screen.getByRole('textbox', { name: 'Описание' }), 'Для утреннего кофе');
    await user.click(createButton());
    const card = await screen.findByRole('article', { name: 'Керамическая кружка' });
    expect(within(card).getByText('ARG-101')).toBeVisible(); expect(within(card).getByText('Для утреннего кофе')).toBeVisible();
    expect(await screen.findByText('Товар «Керамическая кружка» создан')).toBeVisible();
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
    expect(requests).toEqual([{ method: 'POST', body: { sku: 'ARG-101', name: 'Керамическая кружка', description: 'Для утреннего кофе' } }]);
  });
  it('submits the whole scenario using only the keyboard', async () => {
    const user = userEvent.setup(); renderCatalog(); await screen.findByText('Товаров пока нет');
    await user.tab(); expect(screen.getByRole('button', { name: 'Новый товар' })).toHaveFocus(); await user.keyboard('{Enter}');
    await user.keyboard('KEY-1{Tab}Клавиатурный товар{Enter}');
    expect(await screen.findByRole('article', { name: 'Клавиатурный товар' })).toBeVisible(); expect(requests).toHaveLength(1);
  });
  it('prevents a second POST during delayed click, Enter and synchronous resubmission', async () => {
    let count = 0;
    server.use(http.post(origin + '/api/products', async ({ request }) => { count++; const body = await request.json() as ProductInput; await delay(350); const saved = { id: 12, ...body, description: null }; products.push(saved); return HttpResponse.json(saved, { status: 201 }); }));
    const user = await openForm(); await fillForm(user);
    const form = document.getElementById('product-form')!;
    act(() => { fireEvent.submit(form); fireEvent.submit(form); });
    expect(screen.getByRole('button', { name: 'Сохраняем…' })).toBeDisabled();
    expect(screen.getByRole('textbox', { name: /^SKU/ })).toBeDisabled();
    fireEvent.click(screen.getByRole('button', { name: 'Сохраняем…' })); await user.keyboard('{Enter}{Enter}{Escape}');
    expect(screen.getByRole('dialog')).toBeVisible();
    await screen.findByRole('article', { name: 'Керамическая кружка' }); expect(count).toBe(1);
  });
  it('retains fields on duplicate SKU, then succeeds after correction', async () => {
    let count = 0;
    server.use(http.post(origin + '/api/products', async ({ request }) => {
      count++; const body = await request.json() as ProductInput;
      if (count === 1) return HttpResponse.json({ status: 409, code: 'product_sku_duplicate', detail: 'SKU «ARG-101» уже занят.' }, { status: 409 });
      const saved = { id: 11, ...body, description: null }; products.push(saved); return HttpResponse.json(saved, { status: 201 });
    }));
    const user = await openForm(); await fillForm(user); await user.click(createButton());
    expect(await screen.findByText('SKU уже занят. Укажите другой артикул.')).toBeVisible();
    expect(screen.getByRole('textbox', { name: /^Название/ })).toHaveValue('Керамическая кружка');
    await user.clear(screen.getByRole('textbox', { name: /^SKU/ })); await user.type(screen.getByRole('textbox', { name: /^SKU/ }), 'ARG-102'); await user.click(createButton());
    expect(await screen.findByRole('article', { name: 'Керамическая кружка' })).toBeVisible(); expect(count).toBe(2);
  });
  it('server failure remains visible and permits retry', async () => {
    let count = 0;
    server.use(http.post(origin + '/api/products', async ({ request }) => {
      count++; const body = await request.json() as ProductInput;
      if (count === 1) return HttpResponse.json({ code: 'api_unreachable', detail: 'API недоступен' }, { status: 502 });
      const saved = { id: 22, ...body, description: null }; products.push(saved); return HttpResponse.json(saved, { status: 201 });
    }));
    const user = await openForm(); await fillForm(user); await user.click(createButton());
    expect(await screen.findByRole('alert')).toHaveTextContent('API недоступен');
    expect(screen.getByRole('alert')).toHaveTextContent('повторите попытку');
    expect(screen.getByRole('textbox', { name: /^SKU/ })).toHaveValue('ARG-101');
    await user.click(createButton()); expect(await screen.findByRole('article', { name: 'Керамическая кружка' })).toBeVisible(); expect(count).toBe(2);
  });
  it('handles a transport error and leaves a usable form', async () => {
    server.use(http.post(origin + '/api/products', () => HttpResponse.error()));
    const user = await openForm(); await fillForm(user); await user.click(createButton());
    expect(await screen.findByRole('alert')).toHaveTextContent('Не удалось связаться с сервером');
    expect(createButton()).toBeEnabled(); expect(screen.getByRole('textbox', { name: /^SKU/ })).toBeEnabled();
  });
  it('opens an existing product, PUTs its changes and renders the updated card', async () => {
    products.push({ id: 3, sku: 'A-3', name: 'Кружка', description: null });
    let body: ProductInput | null = null;
    server.use(http.put(origin + '/api/products/3', async ({ request }) => { body = await request.json() as ProductInput; products[0] = { id: 3, ...body, description: null }; return HttpResponse.json(products[0]); }));
    const user = userEvent.setup(); renderCatalog(); await screen.findByRole('article', { name: 'Кружка' });
    await user.click(screen.getByRole('button', { name: 'Изменить Кружка' }));
    await user.clear(screen.getByRole('textbox', { name: /^Название/ })); await user.type(screen.getByRole('textbox', { name: /^Название/ }), 'Новая кружка');
    await user.click(screen.getByRole('button', { name: 'Сохранить товар' }));
    expect(await screen.findByRole('article', { name: 'Новая кружка' })).toBeVisible(); expect(body).toMatchObject({ name: 'Новая кружка' });
  });
});
