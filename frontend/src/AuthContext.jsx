import { createContext, useContext, useEffect, useState } from "react";
import { apiRequest, clearToken, getToken, saveToken } from "./api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  // On first load: if a token exists, ask the backend who it belongs to.
  useEffect(() => {
    async function loadUser() {
      if (!getToken()) {
        setLoading(false);
        return;
      }
      try {
        setUser(await apiRequest("/api/auth/me"));
      } catch {
        clearToken();
        setUser(null);
      }
      setLoading(false);
    }
    loadUser();
  }, []);

  async function login(email, password, remember) {
    const data = await apiRequest("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password, remember_me: remember }),
    });
    saveToken(data.access_token, remember);
    setUser(data.user);
  }

  async function signup(fullName, email, password, confirmPassword) {
    const data = await apiRequest("/api/auth/signup", {
      method: "POST",
      body: JSON.stringify({
        full_name: fullName,
        email,
        password,
        confirm_password: confirmPassword,
      }),
    });
    saveToken(data.access_token, true);
    setUser(data.user);
  }

  function logout() {
    clearToken();
    setUser(null);
  }

  function updateUser(updated) {
    setUser(updated);
  }

  return (
    <AuthContext.Provider value={{ user, loading, login, signup, logout, updateUser }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}