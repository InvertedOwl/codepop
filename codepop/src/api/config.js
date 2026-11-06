import { Platform } from 'react-native';

// Where the Django backend lives.
//
// The backend must listen on all interfaces:   python manage.py runserver 0.0.0.0:8000
//
// - Web and the iOS simulator reach your computer at "localhost".
// - The Android emulator reaches it at the special address 10.0.2.2.
// - A physical phone needs your computer's LAN address. Put it in codepop/.env.local:
//       EXPO_PUBLIC_API_URL=http://192.168.1.50:8000
//   (.env.local is git-ignored, so this file never needs editing.)

const BACKEND_PORT = 8000;

function defaultHost() {
  return Platform.OS === 'android' ? '10.0.2.2' : 'localhost';
}

const explicit = process.env.EXPO_PUBLIC_API_URL;
export const SERVER_URL = (explicit || `http://${defaultHost()}:${BACKEND_PORT}`).replace(/\/+$/, '');
export const API_URL = `${SERVER_URL}/api/v1`;

// Publishable key for Stripe TEST mode (pk_test_...). Only used when the backend runs PAYMENT_PROVIDER=stripe.
export const STRIPE_PUBLISHABLE_KEY = process.env.EXPO_PUBLIC_STRIPE_PUBLISHABLE_KEY || '';

export const REQUEST_TIMEOUT_MS = 15000;
