// App-wide Text and TextInput in Karla. React Native has no global font setting, so import
// these instead of the ones from 'react-native'. fontWeight picks the matching Karla file;
// an explicit fontFamily in the style still wins.
import React from 'react';
import { Text as RNText, TextInput as RNTextInput, StyleSheet } from 'react-native';

import { fontForWeight } from '../theme';

function withFont(style) {
  const flat = StyleSheet.flatten(style) || {};
  if (flat.fontFamily) return style;
  // fontWeight is reset so platforms don't add a fake bold on top of the bold font file.
  return [style, { fontFamily: fontForWeight(flat.fontWeight), fontWeight: 'normal' }];
}

export function Text({ style, ...props }) {
  return <RNText {...props} style={withFont(style)} />;
}

export function TextInput({ style, ...props }) {
  return <RNTextInput {...props} style={withFont(style)} />;
}
