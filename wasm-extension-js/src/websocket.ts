import {
  WsConnectRequest,
  WsSendRequest,
  WsCloseRequest,
  WsEventRequest,
} from "./protos/extensions_pb.js";
import {
  hostWsConnect,
  hostWsSend,
  hostWsClose,
} from "./generated_api.js";

export interface WebSocketMessage {
  isBinary: boolean;
  text?: string;
  binary?: Uint8Array;
}

export interface WsCloseEvent {
  code?: number;
  reason?: string;
  error?: string;
}

export interface WsConnectOptions {
  headers?: Record<string, string>;
  protocols?: string[];
}

interface ConnectionHandlers {
  onMessage?: (message: WebSocketMessage) => void | Promise<void>;
  onClose?: (event: WsCloseEvent) => void | Promise<void>;
}

/**
 * Client for managing a host-mediated WebSocket connection and its event callbacks.
 */
export class WebSocketClient {
  private static handlers = new Map<bigint, ConnectionHandlers>();

  constructor(readonly connectionId: bigint) {}

  /**
   * Opens a new WebSocket connection to the specified URL via the host.
   */
  static async connect(
    url: string,
    options?: WsConnectOptions,
  ): Promise<WebSocketClient> {
    const res = await hostWsConnect(
      new WsConnectRequest({
        url,
        headers: options?.headers ?? {},
        protocols: options?.protocols ?? [],
      }),
    );
    if (!res) {
      throw new Error("Failed to connect websocket: no response from host");
    }
    return new WebSocketClient(res.connectionId);
  }

  static async handleEvent(req: WsEventRequest): Promise<void> {
    const connectionId = req.connectionId;
    const entry = this.handlers.get(connectionId);
    if (!req.event.case) return;

    if (req.event.case === "text") {
      if (entry?.onMessage) {
        await entry.onMessage({ isBinary: false, text: req.event.value });
      }
      return;
    }

    if (req.event.case === "binary") {
      if (entry?.onMessage) {
        await entry.onMessage({ isBinary: true, binary: req.event.value });
      }
      return;
    }

    if (req.event.case === "closed") {
      this.handlers.delete(connectionId);
      if (entry?.onClose) {
        const closed = req.event.value;
        await entry.onClose({
          code: closed.code,
          reason: closed.reason,
          error: closed.error,
        });
      }
    }
  }

  private setHandler<K extends keyof ConnectionHandlers>(
    key: K,
    callback: ConnectionHandlers[K],
  ): void {
    const entry = WebSocketClient.handlers.get(this.connectionId) ?? {};
    entry[key] = callback;
    WebSocketClient.handlers.set(this.connectionId, entry);
  }

  /**
   * Registers a callback invoked when a text or binary frame is received.
   */
  onMessage(
    callback: (message: WebSocketMessage) => void | Promise<void>,
  ): void {
    this.setHandler("onMessage", callback);
  }

  /**
   * Registers a callback invoked when the WebSocket connection closes or errors.
   */
  onClose(callback: (event: WsCloseEvent) => void | Promise<void>): void {
    this.setHandler("onClose", callback);
  }

  /**
   * Sends a UTF-8 text frame over the WebSocket connection.
   */
  async sendText(text: string): Promise<void> {
    await hostWsSend(
      new WsSendRequest({
        connectionId: this.connectionId,
        payload: { case: "text", value: text },
      }),
    );
  }

  /**
   * Sends a binary frame over the WebSocket connection.
   */
  async sendBinary(data: Uint8Array): Promise<void> {
    await hostWsSend(
      new WsSendRequest({
        connectionId: this.connectionId,
        payload: { case: "binary", value: data },
      }),
    );
  }

  /**
   * Closes the WebSocket connection with an optional close code and reason.
   */
  async close(code?: number, reason?: string): Promise<void> {
    WebSocketClient.handlers.delete(this.connectionId);
    await hostWsClose(
      new WsCloseRequest({
        connectionId: this.connectionId,
        code: code ?? undefined,
        reason: reason ?? undefined,
      }),
    );
  }
}
