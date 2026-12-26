import type { JSONContent } from "@tiptap/react";

export type Role = "owner" | "editor" | "viewer";
export type ShareRole = "editor" | "viewer";

export interface User {
  id: string;
  name: string;
  email: string;
}

export interface DocumentSummary {
  id: string;
  title: string;
  role: Role;
  owner: User;
  shared_with_count: number;
  revision: number;
  updated_at: string;
  updated_by: User;
}

export interface FullDocument extends DocumentSummary {
  content: JSONContent;
}

export interface Imported {
  title: string;
  content: JSONContent;
  warnings: string[];
}

export interface Share {
  user: User;
  role: ShareRole;
}

export interface DemoAccount {
  name: string;
  email: string;
  password: string;
}

/** Status 0 means that the server could not be reached. */
export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

export function messageOf(error: unknown): string {
  return error instanceof Error ? error.message : "Something went wrong. Try again.";
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const isForm = body instanceof FormData;
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: body && !isForm ? { "Content-Type": "application/json" } : undefined,
      body: isForm ? body : body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError(0, "The server could not be reached. Check your connection.");
  }
  if (!response.ok) {
    const detail = await response
      .json()
      .then((json) => json.detail)
      .catch(() => null);
    throw new ApiError(
      response.status,
      typeof detail === "string" ? detail : `The server had a problem (${response.status}).`,
    );
  }
  return response.status === 204 ? (undefined as T) : response.json();
}

function fileForm(file: File): FormData {
  const form = new FormData();
  form.append("file", file);
  return form;
}

export const api = {
  me: () => request<User>("GET", "/auth/me"),
  login: (email: string, password: string) =>
    request<User>("POST", "/auth/login", { email, password }),
  logout: () => request<void>("POST", "/auth/logout"),
  demoAccounts: () => request<DemoAccount[]>("GET", "/auth/demo-accounts"),

  listDocuments: () => request<DocumentSummary[]>("GET", "/documents"),
  createDocument: (body: { title?: string; content?: JSONContent } = {}) =>
    request<FullDocument>("POST", "/documents", body),
  getDocument: (id: string) => request<FullDocument>("GET", `/documents/${id}`),
  rename: (id: string, title: string) =>
    request<FullDocument>("PUT", `/documents/${id}/title`, { title }),
  saveContent: (id: string, content: JSONContent, base_revision: number) =>
    request<FullDocument>("PUT", `/documents/${id}/content`, { content, base_revision }),
  deleteDocument: (id: string) => request<void>("DELETE", `/documents/${id}`),

  importAsDocument: (file: File) =>
    request<FullDocument & Imported>("POST", "/imports/document", fileForm(file)),
  convertFile: (file: File) => request<Imported>("POST", "/imports/content", fileForm(file)),

  listShares: (id: string) => request<Share[]>("GET", `/documents/${id}/shares`),
  share: (id: string, email: string, role: ShareRole) =>
    request<Share>("PUT", `/documents/${id}/shares`, { email, role }),
  removeShare: (id: string, userId: string) =>
    request<void>("DELETE", `/documents/${id}/shares/${userId}`),
};

export const ACCEPTED_FILES = ".txt,.md,.docx";
export const FILE_HINT = "Word (.docx), Markdown (.md) or text (.txt), up to 2 MB";
