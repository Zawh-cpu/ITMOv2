"use client";

import type { ReactNode } from "react";
import { SWRConfig } from "swr";
import { ThemeProvider, GlobalStyles } from '@mui/material';
import { theme, tokens } from '@/theme';
import { AppProvider } from "@/state/app";
import { ShopProvider } from "@/state/shop";
import { ToastProvider } from "@/state/toast";

export function Providers({ children }: { children: ReactNode }) {
  return (
    <ThemeProvider theme={theme}>
    <GlobalStyles styles={{ ':root': { '--md-primary': tokens.primary, '--md-on-surface': tokens.ink, '--md-surface': tokens.surface }, '.Mui-focusVisible': { outline: `3px solid ${tokens.primary}`, outlineOffset: 3 } }} />
    <SWRConfig value={{ revalidateOnFocus: true, dedupingInterval: 500, errorRetryInterval: 3000 }}>
      <ToastProvider>
        <AppProvider>
          <ShopProvider>{children}</ShopProvider>
        </AppProvider>
      </ToastProvider>
    </SWRConfig>
    </ThemeProvider>
  );
}
