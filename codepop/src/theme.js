// Colors from the original CodePop design. Text colors meet WCAG 2.1 AA contrast on white.
export const colors = {
  pink: '#D30C7B', // primary actions, headings
  pinkDark: '#A0095D',
  peach: '#FFA686',
  mint: '#8DF1D3',
  lavender: '#C6C8EE',
  red: '#B3123B', // errors (darker than the old #F92758 for contrast)
  green: '#1B7F4B', // success
  text: '#1F1F2E',
  muted: '#5C5C70',
  border: '#D9D9E3',
  background: '#FFFFFF',
  surface: '#F6F5FB',
  disabled: '#B8B8C7',
};

export const spacing = { xs: 4, sm: 8, md: 16, lg: 24, xl: 32 };

export const fonts = {
  display: 'CherryBombOne', // loaded in App.js; falls back to the system font
};

export const radius = { sm: 8, md: 14, pill: 999 };
