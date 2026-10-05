import { Platform } from 'react-native';

// Where the Django backend lives.
//
// This used to be a hard-coded address that every developer edited to point at
// their own machine, and which therefore could never be committed. It is now
// worked out at runtime, so the file is identical on every machine and can be
// committed like any other source file.
//
// The backend has to be listening on all interfaces for this to work:
//
//     python manage.py runserver 0.0.0.0:8000
//
// Binding it to one specific address, as `runserver <your ip>:8000` does,
// serves only that address and defeats everything below.

const BACKEND_PORT = 8000;

/**
 * The address that reaches the developer's machine, which is not the same
 * string on both platforms.
 *
 * The iOS simulator shares the Mac's network stack, so localhost there is the
 * Mac. The Android emulator is a separate virtual machine: localhost inside it
 * is the emulator itself, and the host is reached through the special alias
 * 10.0.2.2. This difference is why a single hard-coded loopback address cannot
 * serve both, and why the platform has to be consulted at runtime.
 */
function hostAddress() {
  return Platform.OS === 'android' ? '10.0.2.2' : 'localhost';
}

function resolveBaseURL() {
  // An explicit override wins, for the cases the aliases above cannot cover: a
  // physical device, which can reach neither, or a backend running on a
  // different machine than the app. Put it in .env.local, which git ignores.
  const explicit = process.env.EXPO_PUBLIC_API_URL;
  if (explicit) return explicit.replace(/\/+$/, '');

  return `http://${hostAddress()}:${BACKEND_PORT}`;
}

const BASE_URL = resolveBaseURL();

export { BASE_URL };
