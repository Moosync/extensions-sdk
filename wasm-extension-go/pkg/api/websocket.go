package api

import (
	"sync"

	extensions "github.com/moosync/moosync/types/extensions"
)

type WebSocketMessage struct {
	IsBinary bool
	Text     string
	Binary   []byte
}

type WsCloseEvent struct {
	Code   *uint32
	Reason *string
	Error  *string
}

type wsConnectionHandlers struct {
	onMessage func(WebSocketMessage)
	onClose   func(WsCloseEvent)
}

var (
	wsHandlersMu           sync.Mutex
	wsHandlersMap          = make(map[uint64]*wsConnectionHandlers)
	defaultWebSocketClient = &WebSocketClient{}
)

type WebSocketClient struct {
	ConnectionID uint64
}

func ConnectWebSocket(url string) (*WebSocketClient, error) {
	return ConnectWebSocketWithOptions(url, nil, nil)
}

func ConnectWebSocketWithOptions(url string, headers map[string]string, protocols []string) (*WebSocketClient, error) {
	resp, err := HostWsConnect(&extensions.WsConnectRequest{
		Url:       url,
		Headers:   headers,
		Protocols: protocols,
	})
	if err != nil {
		return nil, err
	}
	return &WebSocketClient{
		ConnectionID: resp.ConnectionId,
	}, nil
}

func updateWsHandler(connectionID uint64, fn func(*wsConnectionHandlers)) {
	wsHandlersMu.Lock()
	defer wsHandlersMu.Unlock()
	entry, ok := wsHandlersMap[connectionID]
	if !ok {
		entry = &wsConnectionHandlers{}
		wsHandlersMap[connectionID] = entry
	}
	fn(entry)
}

func (c *WebSocketClient) OnMessage(cb func(WebSocketMessage)) {
	updateWsHandler(c.ConnectionID, func(entry *wsConnectionHandlers) {
		entry.onMessage = cb
	})
}

func (c *WebSocketClient) OnClose(cb func(WsCloseEvent)) {
	updateWsHandler(c.ConnectionID, func(entry *wsConnectionHandlers) {
		entry.onClose = cb
	})
}

func (c *WebSocketClient) Remove() {
	wsHandlersMu.Lock()
	defer wsHandlersMu.Unlock()
	delete(wsHandlersMap, c.ConnectionID)
}

func (c *WebSocketClient) SendText(text string) error {
	_, err := HostWsSend(&extensions.WsSendRequest{
		ConnectionId: c.ConnectionID,
		Payload: &extensions.WsSendRequest_Text{
			Text: text,
		},
	})
	return err
}

func (c *WebSocketClient) SendBinary(data []byte) error {
	_, err := HostWsSend(&extensions.WsSendRequest{
		ConnectionId: c.ConnectionID,
		Payload: &extensions.WsSendRequest_Binary{
			Binary: data,
		},
	})
	return err
}

func (c *WebSocketClient) Close(code *uint32, reason *string) error {
	c.Remove()
	_, err := HostWsClose(&extensions.WsCloseRequest{
		ConnectionId: c.ConnectionID,
		Code:         code,
		Reason:       reason,
	})
	return err
}

func (*WebSocketClient) handleEvent(req *extensions.WsEventRequest) {
	if req == nil {
		return
	}
	switch ev := req.Event.(type) {
	case *extensions.WsEventRequest_Text:
		wsHandlersMu.Lock()
		var cb func(WebSocketMessage)
		if entry, ok := wsHandlersMap[req.ConnectionId]; ok {
			cb = entry.onMessage
		}
		wsHandlersMu.Unlock()
		if cb != nil {
			cb(WebSocketMessage{IsBinary: false, Text: ev.Text})
		}
	case *extensions.WsEventRequest_Binary:
		wsHandlersMu.Lock()
		var cb func(WebSocketMessage)
		if entry, ok := wsHandlersMap[req.ConnectionId]; ok {
			cb = entry.onMessage
		}
		wsHandlersMu.Unlock()
		if cb != nil {
			cb(WebSocketMessage{IsBinary: true, Binary: ev.Binary})
		}
	case *extensions.WsEventRequest_Closed:
		wsHandlersMu.Lock()
		var cb func(WsCloseEvent)
		if entry, ok := wsHandlersMap[req.ConnectionId]; ok {
			cb = entry.onClose
			delete(wsHandlersMap, req.ConnectionId)
		}
		wsHandlersMu.Unlock()
		if cb != nil && ev.Closed != nil {
			cb(WsCloseEvent{
				Code:   ev.Closed.Code,
				Reason: ev.Closed.Reason,
				Error:  ev.Closed.Error,
			})
		}
	}
}
