import axios from "axios";

const PLATFORM_TOKEN_KEY = "restaurant_platform_admin_token";
const platformApi = axios.create({
  baseURL: `${process.env.REACT_APP_BACKEND_URL}/api/v1`,
  timeout: 20000,
});

platformApi.interceptors.request.use((config) => {
  const token = sessionStorage.getItem(PLATFORM_TOKEN_KEY);
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

platformApi.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      sessionStorage.removeItem(PLATFORM_TOKEN_KEY);
      window.dispatchEvent(new Event("platform:logout"));
    }
    return Promise.reject(error);
  },
);

export { PLATFORM_TOKEN_KEY, platformApi };
