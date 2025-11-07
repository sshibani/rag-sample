// HTTP utilities for API calls

export class HttpError extends Error {
  constructor(
    message: string,
    public status: number,
    public detail?: string
  ) {
    super(message);
    this.name = 'HttpError';
  }
}

export async function fetchJson<T>(
  url: string,
  options?: RequestInit
): Promise<T> {
  const response = await fetch(url, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...options?.headers,
    },
  });

  if (!response.ok) {
    let detail: string | undefined;
    try {
      const error = await response.json();
      detail = error.detail || error.message;
    } catch {
      detail = await response.text();
    }
    throw new HttpError(
      `HTTP ${response.status}: ${response.statusText}`,
      response.status,
      detail
    );
  }

  return response.json();
}

export async function postJson<T>(
  url: string,
  data: unknown,
  options?: RequestInit
): Promise<T> {
  return fetchJson<T>(url, {
    ...options,
    method: 'POST',
    body: JSON.stringify(data),
  });
}
