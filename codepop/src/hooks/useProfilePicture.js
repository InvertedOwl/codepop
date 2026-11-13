// The signed-in user's profile picture as an <Image> source, or null (show an icon instead).
// getProfilePicture (api/users.js) is a planned endpoint that returns no picture until the backend
// serves it.
// Owner: Dev B (Accounts & Admin).
import { useEffect, useState } from 'react';

import { getProfilePicture } from '../api/users';
import { useAuth } from '../context/AuthContext';

export default function useProfilePicture() {
  const { user, isSignedIn } = useAuth();
  const [picture, setPicture] = useState(null);

  useEffect(() => {
    setPicture(null);
    if (!isSignedIn) return undefined;
    let active = true;
    getProfilePicture()
      .then((res) => active && setPicture(res.picture))
      .catch(() => {}); // no picture is fine; the icon stays
    return () => {
      active = false;
    };
  }, [isSignedIn, user?.id]);

  return picture;
}
