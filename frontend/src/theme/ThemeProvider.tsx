import { useCallback, useEffect, useState } from 'react';
import { THEME_STORAGE_KEY, readThemeTokens } from './tokens';
import { applyThemeToDocument, ThemeContext, type ThemeMode } from './themeContext';

function getSystemTheme(): ThemeMode {
  if (typeof window !== 'undefined' && window.matchMedia('(prefers-color-scheme: dark)').matches) {
    return 'dark';
  }
  return 'light';
}

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  const [{ themeMode, tokens }, setTheme] = useState(() => {
    const themeMode = document.documentElement.dataset.theme as ThemeMode | undefined;
    return { themeMode: themeMode ?? getSystemTheme(), tokens: readThemeTokens() };
  });

  const setThemeMode = useCallback((mode: ThemeMode) => {
    applyThemeToDocument(mode);
    setTheme({ themeMode: mode, tokens: readThemeTokens() });
    localStorage.setItem(THEME_STORAGE_KEY, mode);
  }, []);

  useEffect(() => {
    const media = window.matchMedia('(prefers-color-scheme: dark)');
    const update = (event: MediaQueryListEvent) => {
      if (localStorage.getItem(THEME_STORAGE_KEY)) return;
      const mode = event.matches ? 'dark' : 'light';
      applyThemeToDocument(mode);
      setTheme({ themeMode: mode, tokens: readThemeTokens() });
    };
    media.addEventListener('change', update);
    return () => media.removeEventListener('change', update);
  }, []);

  const toggleTheme = useCallback(() => {
    setThemeMode(themeMode === 'light' ? 'dark' : 'light');
  }, [themeMode, setThemeMode]);

  return (
    <ThemeContext.Provider value={{ themeMode, tokens, toggleTheme, setThemeMode }}>
      {children}
    </ThemeContext.Provider>
  );
}
