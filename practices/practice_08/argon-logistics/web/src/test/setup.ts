import '@testing-library/jest-dom/vitest';
import { afterAll, afterEach, beforeAll, beforeEach } from 'vitest';
import { cleanup } from '@testing-library/react';
import { server, resetData } from './server';
beforeAll(() => server.listen({ onUnhandledFrame: 'error' }));
beforeEach(resetData);
afterEach(() => { cleanup(); server.resetHandlers(); });
afterAll(() => server.close());
