import dashboardMock from "../mocks/dashboard.json";
import transactionsMock from "../mocks/transactions.json";
import insightsMock from "../mocks/insights.json";
import questsMock from "../mocks/quests.json";
import rewardsMock from "../mocks/rewards.json";
export const USE_MOCK = true;
const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";
async function request(path, options = {}) {
  const response = await fetch(`${API_URL}${path}`, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) }, ...options
  });
  if (!response.ok) throw new Error(`API request failed: ${response.status}`);
  return response.json();
}
export const getDashboard = () => USE_MOCK ? Promise.resolve(dashboardMock) : request("/dashboard");
export const getTransactions = () => USE_MOCK ? Promise.resolve(transactionsMock) : request("/transactions");
export const getInsights = () => USE_MOCK ? Promise.resolve(insightsMock) : request("/insights");
export const getQuests = () => USE_MOCK ? Promise.resolve(questsMock) : request("/quests");
export const getRewards = () => USE_MOCK ? Promise.resolve(rewardsMock) : request("/rewards");
export const addTransaction = payload => USE_MOCK ? Promise.resolve({...payload,id:`mock-${Date.now()}`}) : request("/transactions",{method:"POST",body:JSON.stringify(payload)});
export const completeQuest = id => USE_MOCK ? Promise.resolve({id,completed:true}) : request(`/quests/${id}/complete`,{method:"POST"});
