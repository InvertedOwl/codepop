// Who is signed in. Guests (general users) simply have no token.
import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';

import { setAuthToken, setSessionEndedHandler } from '../api/client';
import * as usersApi from '../api/users';
import { KEYS, loadJSON, saveJSON } from '../utils/storage';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [state, setState] = useState({ loading: true, token: null, user: null, agreementRequired: false });

  const applySession = useCallback(async (session) => {
    setAuthToken(session?.token || null);
    setState({ loading: false, token: session?.token || null, user: session?.user || null,
      agreementRequired: Boolean(session?.agreementRequired) });
    await saveJSON(KEYS.auth, session?.token ? session : null);
  }, []);

  useEffect(() => {
    setSessionEndedHandler(() => applySession(null));
    (async () => {
      const saved = await loadJSON(KEYS.auth, null);
      if (!saved?.token) return applySession(null);
      setAuthToken(saved.token);
      try {
        const user = await usersApi.getMe();
        await applySession({ ...saved, user, agreementRequired: false });
      } catch (err) {
        if (err.code === 'agreement_required') await applySession({ ...saved, agreementRequired: true });
        else if (err.status === 0) await applySession(saved); // offline: keep the saved session
        else await applySession(null);
      }
    })();
  }, [applySession]);

  const signIn = useCallback(
    async (usernameOrEmail, password) => {
      const res = await usersApi.authenticateUser(usernameOrEmail, password);
      await applySession({ token: res.token, user: res.user, agreementRequired: res.agreementRequired });
      return res;
    },
    [applySession],
  );

  const signUp = useCallback(
    async (form) => {
      const res = await usersApi.createUserAccount(form);
      await applySession({ token: res.token, user: res.user, agreementRequired: res.agreementRequired });
      return res;
    },
    [applySession],
  );

  const signOut = useCallback(async () => {
    try {
      await usersApi.endSession();
    } catch {
      // Signing out locally still works if the server can't be reached.
    }
    await applySession(null);
  }, [applySession]);

  const acceptAgreement = useCallback(
    async (version) => {
      const user = await usersApi.acceptAgreement(version);
      await applySession({ token: state.token, user, agreementRequired: false });
    },
    [applySession, state.token],
  );

  const refreshUser = useCallback(async () => {
    const user = await usersApi.getMe();
    await applySession({ token: state.token, user, agreementRequired: false });
    return user;
  }, [applySession, state.token]);

  const value = useMemo(
    () => ({ ...state, isSignedIn: Boolean(state.token), signIn, signUp, signOut, acceptAgreement, refreshUser }),
    [state, signIn, signUp, signOut, acceptAgreement, refreshUser],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  return useContext(AuthContext);
}
