let offset = 0;
export function syncClock(serverTime: string) { const value = Date.parse(serverTime); if (Number.isFinite(value)) offset = value - Date.now(); }
export const serverNow = () => Date.now() + offset;
