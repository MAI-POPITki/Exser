import { Navigate, useLocation } from "react-router-dom";
import type { ReactNode } from "react";
import { useAuth } from "../context/AuthContext";
import { LoadingSpinner } from "./LoadingSpinner";

export function ProtectedRoute({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth();
  const location = useLocation();

  if (loading) {
    return <LoadingSpinner label="Проверка авторизации..." />;
  }

  if (!user) {
    return <Navigate to="/auth/login" state={{ from: location.pathname + location.search }} replace />;
  }

  return <>{children}</>;
}
