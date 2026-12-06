import axios from "axios";

export const api = axios.create({
  baseURL:
    import.meta.env.VITE_API_BASE_URL ??
    "http://localhost:8000/api/v1",

  timeout: 15000,

  headers: {
    "Content-Type": "application/json"
  }
});

export async function checkBackend(): Promise<boolean> {
  try {
    await axios.get("http://localhost:8000/health", {
      timeout: 3000
    });

    return true;
  } catch {
    return false;
  }
}

export async function getDashboard() {
    const response = await api.get("/dashboard/summary");
    return response.data;
}

export async function getClients(offset = 0, limit = 50) {
    const response = await api.get("/clients", { params: { offset, limit } });
    return response.data;
}

export async function getAssets(offset = 0, limit = 100) {
    const response = await api.get("/assets", { params: { offset, limit } });
    return response.data;
}

export async function getOrders(offset = 0, limit = 50, clientId?: number) {
    const response = await api.get("/orders", {
      params: { offset, limit, client_id: clientId }
    });
    return response.data;
}

export async function getAudit(offset = 0, limit = 50, clientId?: number) {
    const response = await api.get("/audit", {
      params: { offset, limit, client_id: clientId }
    });
    return response.data;
}

export async function getSimulation(runId: number) {
    const response = await api.get(`/simulations/${runId}`);
    return response.data;
}

export async function getSimulations(offset = 0, limit = 50) {
  const response = await api.get("/simulations", { params: { offset, limit } });
  return response.data;
}

export async function getSimulationMonths(runId: number) {
    const response = await api.get(`/simulations/${runId}/months`);
    return response.data;
}

export async function createSimulation(payload: Record<string, unknown>) {
    const response = await api.post("/simulations", payload);
    return response.data;
}

export async function getPortfolio(clientId: number) {
  const response = await api.get(`/clients/${clientId}/portfolio`);
  return response.data;
}

export async function getPerformance(clientId: number) {
  const response = await api.get(`/clients/${clientId}/performance`);
  return response.data;
}

export async function getOptimization(clientId: number) {
  const response = await api.post(`/clients/${clientId}/optimization/recommendation`, {});
  return response.data;
}

export async function getRisk(clientId: number) {
  const response = await api.post(`/clients/${clientId}/risk/analyze`, {});
  return response.data;
}

export async function runWorkflow(clientId: number) {
  const response = await api.post(`/clients/${clientId}/workflow`, {});
  return response.data;
}