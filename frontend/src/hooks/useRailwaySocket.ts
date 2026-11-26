// src/hooks/useRailwaySocket.ts
// ============================================================
// REAL-TIME WEBSOCKET HOOK
//
// Connects to the backend WebSocket.
// Falls back gracefully when the backend is offline.
// Auto-reconnects every 5 s on disconnect.
// ============================================================

import { useEffect, useRef, useState, useCallback } from "react";
import {
  WS_URL,
  NetworkState,
  MOCK_STATE,
  fetchNetworkState,
} from "../api/railwayApi";

export type ConnectionStatus = "CONNECTING" | "LIVE" | "OFFLINE";

interface UseRailwaySocketResult {
  state: NetworkState;
  connectionStatus: ConnectionStatus;
  reconnect: () => void;
}

export function useRailwaySocket(): UseRailwaySocketResult {
  const [networkState, setNetworkState] = useState<NetworkState>(MOCK_STATE);
  const [connectionStatus, setConnectionStatus] =
    useState<ConnectionStatus>("CONNECTING");

  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const mountedRef = useRef(true);

  const connect = useCallback(() => {
    if (!mountedRef.current) return;

    // Close any existing connection
    if (wsRef.current) {
      wsRef.current.onclose = null;
      wsRef.current.close();
      wsRef.current = null;
    }

    setConnectionStatus("CONNECTING");

    const ws = new WebSocket(WS_URL);
    wsRef.current = ws;

    ws.onopen = () => {
      if (!mountedRef.current) return;
      setConnectionStatus("LIVE");
      if (reconnectTimer.current) {
        clearTimeout(reconnectTimer.current);
        reconnectTimer.current = null;
      }
    };

    ws.onmessage = (event) => {
      if (!mountedRef.current) return;
      try {
        const msg = JSON.parse(event.data as string);
        if (
          msg.type === "STATE_UPDATE" ||
          msg.type === "INCIDENT_CREATED" ||
          msg.type === "INCIDENT_RESOLVED" ||
          msg.type === "RESET"
        ) {
          setNetworkState(msg.data as NetworkState);
        }
      } catch {
        // malformed message — ignore
      }
    };

    ws.onerror = () => {
      // Will be followed by onclose
    };

    ws.onclose = () => {
      if (!mountedRef.current) return;
      setConnectionStatus("OFFLINE");

      // Try to get a REST snapshot while offline
      fetchNetworkState().then(({ data, live }) => {
        if (!mountedRef.current) return;
        setNetworkState(data);
        if (!live) {
          // Backend fully offline — schedule reconnect
          reconnectTimer.current = setTimeout(() => {
            if (mountedRef.current) connect();
          }, 5000);
        }
      });
    };
  }, []);

  useEffect(() => {
    mountedRef.current = true;
    connect();

    return () => {
      mountedRef.current = false;
      if (reconnectTimer.current) clearTimeout(reconnectTimer.current);
      if (wsRef.current) {
        wsRef.current.onclose = null;
        wsRef.current.close();
      }
    };
  }, [connect]);

  return {
    state: networkState,
    connectionStatus,
    reconnect: connect,
  };
}
