import { toast } from "sonner";
import { HISTOCK_BACKEND_URL } from "@/constants/api";

// API error type
export class ApiError extends Error {
  public status: number;
  public details?: unknown;

  constructor(message: string, status: number, details?: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.details = details;
  }
}

export interface ApiResponse<T> {
  code: number;
  data: T;
  msg: string;
}

// request config interface
export interface RequestConfig {
  headers?: Record<string, string>;
  signal?: AbortSignal;
  keepalive?: boolean;
  wrapError?: boolean;
}

export const getServerUrl = (endpoint: string) => {
  if (endpoint.startsWith("http")) return endpoint;

  return `${HISTOCK_BACKEND_URL}${endpoint.startsWith("/") ? endpoint : `/${endpoint}`}`;
};

class ApiClient {
  // default config
  private config: RequestConfig = {
    headers: {
      "Content-Type": "application/json",
    },
  };

  private async handleResponse<T>(
    response: Response,
    wrapError: boolean,
  ): Promise<T> {
    if (wrapError && !response.ok) {
      const errorData = await response.json().catch(() => ({}));
      const message = JSON.stringify(
        errorData.message ||
          errorData.detail ||
          response.statusText ||
          `HTTP ${response.status}`,
      );

      toast.error(message);

      throw new ApiError(message, response.status, errorData);
    }

    const contentType = response.headers.get("content-type");
    if (contentType?.includes("application/json")) {
      return response.json();
    }

    return response.text() as unknown as T;
  }

  private async request<T>(
    method: string,
    endpoint: string,
    data?: unknown,
    config: RequestConfig = {},
  ): Promise<T> {
    const headers: Record<string, string> = {
      ...(this.config.headers ?? {}),
      ...(config.headers ?? {}),
    };
    const mergedConfig = { ...this.config, ...config, headers };
    const url = getServerUrl(endpoint);

    // prepare request config
    const requestConfig: RequestInit = {
      method,
      headers,
      signal: mergedConfig.signal,
      keepalive: mergedConfig.keepalive,
    };

    // add request body
    if (data && ["POST", "PUT", "PATCH"].includes(method)) {
      if (data instanceof FormData) {
        delete headers["Content-Type"];
        requestConfig.body = data;
      } else {
        requestConfig.body = JSON.stringify(data);
      }
    }

    const response = await fetch(url, requestConfig);

    return this.handleResponse<T>(response, config.wrapError ?? true);
  }

  async get<T>(endpoint: string, config?: RequestConfig): Promise<T> {
    return this.request<T>("GET", endpoint, undefined, config);
  }

  async post<T>(
    endpoint: string,
    data?: unknown,
    config?: RequestConfig,
  ): Promise<T> {
    return this.request<T>("POST", endpoint, data, config);
  }

  async put<T>(
    endpoint: string,
    data?: unknown,
    config?: RequestConfig,
  ): Promise<T> {
    return this.request<T>("PUT", endpoint, data, config);
  }

  async patch<T>(
    endpoint: string,
    data?: unknown,
    config?: RequestConfig,
  ): Promise<T> {
    return this.request<T>("PATCH", endpoint, data, config);
  }

  async delete<T>(endpoint: string, config?: RequestConfig): Promise<T> {
    return this.request<T>("DELETE", endpoint, undefined, config);
  }

  // file upload
  async upload<T>(
    endpoint: string,
    formData: FormData,
    config?: RequestConfig,
  ): Promise<T> {
    return this.request<T>("POST", endpoint, formData, config);
  }
}

// default API client for the local backend
export const apiClient = new ApiClient();
