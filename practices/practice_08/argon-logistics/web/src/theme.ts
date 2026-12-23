"use client";
import { createTheme } from '@mui/material/styles';
export const tokens = { primary: '#6750a4', ink: '#1d1b20', muted: '#49454f', surface: '#fef7ff', paper: '#ffffff', outline: '#cac4d0', radius: 20, space: 8 };
export const theme = createTheme({
  palette: { mode: 'light', primary: { main: tokens.primary }, secondary: { main: '#625b71' }, error: { main: '#b3261e' },
    background: { default: tokens.surface, paper: tokens.paper }, text: { primary: tokens.ink, secondary: tokens.muted } },
  spacing: tokens.space, shape: { borderRadius: tokens.radius },
  typography: { fontFamily: 'Roboto, system-ui, sans-serif', button: { textTransform: 'none', fontWeight: 500 } },
  components: {
    MuiDialog: { styleOverrides: { paper: { borderRadius: 24, margin: 16, width: 'calc(100% - 32px)' } } },
    MuiDialogTitle: { styleOverrides: { root: { padding: '28px 28px 16px', fontSize: 24 } } },
    MuiDialogContent: { styleOverrides: { root: { padding: '8px 28px 16px' } } },
    MuiDialogActions: { styleOverrides: { root: { padding: '16px 28px 24px' } } },
    MuiButton: { styleOverrides: { root: { borderRadius: 24, minHeight: 44, paddingInline: 20 }, contained: { boxShadow: 'none' } } },
    MuiOutlinedInput: { styleOverrides: { root: { borderRadius: 8 } } },
    MuiCard: { styleOverrides: { root: { borderRadius: tokens.radius } } },
  },
});
