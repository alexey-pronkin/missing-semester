# TanStack Query в архитектуре FSD

Как разложить [TanStack Query](tanstack.md) по слоям [FSD](fsd.md) и не нарушить правило импортов.
Код написан под TanStack Query v5 и axios 1.x.

Коротко:

- `shared/api` — http-клиент и `QueryClient`;
- `entities/*/api` — ключи кеша и запросы на **чтение** (`queryOptions`);
- `features/*/api` — **мутации** (`useMutation`) и инвалидация;
- `widgets` / `pages` — только вызывают готовые хуки.

## 1. `shared/api`: клиент и QueryClient

```text
src/shared/api/
├── base-client.ts
├── query-client.ts
├── generated/          # Orval (если используется)
└── index.ts
```

```ts
// src/shared/api/base-client.ts
import axios from 'axios';

export const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_URL ?? '/api',
  timeout: 15_000,
});
```

```ts
// src/shared/api/query-client.ts
import { QueryCache, QueryClient } from '@tanstack/react-query';
import { isAxiosError } from 'axios';

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      retry: (failureCount, error) => {
        // 4xx повторять бессмысленно
        if (isAxiosError(error) && error.response && error.response.status < 500) return false;
        return failureCount < 2;
      },
    },
  },
  queryCache: new QueryCache({
    onError: (error) => {
      if (isAxiosError(error) && error.response?.status === 401) {
        window.location.assign('/login'); // или событие для auth-фичи
      }
    },
  }),
});
```

```ts
// src/shared/api/index.ts
export { apiClient } from './base-client';
export { queryClient } from './query-client';
```

```tsx
// src/app/providers/QueryProvider.tsx
import { QueryClientProvider } from '@tanstack/react-query';
import { ReactQueryDevtools } from '@tanstack/react-query-devtools';
import type { PropsWithChildren } from 'react';
import { queryClient } from '@/shared/api';

export const QueryProvider = ({ children }: PropsWithChildren) => (
  <QueryClientProvider client={queryClient}>
    {children}
    <ReactQueryDevtools initialIsOpen={false} />
  </QueryClientProvider>
);
```

`shared` ничего не знает о счетах и пользователях.

## 2. `entities/*/api`: фабрика ключей и `queryOptions`

`queryOptions` (Query v5) — одно описание запроса, которое работает и в `useQuery`, и в `prefetchQuery`/`ensureQueryData`
(например, в loader роутера), и сохраняет типы.

```ts
// src/entities/invoice/model/types.ts
export type InvoiceStatus = 'draft' | 'paid' | 'cancelled';

export interface Invoice {
  id: number;
  title: string;
  amount: string;
  status: InvoiceStatus;
}

export interface InvoiceFilters {
  status?: InvoiceStatus;
  page?: number;
}
```

```ts
// src/entities/invoice/api/invoice.queries.ts
import { queryOptions } from '@tanstack/react-query';
import { apiClient } from '@/shared/api';
import type { Invoice, InvoiceFilters } from '../model/types';

interface Page<T> {
  items: T[];
  count: number;
}

export const invoiceQueries = {
  all: () => ['invoices'] as const,
  lists: () => [...invoiceQueries.all(), 'list'] as const,
  list: (filters: InvoiceFilters) =>
    queryOptions({
      queryKey: [...invoiceQueries.lists(), filters],
      queryFn: async ({ signal }) => {
        const { data } = await apiClient.get<Page<Invoice>>('/invoices', { params: filters, signal });
        return data;
      },
    }),
  details: () => [...invoiceQueries.all(), 'detail'] as const,
  detail: (id: number) =>
    queryOptions({
      queryKey: [...invoiceQueries.details(), id],
      queryFn: async ({ signal }) => {
        const { data } = await apiClient.get<Invoice>(`/invoices/${id}`, { signal });
        return data;
      },
      enabled: id > 0,
    }),
};
```

```ts
// src/entities/invoice/index.ts
export { invoiceQueries } from './api/invoice.queries';
export type { Invoice, InvoiceFilters, InvoiceStatus } from './model/types';
export { InvoiceCard } from './ui/InvoiceCard';
```

Иерархия ключей:

```text
['invoices']                                   ← invalidate всего про счета
['invoices', 'list']                           ← все списки
['invoices', 'list', { status: 'paid' }]       ← конкретный список
['invoices', 'detail', 42]                     ← конкретный счёт
```

`signal` пробрасывается в axios: если компонент размонтировался или ключ сменился, запрос отменяется.

## 3. `features/*/api`: мутации

Почему мутации не в `entities`: одна фича часто меняет несколько сущностей
(оплата счёта трогает и `invoice`, и баланс `user`), а сущности не могут импортировать друг друга.
Фича стоит выше и может импортировать обе.

```ts
// src/features/create-invoice/api/use-create-invoice.ts
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { apiClient } from '@/shared/api';
import { invoiceQueries, type Invoice } from '@/entities/invoice';

export interface InvoiceCreateIn {
  title: string;
  amount: string;
}

export const useCreateInvoice = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (body: InvoiceCreateIn) => {
      const { data } = await apiClient.post<Invoice>('/invoices', body);
      return data;
    },
    onSuccess: (created) => {
      // сразу положить детальную карточку в кеш
      queryClient.setQueryData(invoiceQueries.detail(created.id).queryKey, created);
      // списки перезапросить
      return queryClient.invalidateQueries({ queryKey: invoiceQueries.lists() });
    },
  });
};
```

```tsx
// src/features/create-invoice/ui/CreateInvoiceButton.tsx
import { useCreateInvoice } from '../api/use-create-invoice';

export const CreateInvoiceButton = () => {
  const { mutate, isPending } = useCreateInvoice();
  return (
    <button disabled={isPending} onClick={() => mutate({ title: 'Hosting', amount: '10.00' })}>
      {isPending ? 'Создаю…' : 'Создать счёт'}
    </button>
  );
};
```

Благодаря `.queryKey` у `queryOptions` ключ типизирован (`DataTag`): `setQueryData` проверит, что кладём `Invoice`.

## 4. `widgets` и `pages`: только композиция

```tsx
// src/widgets/invoice-table/ui/InvoiceTable.tsx
import { useQuery } from '@tanstack/react-query';
import { invoiceQueries, type InvoiceFilters } from '@/entities/invoice';
import { DeleteInvoiceButton } from '@/features/delete-invoice';

export const InvoiceTable = ({ filters }: { filters: InvoiceFilters }) => {
  const { data, isPending, isError } = useQuery(invoiceQueries.list(filters));

  if (isPending) return <p>Загрузка…</p>;
  if (isError) return <p>Ошибка</p>;

  return (
    <table>
      <tbody>
        {data.items.map((invoice) => (
          <tr key={invoice.id}>
            <td>{invoice.title}</td>
            <td>{invoice.amount}</td>
            <td><DeleteInvoiceButton id={invoice.id} /></td>
          </tr>
        ))}
      </tbody>
    </table>
  );
};
```

```tsx
// src/pages/invoices/ui/InvoicesPage.tsx
import { useState } from 'react';
import { CreateInvoiceButton } from '@/features/create-invoice';
import { InvoiceTable } from '@/widgets/invoice-table';
import type { InvoiceStatus } from '@/entities/invoice';

export const InvoicesPage = () => {
  const [status, setStatus] = useState<InvoiceStatus | undefined>();
  return (
    <>
      <CreateInvoiceButton />
      <select onChange={(e) => setStatus((e.target.value || undefined) as InvoiceStatus | undefined)}>
        <option value="">Все</option>
        <option value="paid">Оплачены</option>
      </select>
      <InvoiceTable filters={{ status }} />
    </>
  );
};
```

Предзагрузка в loader роутера (TanStack Router / React Router):

```ts
loader: ({ params }) => queryClient.ensureQueryData(invoiceQueries.detail(Number(params.id)))
```

## Шпаргалка

| Что | Куда | Нельзя |
|---|---|---|
| `QueryClient`, axios/fetch, перехватчики | `shared/api` | Импортировать что-либо из `entities` |
| Сгенерированный Orval-код | `shared/api/generated` | Править руками |
| Ключи кеша, `queryOptions` (GET) | `entities/<name>/api` | Импортировать соседнюю entity (кроме `@x`) |
| `useMutation` (POST/PATCH/DELETE) | `features/<action>/api` | Вызывать мутацию одной фичи из другой |
| `useQuery(...)` + разметка | `widgets`, `pages` | Писать `queryFn` и строковые ключи по месту |
| `QueryClientProvider` | `app/providers` | — |

## Авторизация и http-клиент

Как настроить `apiClient`, зависит от схемы авторизации
(подробно: [паттерны авторизации в браузере](../../architecture/auth/browser-auth-patterns.md)).

### SPA + JWT в заголовке (Direct JWT / Split-Token)

```ts
// src/shared/api/base-client.ts
import axios from 'axios';
import { getAccessToken, refreshAccessToken } from '@/shared/auth'; // токен в памяти, не в localStorage

export const apiClient = axios.create({ baseURL: '/api' });

apiClient.interceptors.request.use(async (config) => {
  const token = await getAccessToken();
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

apiClient.interceptors.response.use(undefined, async (error) => {
  const original = error.config;
  if (error.response?.status === 401 && !original._retry) {
    original._retry = true;
    await refreshAccessToken();              // keycloak-js / oidc-client-ts / /auth/refresh
    return apiClient(original);
  }
  throw error;
});
```

CSRF не нужен: браузер сам не подставляет заголовок `Authorization` на чужих сайтах.

### BFF / сессия в HttpOnly-cookie

```ts
export const apiClient = axios.create({
  baseURL: '/api',
  withCredentials: true,                     // fetch: credentials: 'include'
  xsrfCookieName: 'csrftoken',               // Django
  xsrfHeaderName: 'X-CSRFToken',
});
```

Токенов в JS нет вообще. Нужна защита от CSRF: `SameSite=Lax/Strict` + CSRF-заголовок
(axios сам скопирует cookie `csrftoken` в заголовок, но только для same-origin запросов: так с axios 1.6.0,
после CVE-2023-45857; для другого origin нужен явный `withXSRFToken: true`).
На 401 — редирект на `/auth/login` бэкенда, а не refresh в браузере.

## Источники

- [TanStack Query — Query Options](https://tanstack.com/query/latest/docs/framework/react/guides/query-options)
- [TanStack Query — Query Keys](https://tanstack.com/query/latest/docs/framework/react/guides/query-keys)
- [TkDodo — Effective React Query Keys](https://tkdodo.eu/blog/effective-react-query-keys)
- [FSD — TanStack Query](https://feature-sliced.design/docs/guides/tech/with-react-query)
- [axios — Request Config (`withXSRFToken`)](https://axios-http.com/docs/req_config)
