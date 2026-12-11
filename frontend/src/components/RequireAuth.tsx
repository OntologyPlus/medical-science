import { Navigate, Outlet, useLocation } from 'react-router-dom';

/**
 * Previously every route under AppLayout rendered with no auth check at all —
 * anyone with the URL could browse the app without a token. This gate makes
 * a missing token redirect to /login instead.
 */
export default function RequireAuth() {
  const location = useLocation();
  const token = localStorage.getItem('access_token');

  if (!token) {
    return <Navigate to="/login" replace state={{ from: location }} />;
  }

  return <Outlet />;
}
