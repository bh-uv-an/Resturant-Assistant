import { createContext, useContext, useEffect, useState } from "react";
import { api, tokenStore } from "@/lib/api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);

  useEffect(() => {
    let active = true;
    let requestId = 0;
    const restoreUser = async () => {
      const currentRequest = ++requestId;
      if (!tokenStore.get()) {
        setUser(undefined);
        return;
      }
      setUser(null);
      try {
        const { data } = await api.get("/auth/me");
        if (active && currentRequest === requestId) setUser(data);
      } catch (error) {
        if (error.response?.status !== 401) {
          console.error("Failed to restore the authentication session.", error);
        }
        if (active && currentRequest === requestId) setUser(undefined);
      }
    };
    const handleLogout = () => {
      requestId += 1;
      tokenStore.clearActive();
      setUser(undefined);
    };

    window.addEventListener("auth:logout", handleLogout);
    window.addEventListener("auth:session-changed", restoreUser);
    restoreUser();

    return () => {
      active = false;
      window.removeEventListener("auth:logout", handleLogout);
      window.removeEventListener("auth:session-changed", restoreUser);
    };
  }, []);

  const login = async (email, password) => {
    const { data } = await api.post("/auth/login", { email, password });
    tokenStore.set(data.access_token);
    setUser(data.user);
    window.dispatchEvent(new Event("auth:session-changed"));
    return data.user;
  };

  const register = async (details) => {
    const { data } = await api.post("/auth/register", details);
    tokenStore.set(data.access_token);
    setUser(data.user);
    window.dispatchEvent(new Event("auth:session-changed"));
    return data.user;
  };

  const logout = () => {
    tokenStore.clear();
    setUser(undefined);
  };

  const value = {
    user,
    login,
    register,
    logout,
    isStaff: user?.role === "admin" || user?.role === "staff",
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (context === null) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
}