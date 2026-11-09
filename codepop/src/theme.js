// CodePop redesign: white background, light gray surfaces, light gray borders, bright pink accent
// with white text on it. White on this pink is 4.0:1: WCAG AA for large or bold text (18.66px bold
// and up), below the 4.5:1 AA minimum for smaller text. text/muted meet AA on white and light gray.
export const colors = {
  pink: '#c24fcc', // accent: primary buttons, selected navigation, headings
  pinkDark: '#7c2184', // pressed accent, accent text on light gray
  pinkLight: '#FFE4F2', // soft accent backgrounds (avatar, highlights)
  onAccent: '#FFFFFF', // text and icons on the pink accent
  peach: '#FFA686',
  mint: '#8DF1D3',
  lavender: '#C6C8EE',
  red: '#B3123B', // errors
  green: '#1B7F4B', // success
  text: '#16161D',
  muted: '#5C5C68',
  border: '#E3E3E8', // light gray borders
  background: '#FFFFFF', // main background
  surface: '#F5F5F7', // light gray background (cards, bars)
  disabled: '#B8B8C4',
};

export const spacing = { xs: 4, sm: 8, md: 16, lg: 24, xl: 32 };

// Karla (SIL Open Font License), loaded in App.js. React Native can't pick a weight from one
// family name, so each weight is its own family. Text from components/Text picks it from fontWeight.
export const fonts = {
  light: 'Karla_300Light',
  regular: 'Karla_400Regular',
  medium: 'Karla_500Medium',
  semibold: 'Karla_600SemiBold',
  bold: 'Karla_700Bold',
  extrabold: 'Karla_800ExtraBold',
  display: 'Karla_800ExtraBold', // titles, logo, pickup codes
};

export function fontForWeight(weight) {
  const w = weight === 'bold' ? 700 : weight === 'normal' || weight == null ? 400 : Number(weight);
  if (w >= 800) return fonts.extrabold;
  if (w >= 700) return fonts.bold;
  if (w >= 600) return fonts.semibold;
  if (w >= 500) return fonts.medium;
  if (w <= 300) return fonts.light;
  return fonts.regular;
}

export const radius = { sm: 8, md: 14, lg: 20, pill: 999 };

export const shadow = { boxShadow: '0px 4px 14px rgba(22, 22, 29, 0.10)' };
