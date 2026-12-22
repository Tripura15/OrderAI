import axios from "axios";

const API_ORIGIN = (
  import.meta.env.VITE_API_URL || "http://127.0.0.1:8001"
).replace(/\/+$/, "");

const api = axios.create({
  baseURL: API_ORIGIN.endsWith("/api") ? API_ORIGIN : `${API_ORIGIN}/api`,
  timeout: 60000,
});

export const resolveAssetUrl = (path) => {
  if (!path) return "";
  if (path.startsWith("http://") || path.startsWith("https://")) return path;
  const origin = API_ORIGIN.endsWith("/api")
    ? API_ORIGIN.slice(0, -4)
    : API_ORIGIN;
  return `${origin}${path.startsWith("/") ? path : `/${path}`}`;
};

export const fetchHealth = async () => (await api.get("/health")).data;
export const fetchSettings = async () => (await api.get("/settings")).data;
export const fetchDashboardStats = async () =>
  (await api.get("/dashboard/stats")).data;

export const fetchProducts = async (params = {}) =>
  (await api.get("/products", { params })).data;

export const fetchCustomers = async (params = {}) =>
  (await api.get("/customers", { params })).data;

export const fetchOrders = async (params = {}) =>
  (await api.get("/orders", { params })).data;

export const fetchOrderById = async (orderId) =>
  (await api.get(`/orders/${orderId}`)).data;

export const uploadOrderDocument = async (file) => {
  const formData = new FormData();
  formData.append("file", file);
  return (
    await api.post("/orders/upload", formData, {
      headers: { "Content-Type": "multipart/form-data" },
    })
  ).data;
};

export const extractOrder = async (payload) =>
  (await api.post("/orders/extract", payload)).data;

export const validateOrderDraft = async (payload) =>
  (await api.post("/orders/validate", payload)).data;

export const updateDraftOrder = async (orderId, payload) =>
  (await api.put(`/orders/${orderId}`, payload)).data;

export const submitClarificationReply = async (orderId, message) =>
  (await api.post(`/orders/${orderId}/clarify`, { message })).data;

export const submitFollowUp = async (orderId, message) =>
  (await api.post(`/orders/${orderId}/follow-up`, { message })).data;

export const fetchOrderMessages = async (orderId) =>
  (await api.get(`/orders/${orderId}/messages`)).data;

export const fetchOrderChanges = async (orderId) =>
  (await api.get(`/orders/${orderId}/changes`)).data;

export const fetchAuditLogs = async (params = {}) =>
  (await api.get("/audit-logs", { params })).data;

export const confirmOrder = async (orderId) =>
  (await api.post(`/orders/${orderId}/confirm`)).data;

export const deleteOrder = async (orderId) =>
  (await api.delete(`/orders/${orderId}`)).data;

export const exportOrdersFile = async (format = "csv", params = {}) => {
  const response = await api.get("/orders/export", {
    params: { format, ...params },
    responseType: "blob",
  });
  const ext = format === "xlsx" ? "xlsx" : "csv";
  const url = window.URL.createObjectURL(new Blob([response.data]));
  const link = document.createElement("a");
  link.href = url;
  link.setAttribute("download", `orderai_orders.${ext}`);
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(url);
};

export default api;
