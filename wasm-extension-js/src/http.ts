import {
  HttpRequest,
  HttpResponse,
  BatchHttpRequest,
} from "./protos/extensions_pb.js";
import { hostBatchHttpRequest } from "./generated_api.js";

/**
 * Describes one request inside a {@link batchFetch} call.
 */
export interface BatchFetchRequest {
  /** Target URL. Its host must match `allowed_hosts` in the manifest. */
  url: string;
  /** HTTP verb such as `"GET"` or `"POST"`. */
  method?: string;
  /** Per-request HTTP headers. */
  headers?: Record<string, string>;
  /** Optional raw or UTF-8 string request body. */
  body?: Uint8Array | string;
  /** Optional per-request timeout in milliseconds. */
  timeoutMs?: number;
}

/**
 * Shared defaults applied to every request in a {@link batchFetch} call.
 */
export interface BatchFetchOptions {
  /** Headers merged into each request. Per-request headers win on conflicts. */
  headers?: Record<string, string>;
  /** Default timeout in milliseconds when a request omits `timeoutMs`. */
  timeoutMs?: number;
}

/**
 * Response object returned for each entry in {@link batchFetch}.
 */
export class BatchFetchResponse {
  /** Numeric HTTP status code. */
  readonly status: number;
  /** HTTP status reason phrase. */
  readonly statusText: string;
  /** Response headers keyed by header name. */
  readonly headers: Record<string, string>;
  /** Raw response body bytes. */
  readonly body: Uint8Array;

  constructor(resp: HttpResponse) {
    this.status = resp.statusCode;
    this.statusText = resp.statusText;
    this.headers = resp.headers;
    this.body = resp.body;
  }

  /** Returns `true` when `status` is in the 200-299 range. */
  get ok(): boolean {
    return this.status >= 200 && this.status < 300;
  }

  /** Decodes the response body as UTF-8 text. */
  async text(): Promise<string> {
    return new TextDecoder().decode(this.body);
  }

  /** Parses the response body as JSON. */
  async json<T = any>(): Promise<T> {
    const txt = await this.text();
    return JSON.parse(txt);
  }

  /** Returns a copy of the raw body bytes as an `ArrayBufferLike`. */
  async arrayBuffer(): Promise<ArrayBufferLike> {
    return this.body.buffer.slice(
      this.body.byteOffset,
      this.body.byteOffset + this.body.byteLength,
    );
  }
}

export type BatchFetchSettledResult =
  | { status: "fulfilled"; value: BatchFetchResponse }
  | { status: "rejected"; reason: Error };

/**
 * Executes multiple HTTP requests in a single host batch call and returns
 * per-request settled results preserving 1:1 index alignment.
 */
export async function batchFetchSettled(
  requests: (string | BatchFetchRequest)[],
  options?: BatchFetchOptions,
): Promise<BatchFetchSettledResult[]> {
  if (requests.length === 0) {
    return [];
  }
  const protoRequests: HttpRequest[] = requests.map((req) => {
    if (typeof req === "string") {
      return new HttpRequest({
        url: req,
        method: "GET",
        headers: options?.headers ?? {},
        timeoutMs: options?.timeoutMs ? BigInt(options.timeoutMs) : undefined,
      });
    }
    const bodyBytes =
      req.body instanceof Uint8Array
        ? req.body
        : typeof req.body === "string"
          ? new TextEncoder().encode(req.body)
          : undefined;

    return new HttpRequest({
      url: req.url,
      method: (req.method ?? "GET").toUpperCase(),
      headers: {
        ...(options?.headers ?? {}),
        ...(req.headers ?? {}),
      },
      body: bodyBytes,
      timeoutMs: req.timeoutMs
        ? BigInt(req.timeoutMs)
        : options?.timeoutMs
          ? BigInt(options.timeoutMs)
          : undefined,
    });
  });

  const batchReq = new BatchHttpRequest({
    requests: protoRequests,
  });

  const batchResp = await hostBatchHttpRequest(batchReq);
  if (!batchResp) {
    throw new Error("Failed to execute batch HTTP request: no response from host");
  }
  if (batchResp.error) {
    throw new Error(batchResp.error);
  }

  return batchResp.responses.map((item, i): BatchFetchSettledResult => {
    if (item.result.case === "response" && item.result.value) {
      return { status: "fulfilled", value: new BatchFetchResponse(item.result.value) };
    }
    if (item.result.case === "error") {
      return { status: "rejected", reason: new Error(`Request #${i} failed: ${item.result.value}`) };
    }
    return { status: "rejected", reason: new Error(`Request #${i} returned empty HTTP result`) };
  });
}

/**
 * Executes multiple HTTP requests in a single host batch call.
 */
export async function batchFetch(
  requests: (string | BatchFetchRequest)[],
  options?: BatchFetchOptions,
): Promise<BatchFetchResponse[]> {
  const settled = await batchFetchSettled(requests, options);
  const responses: BatchFetchResponse[] = [];
  for (const item of settled) {
    if (item.status === "rejected") {
      throw item.reason;
    }
    responses.push(item.value);
  }
  return responses;
}

function resolveUrl(input: string | URL | Request): string {
  if (typeof input === "string") {
    return input;
  }
  if (input instanceof URL) {
    return input.toString();
  }
  if (typeof (input as any)?.url === "string") {
    return (input as any).url;
  }
  return String(input);
}

function resolveMethod(
  input: string | URL | Request,
  init?: RequestInit,
): string {
  if (init?.method) {
    return init.method.toUpperCase();
  }
  if (typeof (input as any)?.method === "string") {
    return (input as any).method.toUpperCase();
  }
  return "GET";
}

function appendHeaders(target: Record<string, string>, source: any): void {
  if (!source) {
    return;
  }
  if (typeof source.forEach === "function") {
    source.forEach((val: string, key: string) => {
      target[key] = val;
    });
    return;
  }
  if (typeof source[Symbol.iterator] === "function") {
    for (const item of source) {
      if (Array.isArray(item) && item.length >= 2) {
        target[item[0]] = item[1];
      }
    }
    return;
  }
  if (typeof source === "object") {
    for (const [key, value] of Object.entries(source)) {
      if (typeof value === "string") {
        target[key] = value;
      }
    }
  }
}

function resolveHeaders(
  input: string | URL | Request,
  init?: RequestInit,
): Record<string, string> {
  const headers: Record<string, string> = {};
  if (typeof (input as any)?.headers === "object") {
    appendHeaders(headers, (input as any).headers);
  }
  if (init?.headers) {
    appendHeaders(headers, init.headers);
  }
  return headers;
}

function resolveBody(
  input: string | URL | Request,
  init?: RequestInit,
): Uint8Array | string | undefined {
  const bodySource =
    init?.body !== undefined
      ? init.body
      : typeof (input as any)?.body !== "undefined"
        ? (input as any).body
        : undefined;

  if (bodySource === undefined || bodySource === null) {
    return undefined;
  }
  if (typeof bodySource === "string") {
    return bodySource;
  }
  if (bodySource instanceof Uint8Array) {
    return bodySource;
  }
  if (bodySource instanceof ArrayBuffer) {
    return new Uint8Array(bodySource);
  }
  if (ArrayBuffer.isView(bodySource)) {
    return new Uint8Array(
      bodySource.buffer,
      bodySource.byteOffset,
      bodySource.byteLength,
    );
  }
  return String(bodySource);
}

function resolveTimeout(init?: RequestInit): number | undefined {
  if (init && typeof (init as any).timeoutMs === "number") {
    return (init as any).timeoutMs;
  }
  return undefined;
}

function toBatchFetchRequest(
  input: string | URL | Request,
  init?: RequestInit,
): BatchFetchRequest {
  return {
    url: resolveUrl(input),
    method: resolveMethod(input, init),
    headers: resolveHeaders(input, init),
    body: resolveBody(input, init),
    timeoutMs: resolveTimeout(init),
  };
}

function toResponse(resp: BatchFetchResponse): Response {
  const rawBytes = resp.body;
  const textBody = new TextDecoder("utf-8").decode(rawBytes);
  const response = new Response(textBody, {
    status: resp.status,
    statusText: resp.statusText,
    headers: resp.headers,
  });
  Object.defineProperties(response, {
    arrayBuffer: {
      value: async (): Promise<ArrayBuffer> =>
        rawBytes.buffer.slice(
          rawBytes.byteOffset,
          rawBytes.byteOffset + rawBytes.byteLength,
        ) as ArrayBuffer,
    },
    bytes: {
      value: async (): Promise<Uint8Array> => new Uint8Array(rawBytes),
    },
    clone: {
      value: (): Response => toResponse(resp),
    },
  });
  return response;
}

/**
 * Performs an HTTP request via the Moosync host network runner using a standard Fetch-compatible API.
 */
export async function fetch(
  input: string | URL | Request,
  init?: RequestInit,
): Promise<Response> {
  const batchReq = toBatchFetchRequest(input, init);
  const responses = await batchFetch([batchReq]);
  if (!responses || responses.length === 0) {
    throw new Error("Host runner returned empty response");
  }
  return toResponse(responses[0]);
}

if (typeof globalThis !== "undefined") {
  (globalThis as any).fetch = fetch;
}
