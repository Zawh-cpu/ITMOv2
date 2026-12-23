"use client";

import { useMemo, useRef, useState, type FormEvent } from 'react';
import { Alert, Card, CardContent, CircularProgress, Skeleton, TextField } from '@mui/material';
import { Button, Chip, ConfirmDialog, Dialog, EmptyState, Icon, IconButton } from '@/components/ui';
import { api, describeError } from '@/lib/api';
import { refreshAll, useAllStock, useNetwork, useProducts } from '@/lib/hooks';
import { ApiError, type Product } from '@/lib/types';
import { useToast } from '@/state/toast';

export function CatalogView() {
  const { data: products, error, mutate, isLoading } = useProducts();
  const { data: network } = useNetwork();
  const { data: stock, error: stockError } = useAllStock(network?.warehouses);
  const toast = useToast();
  const [editing, setEditing] = useState<Product | 'new' | null>(null);
  const [deleting, setDeleting] = useState<Product | null>(null);
  const [success, setSuccess] = useState('');
  const [mutationError, setMutationError] = useState('');
  const [removing, setRemoving] = useState(false);
  const removeLock = useRef(false);
  const perProduct = useMemo(() => {
    const map = new Map<number, { warehouse: string; quantity: number; reserved: number }[]>();
    for (const w of network?.warehouses ?? []) for (const line of stock?.[w.id] ?? []) {
      const rows = map.get(line.productId) ?? [];
      rows.push({ warehouse: w.name, quantity: line.quantity, reserved: line.reserved }); map.set(line.productId, rows);
    }
    return map;
  }, [network, stock]);

  const saved = async (product: Product, isNew: boolean) => {
    // Render the acknowledged response. A failed subsequent GET must not cause
    // another POST for a product that the server already created.
    await mutate(current => [...(current ?? []).filter(p => p.id !== product.id), product], { revalidate: false });
    setSuccess(`Товар «${product.name}» ${isNew ? 'создан' : 'сохранён'}`);
    setEditing(null);
    void mutate();
  };
  const remove = async () => {
    if (!deleting || removeLock.current) return;
    removeLock.current = true; setRemoving(true); setMutationError('');
    try { await api.deleteProduct(deleting.id); setDeleting(null); await refreshAll(); toast('Товар удалён', 'success'); }
    catch (e) { setMutationError(describeError(e)); setDeleting(null); }
    finally { removeLock.current = false; setRemoving(false); }
  };

  return (
    <main className="page catalog-page" aria-labelledby="catalog-title">
      <div className="catalog-eyebrow">Управление ассортиментом</div>
      <div className="page-head">
        <div className="grow"><h2 id="catalog-title" className="catalog-title">Каталог товаров</h2>
          <p className="catalog-description">Все товары вашей сети — в одном месте.</p>
          <div className="catalog-count"><Chip compact icon="inventory_2">{products ? `${products.length} в каталоге` : 'Каталог'}</Chip></div>
        </div>
        <Button icon="add" onClick={() => { setSuccess(''); setEditing('new'); }}>Новый товар</Button>
      </div>
      {success && <Alert severity="success" role="status" className="catalog-notice">{success}</Alert>}
      {mutationError && <Alert severity="error" className="catalog-notice" onClose={() => setMutationError('')}>{mutationError}</Alert>}
      {error ? <Alert severity="error" className="catalog-notice" action={<Button variant="text" onClick={() => void mutate()}>Повторить загрузку</Button>}>
        Не удалось загрузить каталог. {describeError(error)}
      </Alert> : isLoading || !products ? <div role="status" aria-label="Загрузка каталога" className="grid-cards">
        {[1, 2, 3].map(n => <Skeleton key={n} variant="rounded" height={300} />)}
      </div> : products.length === 0 ? <div className="catalog-empty"><EmptyState icon="inventory_2" title="Товаров пока нет">
        Создайте первый товар, затем добавьте его на склады на карте.
      </EmptyState></div> : <>
        {stockError && <Alert severity="warning">Остатки временно недоступны. Карточки товаров сохранены.</Alert>}
        <div className="grid-cards" aria-label="Список товаров">
          {products.map(p => {
            const rows = perProduct.get(p.id) ?? [];
            const total = rows.reduce((s, r) => s + r.quantity, 0), reserved = rows.reduce((s, r) => s + r.reserved, 0);
            return <Card variant="outlined" component="article" className="catalog-card" key={p.id} data-product={p.sku} aria-label={p.name}>
              <CardContent>
                <div className="catalog-art" aria-hidden="true"><Icon name="inventory_2" size={48} /></div>
                <div className="row"><Chip compact icon="tag">{p.sku}</Chip><div className="grow" />
                  <IconButton small icon="edit" label={`Изменить ${p.name}`} onClick={() => setEditing(p)} />
                  <IconButton small variant="danger" icon="delete" label={`Удалить ${p.name}`} onClick={() => setDeleting(p)} />
                </div>
                <h3 className="catalog-product-name">{p.name}</h3><p className="catalog-product-description">{p.description || 'Без описания'}</p>
                <div className="catalog-stock"><Icon name="warehouse" size={20} />
                  {!network || (network.warehouses.length > 0 && !stock) || stockError ? 'Остатки недоступны' : rows.length ? `Всего ${total} · в резерве ${reserved}` : 'Нет на складах · готов к размещению'}
                </div>
                {rows.length > 0 && <div className="row wrap">{rows.map(r => <Chip key={r.warehouse} compact>{r.warehouse}: {r.quantity}</Chip>)}</div>}
              </CardContent>
            </Card>;
          })}
        </div>
      </>}
      {editing && <ProductDialog product={editing === 'new' ? null : editing} onClose={() => setEditing(null)} onSaved={saved} />}
      {deleting && <ConfirmDialog danger title="Удалить товар?" message={`«${deleting.name}» исчезнет из каталога. Товар с остатками на складах удалить нельзя.`}
        confirmLabel={removing ? 'Удаление…' : 'Удалить'} onConfirm={remove} onClose={() => { if (!removing) setDeleting(null); }} />}
    </main>
  );
}

type Fields = 'sku' | 'name' | 'description';
function ProductDialog({ product, onClose, onSaved }: { product: Product | null; onClose: () => void; onSaved: (product: Product, isNew: boolean) => Promise<void> }) {
  const [values, setValues] = useState({ sku: product?.sku ?? '', name: product?.name ?? '', description: product?.description ?? '' });
  const [errors, setErrors] = useState<Partial<Record<Fields, string>>>({});
  const [requestError, setRequestError] = useState('');
  const [busy, setBusy] = useState(false);
  const lock = useRef(false);
  const refs = useRef<Partial<Record<Fields, HTMLInputElement | null>>>({});
  const close = () => { if (!lock.current) onClose(); };
  const change = (field: Fields, value: string) => { setValues(v => ({ ...v, [field]: value })); setErrors(e => ({ ...e, [field]: undefined })); setRequestError(''); };
  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (lock.current) return;
    const next: Partial<Record<Fields, string>> = {};
    if (!values.sku.trim()) next.sku = 'Укажите SKU';
    else if (values.sku.trim().length > 64) next.sku = 'SKU: не более 64 символов';
    if (!values.name.trim()) next.name = 'Укажите название';
    else if (values.name.trim().length > 200) next.name = 'Название: не более 200 символов';
    if (values.description.trim().length > 1000) next.description = 'Описание: не более 1000 символов';
    setErrors(next);
    const invalid = (Object.keys(next) as Fields[])[0];
    if (invalid) { refs.current[invalid]?.focus(); return; }
    // Lock before await: React may not have committed disabled yet.
    lock.current = true; setBusy(true); setRequestError('');
    try {
      const body = { sku: values.sku.trim(), name: values.name.trim(), description: values.description.trim() || undefined };
      const created = product ? await api.updateProduct(product.id, body) : await api.createProduct(body);
      await onSaved(created, !product);
    } catch (e) {
      if (e instanceof ApiError && e.code === 'product_sku_duplicate') setErrors({ sku: 'SKU уже занят. Укажите другой артикул.' });
      setRequestError(describeError(e));
    } finally { lock.current = false; setBusy(false); }
  };
  return <Dialog title={product ? 'Изменить товар' : 'Новый товар'} onClose={close} actions={<>
    <Button variant="text" onClick={close} disabled={busy}>Отмена</Button>
    <Button type="submit" form="product-form" disabled={busy} icon={busy ? undefined : 'add'}>{busy ? 'Сохраняем…' : product ? 'Сохранить товар' : 'Создать товар'}</Button>
  </>}>
    <p className="product-form-intro">Добавьте товар в общий каталог. Остатки можно настроить позже.</p>
    <form id="product-form" onSubmit={submit} noValidate aria-busy={busy}
      onKeyDown={event => { if (event.key === 'Enter' && !event.nativeEvent.isComposing) { event.preventDefault(); void submit(event); } }}>
      <fieldset disabled={busy} className="product-fields">
        {(['sku', 'name', 'description'] as Fields[]).map(field => <TextField key={field} id={`product-${field}`} fullWidth
          label={{ sku: 'SKU', name: 'Название', description: 'Описание' }[field]} required={field !== 'description'}
          autoFocus={field === 'sku'} value={values[field]} onChange={e => change(field, e.target.value)}
          inputRef={(input: HTMLInputElement | null) => { refs.current[field] = input; }}
          error={Boolean(errors[field])} helperText={errors[field] ?? (field === 'sku' ? 'Уникальный артикул, до 64 символов' : field === 'name' ? 'До 200 символов' : 'Необязательно, до 1000 символов')}
          slotProps={{ htmlInput: { maxLength: { sku: 64, name: 200, description: 1000 }[field] } }} />)}
      </fieldset>
      {busy && <div className="product-pending" role="status"><CircularProgress size={18} aria-label="Сохранение товара" />Сохраняем товар…</div>}
      {requestError && <Alert severity="error">{requestError} Исправьте данные или повторите попытку.</Alert>}
    </form>
  </Dialog>;
}
