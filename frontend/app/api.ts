const API = "http://127.0.0.1:8000";

async function request(path: string, init?: RequestInit) {
  const res = await fetch(API + path, init).catch(() => {
    throw new Error("The request failed. Check the uvicorn terminal.");
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const d = data.detail;
    throw new Error(Array.isArray(d)
      ? d.map((x) => x.message ?? x.msg).join("; ")
      : d ?? `Error ${res.status}`);
  }
  return data;
}

const withBody = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

export const get = (path: string) => request(path);
export const post = (path: string, body: unknown) => request(path, withBody("POST", body));
export const patch = (path: string, body: unknown) => request(path, withBody("PATCH", body));
export const del = (path: string) => request(path, { method: "DELETE" });