import { useState, useEffect, useCallback, useRef } from "react";
import "./App.css";

// ─────────────────────────────────────────────────────────────
// TYPES
// ─────────────────────────────────────────────────────────────
type Status = "ON TIME" | "DELAYED" | "REROUTED" | "STOPPED" | "ARRIVED";
type Tab    = "simulation" | "analytics";

interface Train {
  id: string;
  name: string;
  coaches: number;
  routeIndex: number;   // index in current_route of the station train is AT
  segProg: number;      // 0‥1 progress toward next station
  dwellSecs: number;    // simulated seconds left dwelling at current station
  status: Status;
  stopped: boolean;     // frozen by incident
  queued: boolean;      // waiting in release-queue after incident clears
  rerouted: boolean;
  rerouteReason: string;
  currentRoute: string[];
  plannedRoute: string[];
  delaySecs: number;    // total accumulated delay in sim-seconds
  aiApplied: boolean;
}

interface Incident {
  id: string; type: string; from: string; to: string; severity: string;
}

// ─────────────────────────────────────────────────────────────
// NETWORK GEOMETRY  (SVG 1000 × 440)
// ─────────────────────────────────────────────────────────────
const MY = 140;   // main line Y
const AY = 320;   // alt  line Y

const SXY: Record<string, [number, number]> = {
  Solapur:     [70,  MY],
  Daund:       [250, MY],
  Uruli:       [430, MY],
  Hadapsar:    [610, MY],
  Pune:        [800, MY],
  DDCC:        [250, AY],
  Ahilyanagar: [410, AY],
  Manmad:      [565, AY],
  Kalyan:      [720, AY],
};

// Y-lane offsets so trains never overlap
const YLANE: Record<string, number> = {
  "12116": -20, "11020": -7, "12164": 7, "22106": 20,
};

// ─────────────────────────────────────────────────────────────
// SIMULATION CONSTANTS
// ─────────────────────────────────────────────────────────────
const SIM_SPEED   = 5;    // sim-seconds per real-second
const SEG_SECS    = 60;   // sim-seconds to cross one segment
const DWELL_SECS  = 20;   // sim-seconds dwelling at each station
const MAX_STOP_DL = 21600; // 06:00 max delay while stopped
const MAX_RRT_DL  = 5400;  // 01:30 max delay for rerouted trains
const MANMAD_DL   = 600;   // extra delay at Manmad for rerouted trains

const API = "http://127.0.0.1:8000";
const WSU = "ws://127.0.0.1:8000/ws";

// ─────────────────────────────────────────────────────────────
// HELPERS
// ─────────────────────────────────────────────────────────────
function lerp(a: number, b: number, t: number) { return a + (b - a) * t; }

function trainXY(t: Train): [number, number] {
  const route = t.currentRoute;
  const [cx, cy] = SXY[route[t.routeIndex]] ?? [70, MY];
  const yo = YLANE[t.id] ?? 0;
  if (t.status === "ARRIVED") return [cx, cy + yo];
  const ni = t.routeIndex + 1;
  if (ni >= route.length) return [cx, cy + yo];
  const [nx, ny] = SXY[route[ni]] ?? [cx, cy];
  return [lerp(cx, nx, t.segProg), lerp(cy, ny, t.segProg) + yo];
}

function curStation(t: Train) { return t.currentRoute[t.routeIndex] ?? ""; }
function nxtStation(t: Train) {
  const i = t.routeIndex + 1;
  return i < t.currentRoute.length ? t.currentRoute[i] : "—";
}

function fmtDelay(s: number) {
  if (s <= 0) return "No Delay";
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60);
  return `${String(h).padStart(2,"0")}:${String(m).padStart(2,"0")}`;
}

function fmtTime(iso: string) {
  try { return new Date(iso).toLocaleTimeString([], { hour:"2-digit", minute:"2-digit", second:"2-digit" }); }
  catch { return "--:--:--"; }
}

// ─────────────────────────────────────────────────────────────
// ADVANCE ONE TRAIN (called every rAF frame)
// ─────────────────────────────────────────────────────────────
function advance(t: Train, dt: number, blocked: boolean): Train {
  if (t.status === "ARRIVED") return t;

  // Stopped by incident — accumulate delay
  if (t.stopped) {
    return { ...t, delaySecs: Math.min(t.delaySecs + dt, MAX_STOP_DL) };
  }

  // Queued after clear — wait without accumulating more delay
  if (t.queued) return t;

  // Dwelling at station
  if (t.dwellSecs > 0) {
    return { ...t, dwellSecs: Math.max(0, t.dwellSecs - dt), segProg: 0 };
  }

  const ni   = t.routeIndex + 1;
  if (ni >= t.currentRoute.length) return { ...t, status: "ARRIVED", segProg: 0 };

  const cur  = t.currentRoute[t.routeIndex];
  const nxt  = t.currentRoute[ni];

  // Section blocked?
  const onBlocked = blocked && cur === "Uruli" && nxt === "Hadapsar";
  if (onBlocked) {
    return { ...t, stopped: true, status: "STOPPED", segProg: 0,
             delaySecs: Math.min(t.delaySecs + dt, MAX_STOP_DL) };
  }

  const newProg = t.segProg + dt / SEG_SECS;

  if (newProg >= 1) {
    const isLast = ni === t.currentRoute.length - 1;
    let dl = t.delaySecs;
    if (t.rerouted && nxt === "Manmad") dl = Math.min(dl + MANMAD_DL, MAX_RRT_DL);
    return {
      ...t,
      routeIndex: ni, segProg: 0,
      dwellSecs: isLast ? 0 : DWELL_SECS,
      status: isLast ? "ARRIVED" : t.rerouted ? "REROUTED" : "ON TIME",
      delaySecs: dl,
    };
  }

  return { ...t, segProg: newProg };
}

// ─────────────────────────────────────────────────────────────
// DEFAULT TRAINS  (spread across the route from the start)
// ─────────────────────────────────────────────────────────────
function defaultTrains(): Train[] {
  const base = (id: string, name: string, coaches: number,
                ri: number, sp: number): Train => ({
    id, name, coaches,
    routeIndex: ri, segProg: sp, dwellSecs: ri === 0 && sp === 0 ? DWELL_SECS : 0,
    status: "ON TIME", stopped: false, queued: false,
    rerouted: false, rerouteReason: "",
    currentRoute: ["Solapur","Daund","Uruli","Hadapsar","Pune"],
    plannedRoute:  ["Solapur","Daund","Uruli","Hadapsar","Pune"],
    delaySecs: 0, aiApplied: false,
  });
  return [
    base("12116", "Siddheshwar Express", 20, 0, 0.0),  // at Solapur
    base("11020", "Konark Express",      18, 0, 0.5),  // midway Solapur→Daund
    base("12164", "Chennai Express",     22, 1, 0.5),  // midway Daund→Uruli
    base("22106", "Indrayani Express",   19, 2, 0.2),  // just past Uruli → will hit block
  ];
}

// ─────────────────────────────────────────────────────────────
// APP
// ─────────────────────────────────────────────────────────────
export default function App() {
  const [tab,         setTab]         = useState<Tab>("simulation");
  const [trains,      setTrains]      = useState<Train[]>(defaultTrains());
  const [blocked,     setBlocked]     = useState(false);
  const [incidents,   setIncidents]   = useState<Incident[]>([]);
  const [simTime,     setSimTime]     = useState(new Date().toISOString());
  const [conn,        setConn]        = useState<"CONNECTING"|"LIVE"|"OFFLINE">("CONNECTING");
  const [selId,       setSelId]       = useState<string|null>(null);
  const [busy,        setBusy]        = useState(false);
  const [aiLog,       setAiLog]       = useState<string[]>([]);

  const trainRef   = useRef<Train[]>(defaultTrains());
  const blockedRef = useRef(false);
  const queueRef   = useRef<string[]>([]);   // ordered release queue
  const rafRef     = useRef(0);
  const lastT      = useRef(0);
  const wsRef      = useRef<WebSocket|null>(null);
  const retryRef   = useRef<ReturnType<typeof setTimeout>|null>(null);

  // sync blocked ref
  useEffect(() => { blockedRef.current = blocked; }, [blocked]);

  // ── rAF loop ──────────────────────────────────────────────
  useEffect(() => {
    function tick(now: number) {
      if (lastT.current === 0) lastT.current = now;
      const simDt = ((now - lastT.current) / 1000) * SIM_SPEED;
      lastT.current = now;

      // Advance all trains
      trainRef.current = trainRef.current.map((t) => advance(t, simDt, blockedRef.current));

      // Release-queue: check if leader has cleared Uruli→Hadapsar
      if (queueRef.current.length > 0) {
        const leadId = queueRef.current[0];
        const lead   = trainRef.current.find((t) => t.id === leadId);
        // Leader has passed Uruli when its routeIndex > 2 (index of Uruli in default route)
        // We use a generalized check: current station is Hadapsar or beyond
        const leaderCleared = !lead || (
          !lead.queued && !lead.stopped &&
          lead.routeIndex > lead.currentRoute.indexOf("Uruli")
        );

        if (leaderCleared) {
          queueRef.current = queueRef.current.slice(1);
          if (queueRef.current.length > 0) {
            const nextId = queueRef.current[0];
            trainRef.current = trainRef.current.map((t) =>
              t.id === nextId
                ? { ...t, queued: false, status: "ON TIME" as Status }
                : t
            );
          }
        }
      }

      setTrains([...trainRef.current]);
      setSimTime(new Date().toISOString());
      rafRef.current = requestAnimationFrame(tick);
    }
    rafRef.current = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(rafRef.current);
  }, []);

  // ── WebSocket ─────────────────────────────────────────────
  const connect = useCallback(() => {
    setConn("CONNECTING");
    let ws: WebSocket;
    try { ws = new WebSocket(WSU); } catch { setConn("OFFLINE"); return; }
    wsRef.current = ws;
    ws.onopen  = () => { setConn("LIVE"); if (retryRef.current) clearTimeout(retryRef.current); };
    ws.onmessage = (e) => {
      try {
        const m = JSON.parse(e.data as string);
        if (m.type === "INCIDENT_RESOLVED") setIncidents([]);
      } catch { /**/ }
    };
    ws.onerror  = () => {};
    ws.onclose  = () => { setConn("OFFLINE"); retryRef.current = setTimeout(connect, 5000); };
  }, []);

  useEffect(() => {
    connect();
    return () => {
      if (retryRef.current) clearTimeout(retryRef.current);
      if (wsRef.current) { wsRef.current.onclose = null; wsRef.current.close(); }
    };
  }, [connect]);

  // ── BLOCK ─────────────────────────────────────────────────
  const handleBlock = async () => {
    if (busy || blocked) return;
    setBusy(true);
    setBlocked(true);
    blockedRef.current = true;
    setIncidents([{ id:"INC-001", type:"TRACK_BLOCKAGE", from:"Uruli", to:"Hadapsar", severity:"HIGH" }]);

    // Snap all trains on Uruli→Hadapsar segment back to Uruli
    trainRef.current = trainRef.current.map((t) => {
      if (t.status === "ARRIVED") return t;
      const cur = t.currentRoute[t.routeIndex];
      const nxt = t.currentRoute[t.routeIndex + 1];
      if (cur === "Uruli" && nxt === "Hadapsar") {
        return { ...t, stopped: true, status: "STOPPED" as Status, segProg: 0, dwellSecs: 0 };
      }
      return t;
    });
    setTrains([...trainRef.current]);
    log("🚨 INCIDENT: Uruli → Hadapsar BLOCKED.");

    try {
      await fetch(`${API}/api/incidents`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ from_station:"Uruli", to_station:"Hadapsar", incident_type:"TRACK_BLOCKAGE", severity:"HIGH" }),
      });
    } catch { /**/ }
    setBusy(false);
  };

  // ── CLEAR ─────────────────────────────────────────────────
  const handleClear = async () => {
    if (busy || !blocked) return;
    setBusy(true);
    setBlocked(false);
    blockedRef.current = false;
    setIncidents([]);

    // Sort stopped trains: most delay first (they waited longest → go first)
    const stopped = trainRef.current
      .filter((t) => t.stopped)
      .sort((a, b) => b.delaySecs - a.delaySecs);

    if (stopped.length === 0) {
      log("✅ Section cleared. No trains were stopped.");
      try { await fetch(`${API}/api/incidents/INC-001`, { method:"DELETE" }); } catch { /**/ }
      setBusy(false);
      return;
    }

    const [first, ...rest] = stopped;

    // Release first train immediately; put the rest into the queue (queued=true)
    trainRef.current = trainRef.current.map((t) => {
      if (t.id === first.id) return { ...t, stopped: false, queued: false, status: "ON TIME" as Status };
      if (rest.some((r) => r.id === t.id)) return { ...t, stopped: false, queued: true, status: "DELAYED" as Status };
      return t;
    });
    setTrains([...trainRef.current]);

    // Set the release queue
    queueRef.current = [first.id, ...rest.map((r) => r.id)];

    log(`✅ Section cleared. ${first.id} departing first.`);
    rest.forEach((r, i) =>
      log(`⏳ ${r.id}: queued — departs after ${i === 0 ? first.id : rest[i-1].id} clears Hadapsar.`)
    );

    try { await fetch(`${API}/api/incidents/INC-001`, { method:"DELETE" }); } catch { /**/ }
    setBusy(false);
  };

  // ── RESET ─────────────────────────────────────────────────
  const handleReset = async () => {
    if (busy) return;
    setBusy(true);
    const fresh = defaultTrains();
    setBlocked(false); blockedRef.current = false;
    setIncidents([]);
    trainRef.current = fresh; queueRef.current = []; lastT.current = 0;
    setTrains([...fresh]); setAiLog([]);
    try { await fetch(`${API}/api/simulate/reset`, { method:"POST" }); } catch { /**/ }
    setBusy(false);
  };

  // ── APPLY AI ──────────────────────────────────────────────
  const handleAI = async () => {
    if (busy || !blocked) return;
    setBusy(true);
    log("🤖 AI ENGINE: Scanning held trains...");

    trainRef.current = trainRef.current.map((t) => {
      if (t.status === "ARRIVED" || t.aiApplied) return t;

      const daundI     = t.currentRoute.indexOf("Daund");
      const passedDaund = t.routeIndex > daundI;

      if (passedDaund) {
        log(`✅ ${t.id}: past Daund (at ${curStation(t)}) — no reroute needed.`);
        return { ...t, aiApplied: true };
      }

      const pos = t.currentRoute[t.routeIndex];
      const alt: string[] = pos !== "Daund" ? [pos, "Daund"] : ["Daund"];
      alt.push("DDCC","Ahilyanagar","Manmad","Kalyan","Pune");

      log(`↪ ${t.id} (${t.name}): REROUTED via ${alt.join(" → ")}`);
      return {
        ...t,
        currentRoute: alt, routeIndex: 0, segProg: 0, dwellSecs: 0,
        status: "REROUTED" as Status,
        rerouted: true, rerouteReason: "AI: TRACK_BLOCKAGE Uruli→Hadapsar",
        stopped: false, queued: false, aiApplied: true,
      };
    });
    setTrains([...trainRef.current]);
    log("🤖 AI: Decisions applied. Rerouted trains moving.");

    try { await fetch(`${API}/api/decisions/apply`, { method:"POST" }); } catch { /**/ }
    setBusy(false);
  };

  // ── REPORT ────────────────────────────────────────────────
  const handleReport = () => {
    const snap = trainRef.current;
    const lines = [
      "╔══════════════════════════════════════════════════╗",
      "║  AI RAILWAY TRAFFIC CONTROL — OPERATIONS REPORT ║",
      "╚══════════════════════════════════════════════════╝",
      `  Generated : ${new Date().toLocaleString()}`,
      `  Section   : Uruli → Hadapsar  [${blockedRef.current ? "BLOCKED" : "OPEN"}]`,
      "",
      "TRAIN STATUS",
      "─".repeat(52),
      ...snap.flatMap((t) => [
        `  ${t.id} — ${t.name}`,
        `    Type      : LHB Express`,
        `    Coaches   : ${t.coaches}`,
        `    Status    : ${t.status}`,
        `    At        : ${curStation(t)}`,
        `    Next      : ${nxtStation(t)}`,
        `    Route     : ${t.currentRoute.join(" → ")}`,
        `    Delay     : ${fmtDelay(t.delaySecs)}`,
        `    Rerouted  : ${t.rerouted ? "Yes — " + t.rerouteReason : "No"}`,
        "",
      ]),
      "AI DECISION LOG",
      "─".repeat(52),
      ...(aiLog.length ? aiLog : ["  No decisions recorded."]),
    ];
    const blob = new Blob([lines.join("\n")], { type: "text/plain;charset=utf-8" });
    const a = Object.assign(document.createElement("a"), {
      href: URL.createObjectURL(blob),
      download: `railway-report-${Date.now()}.txt`,
    });
    a.click(); URL.revokeObjectURL(a.href);
  };

  function log(msg: string) {
    setAiLog((p) => [`[${new Date().toLocaleTimeString()}] ${msg}`, ...p].slice(0, 30));
  }

  // ── DERIVED ───────────────────────────────────────────────
  const sel      = trains.find((t) => t.id === selId);
  const aiActive = blocked || trains.some((t) => t.status === "STOPPED" || t.status === "REROUTED");
  const connCls  = conn === "LIVE" ? "status-live" : conn === "CONNECTING" ? "status-connecting" : "status-offline";
  const connLbl  = conn === "LIVE" ? "LIVE" : conn === "CONNECTING" ? "CONNECTING..." : "OFFLINE — SIMULATED";

  // ── RENDER ────────────────────────────────────────────────
  return (
    <div className="app">
      <header className="header">
        <div>
          <h1>AI Railway Traffic Control</h1>
          <p>Intelligent Section Handling &amp; Dynamic Rescheduling — Pune Region</p>
        </div>
        <div className="header-right">
          <div className="tab-switcher">
            <button className={tab === "simulation" ? "tab-btn active" : "tab-btn"} onClick={() => setTab("simulation")}>Simulation</button>
            <button className={tab === "analytics"  ? "tab-btn active" : "tab-btn"} onClick={() => setTab("analytics")}>Analytics</button>
          </div>
          <div className={`connection-badge ${connCls}`}>
            <span className="conn-dot" />{connLbl}
          </div>
        </div>
      </header>

      {tab === "simulation" && (
        <main className="dashboard">
          <section className="network-panel">
            <div className="panel-header">
              <div><h2>Railway Network</h2><span>Simulation — Pune Region</span></div>
              <div className="simulation-clock">{fmtTime(simTime)}</div>
            </div>
            <div className="network-map">
              <MapSVG blocked={blocked} trains={trains} selId={selId} onSel={setSelId} />
            </div>
          </section>

          <aside className="side-panel">
            {/* AI */}
            <section className="card ai-card">
              <div className="card-title"><span>🤖</span><div><h3>AI Decision Engine</h3><small>Real-time analysis</small></div></div>
              {!aiActive ? (
                <div className="ai-idle">
                  <div className="ai-indicator" />
                  <p>Monitoring network...</p>
                  <span>All sections clear</span>
                </div>
              ) : (
                <div className="ai-alert">
                  <div className="alert-title">⚠ INCIDENT ACTIVE</div>
                  <p>Uruli → Hadapsar section blocked.</p>
                  <div className="recommendation">
                    <span>AI RECOMMENDATION</span>
                    <strong>Reroute trains at/before Daund via:<br />DDCC → Ahilyanagar → Manmad → Kalyan → Pune</strong>
                    <div className="score">
                      STOPPED <b style={{ color: "#ef4444" }}>{trains.filter(t => t.stopped).length}</b>
                      &nbsp;&nbsp;REROUTED <b style={{ color: "#a78bfa" }}>{trains.filter(t => t.rerouted && t.status !== "ARRIVED").length}</b>
                    </div>
                  </div>
                  <button className="apply-ai-btn" onClick={handleAI} disabled={busy}>
                    {busy ? "Applying..." : "▶ Apply AI Decisions"}
                  </button>
                  <div className="ai-log">
                    {aiLog.slice(0, 5).map((l, i) => <div key={i} className="ai-log-entry">{l}</div>)}
                  </div>
                </div>
              )}
            </section>

            {/* INCIDENT CONTROL */}
            <section className="card">
              <div className="card-title"><span>🚨</span><div><h3>Incident Control</h3><small>Section management</small></div></div>
              <button className="incident-button" onClick={handleBlock} disabled={busy || blocked}>
                {blocked ? "INCIDENT ACTIVE" : "BLOCK URULI → HADAPSAR"}
              </button>
              {blocked && <button className="resolve-button" onClick={handleClear} disabled={busy}>Clear Incident</button>}
              <button className="reset-button" onClick={handleReset} disabled={busy}>Reset Simulation</button>
            </section>

            {/* TRAIN DETAIL */}
            {sel && (
              <section className="card train-detail-card">
                <div className="card-title">
                  <span>🚆</span>
                  <div><h3>{sel.id} — {sel.name}</h3><small>Train Details</small></div>
                  <button className="close-btn" onClick={() => setSelId(null)}>✕</button>
                </div>
                <div className="detail-grid">
                  <div className="detail-row"><span>Train No.</span><b>{sel.id}</b></div>
                  <div className="detail-row"><span>Name</span><b>{sel.name}</b></div>
                  <div className="detail-row"><span>Type</span><b>LHB Express</b></div>
                  <div className="detail-row"><span>Coaches</span><b>{sel.coaches}</b></div>
                  <div className="detail-row"><span>At Station</span><b>{curStation(sel)}</b></div>
                  <div className="detail-row"><span>Next Station</span><b>{nxtStation(sel)}</b></div>
                  <div className="detail-row"><span>Status</span><b className={`status-pill ${sel.status.toLowerCase().replace(" ", "-")}`}>{sel.status}</b></div>
                  <div className="detail-row"><span>Delay</span><b style={{ color: sel.delaySecs > 0 ? "#fbbf24" : "#6ee7b7" }}>{fmtDelay(sel.delaySecs)}</b></div>
                  <div className="detail-row full"><span>Current Route</span><b>{sel.currentRoute.join(" → ")}</b></div>
                  {sel.rerouted && <div className="detail-row full"><span>Reroute Reason</span><b style={{ color: "#a78bfa" }}>{sel.rerouteReason}</b></div>}
                </div>
              </section>
            )}

            {/* TRAIN LIST */}
            <section className="card trains-card">
              <div className="card-title"><span>🚆</span><div><h3>Active Trains</h3><small>Click train on map for details</small></div></div>
              <div className="train-list">
                {trains.map(t => (
                  <div key={t.id} className={`train-item${selId === t.id ? " selected" : ""}`} onClick={() => setSelId(t.id === selId ? null : t.id)}>
                    <div className="train-item-top">
                      <strong>{t.id}</strong>
                      <span className={`status-pill ${t.status.toLowerCase().replace(" ", "-")}`}>{t.status}</span>
                    </div>
                    <div className="train-item-name">{t.name}</div>
                    <div className="train-item-row">
                      <span>📍 {curStation(t)}</span>
                      <span>→ {nxtStation(t)}</span>
                      {t.delaySecs > 0 && <span className="delay-badge">{fmtDelay(t.delaySecs)}</span>}
                    </div>
                  </div>
                ))}
              </div>
            </section>
          </aside>
        </main>
      )}

      {tab === "analytics" && (
        <AnalyticsTab trains={trains} blocked={blocked} incidents={incidents} aiLog={aiLog} onDownload={handleReport} />
      )}
    </div>
  );
}

// ─────────────────────────────────────────────────────────────
// SVG MAP
// ─────────────────────────────────────────────────────────────
function MapSVG({ blocked, trains, selId, onSel }: {
  blocked: boolean; trains: Train[]; selId: string | null; onSel: (id: string) => void;
}) {
  const mainLine = ["Solapur","Daund","Uruli","Hadapsar","Pune"];
  const altLine  = ["DDCC","Ahilyanagar","Manmad","Kalyan"];
  const lY = (y: number) => y < 230 ? y - 24 : y + 30;

  const stationList = Object.entries(SXY).reduce<[string,[number,number]][]>((a,[n,p]) => {
    if (n === "Pune" && a.some(([x]) => x === "Pune")) return a;
    return [...a, [n, p]];
  }, []);

  return (
    <svg viewBox="0 0 1000 440" style={{ width:"100%", height:"100%", display:"block" }}>

      {/* Main track segments */}
      {mainLine.slice(0,-1).map((s,i) => {
        const [ax,ay] = SXY[s]; const [bx,by] = SXY[mainLine[i+1]];
        const blk = blocked && s === "Uruli" && mainLine[i+1] === "Hadapsar";
        return <line key={`m${i}`} x1={ax} y1={ay} x2={bx} y2={by}
          stroke={blk ? "#ef4444" : "#2563eb"} strokeWidth={blk ? 5 : 4}
          strokeDasharray={blk ? "10 6" : undefined} opacity={0.9} />;
      })}

      {/* Alt track segments */}
      {altLine.slice(0,-1).map((s,i) => {
        const [ax,ay] = SXY[s]; const [bx,by] = SXY[altLine[i+1]];
        return <line key={`a${i}`} x1={ax} y1={ay} x2={bx} y2={by}
          stroke="#7c3aed" strokeWidth={3} opacity={0.75} />;
      })}

      {/* Kalyan → Pune */}
      {(() => { const [kx,ky]=SXY["Kalyan"],[px,py]=SXY["Pune"];
        return <line x1={kx} y1={ky} x2={px} y2={py} stroke="#7c3aed" strokeWidth={3} opacity={0.75} />;
      })()}

      {/* Daund ↔ DDCC junction */}
      {(() => { const [dx,dy]=SXY["Daund"],[cx,cy]=SXY["DDCC"];
        return <line x1={dx} y1={dy} x2={cx} y2={cy} stroke="#a78bfa" strokeWidth={2.5} strokeDasharray="7 4" opacity={0.85} />;
      })()}

      {/* BLOCKED label */}
      {blocked && (() => {
        const [ux,uy]=SXY["Uruli"],[hx]=SXY["Hadapsar"];
        const mx=(ux+hx)/2, my=uy-38;
        return <g>
          <rect x={mx-54} y={my-14} width={108} height={28} rx={5} fill="#32151a" stroke="#ef4444" strokeWidth={1.5}/>
          <text x={mx} y={my+5} textAnchor="middle" fill="#f87171" fontSize={12} fontWeight="bold">⚠ BLOCKED</text>
        </g>;
      })()}

      {/* Station dots + labels */}
      {stationList.map(([name,[sx,sy]]) => {
        const isPune = name === "Pune";
        const isMain = sy === MY;
        return <g key={name}>
          <circle cx={sx} cy={sy} r={isPune ? 10 : 7}
            fill={isPune ? "#60a5fa" : "#0f172a"}
            stroke={isPune ? "#60a5fa" : isMain ? "#60a5fa" : "#a78bfa"}
            strokeWidth={isPune ? 0 : 2.5} />
          <text x={sx} y={lY(sy)} textAnchor="middle" fill="#cbd5e1" fontSize={11}>
            {isPune ? "PUNE JN" : name}
          </text>
        </g>;
      })}

      {/* Route labels */}
      <text x={50} y={108} fill="#3b82f6" fontSize={10} opacity={0.65}>MAIN LINE</text>
      <text x={50} y={296} fill="#8b5cf6" fontSize={10} opacity={0.65}>ALT LINE</text>

      {/* Trains — ALL 4 always rendered */}
      {trains.map(t => {
        const [tx,ty] = trainXY(t);
        const col =
          t.status === "ON TIME"  ? "#22c55e" :
          t.status === "REROUTED" ? "#a78bfa" :
          t.status === "STOPPED"  ? "#ef4444" :
          t.status === "DELAYED"  ? "#fbbf24" :
          t.status === "ARRIVED"  ? "#64748b" : "#60a5fa";
        const isSel  = t.id === selId;
        const isDone = t.status === "ARRIVED";
        return (
          <g key={t.id} style={{ cursor:"pointer" }} onClick={() => onSel(t.id)}>
            {isSel && <rect x={tx-27} y={ty-15} width={54} height={30} rx={7}
              fill="none" stroke={col} strokeWidth={1.5} strokeDasharray="5 3" opacity={0.8}/>}
            <rect x={tx-22} y={ty-11} width={44} height={22} rx={4}
              fill={`${col}${isDone?"15":"28"}`} stroke={col} strokeWidth={isSel?2.5:1.8} opacity={isDone?0.65:1}/>
            <text x={tx} y={ty+5} textAnchor="middle" fill={col} fontSize={9} fontWeight="bold" opacity={isDone?0.7:1}>
              {t.id}
            </text>
            {isDone && <>
              <rect x={tx-18} y={ty-25} width={36} height={13} rx={3} fill="#1e293b"/>
              <text x={tx} y={ty-15} textAnchor="middle" fill="#64748b" fontSize={8} fontWeight="bold">ARRIVED</text>
            </>}
            {!isDone && t.delaySecs > 0 && <>
              <rect x={tx+20} y={ty-22} width={42} height={14} rx={3} fill="#1c0f02"/>
              <text x={tx+41} y={ty-12} textAnchor="middle" fill="#fbbf24" fontSize={8} fontWeight="bold">
                {fmtDelay(t.delaySecs)}
              </text>
            </>}
            {isDone && t.delaySecs > 0 && <>
              <rect x={tx-21} y={ty+13} width={42} height={13} rx={3} fill="#1c0f02"/>
              <text x={tx} y={ty+22} textAnchor="middle" fill="#fbbf24" fontSize={8}>
                {fmtDelay(t.delaySecs)}
              </text>
            </>}
          </g>
        );
      })}
    </svg>
  );
}

// ─────────────────────────────────────────────────────────────
// ANALYTICS TAB
// ─────────────────────────────────────────────────────────────
function AnalyticsTab({ trains, blocked, incidents, aiLog, onDownload }: {
  trains: Train[]; blocked: boolean; incidents: Incident[]; aiLog: string[]; onDownload: () => void;
}) {
  const total   = trains.reduce((s,t) => s + t.delaySecs, 0);
  const onTime  = trains.filter(t => t.status === "ON TIME").length;
  const stopped = trains.filter(t => t.stopped).length;
  const rerouted= trains.filter(t => t.rerouted).length;

  const sections: [string,string][] = [
    ["Solapur","Daund"],["Daund","Uruli"],["Uruli","Hadapsar"],["Hadapsar","Pune"],
    ["Daund","DDCC"],["DDCC","Ahilyanagar"],["Ahilyanagar","Manmad"],["Manmad","Kalyan"],["Kalyan","Pune"],
  ];

  return (
    <div className="analytics-page">
      <div className="analytics-header">
        <h2>Network Analytics</h2>
        <button className="download-btn" onClick={onDownload}>⬇ Download Report</button>
      </div>

      <div className="kpi-row">
        {[
          ["On Time",       String(onTime),          "#6ee7b7"],
          ["Stopped",       String(stopped),          "#ef4444"],
          ["Rerouted",      String(rerouted),         "#a78bfa"],
          ["Total Delay",   fmtDelay(total),          "#fbbf24"],
          ["Uruli→Hadapsar",blocked?"BLOCKED":"CLEAR",blocked?"#ef4444":"#22c55e"],
          ["Incidents",     String(incidents.length), "#f87171"],
        ].map(([lbl,val,col]) => (
          <div key={lbl} className="kpi-card">
            <div className="kpi-value" style={{ color:col }}>{val}</div>
            <div className="kpi-label">{lbl}</div>
          </div>
        ))}
      </div>

      <div className="analytics-body">
        <div className="analytics-card wide">
          <h3>Train Status</h3>
          <table className="analytics-table">
            <thead><tr><th>No.</th><th>Name</th><th>Type</th><th>Coaches</th><th>Position</th><th>Next</th><th>Status</th><th>Delay (HH:MM)</th><th>Rerouted</th></tr></thead>
            <tbody>
              {trains.map(t => (
                <tr key={t.id}>
                  <td><b style={{color:"#60a5fa"}}>{t.id}</b></td>
                  <td>{t.name}</td><td>LHB</td><td>{t.coaches}</td>
                  <td>{curStation(t)}</td><td>{nxtStation(t)}</td>
                  <td><span className={`status-pill ${t.status.toLowerCase().replace(" ","-")}`}>{t.status}</span></td>
                  <td style={{color:t.delaySecs>0?"#fbbf24":"#6ee7b7",fontFamily:"monospace"}}>{fmtDelay(t.delaySecs)}</td>
                  <td style={{color:t.rerouted?"#a78bfa":"#64748b"}}>{t.rerouted?"Yes":"No"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="analytics-row">
          <div className="analytics-card">
            <h3>Delay per Train</h3>
            <div className="bar-chart">
              {trains.map(t => {
                const max = Math.max(...trains.map(x => x.delaySecs), 1);
                return (
                  <div key={t.id} className="bar-row">
                    <span className="bar-label">{t.id}</span>
                    <div className="bar-track">
                      <div className="bar-fill" style={{ width:`${(t.delaySecs/max)*100}%`, background:t.delaySecs>0?"#fbbf24":"#22c55e" }}/>
                    </div>
                    <span className="bar-value">{fmtDelay(t.delaySecs)}</span>
                  </div>
                );
              })}
            </div>
          </div>

          <div className="analytics-card">
            <h3>Section Status</h3>
            <div className="section-list">
              {sections.map(([a,b]) => {
                const blk = blocked && a === "Uruli" && b === "Hadapsar";
                return (
                  <div key={a+b} className="section-row">
                    <span>{a} → {b}</span>
                    <span className={`section-status ${blk?"blocked":"open"}`}>{blk?"BLOCKED":"OPEN"}</span>
                  </div>
                );
              })}
            </div>
          </div>

          <div className="analytics-card">
            <h3>AI Decision Log</h3>
            <div className="ai-log-full">
              {aiLog.length === 0
                ? <span style={{color:"#64748b",fontSize:"12px"}}>No decisions yet.</span>
                : aiLog.map((l,i) => <div key={i} className="ai-log-entry">{l}</div>)
              }
            </div>
          </div>
        </div>

        {incidents.length > 0 && (
          <div className="analytics-card wide">
            <h3>Active Incidents</h3>
            <table className="analytics-table">
              <thead><tr><th>ID</th><th>Type</th><th>Section</th><th>Severity</th></tr></thead>
              <tbody>
                {incidents.map(i => (
                  <tr key={i.id}>
                    <td>{i.id}</td><td>{i.type.replace("_"," ")}</td>
                    <td>{i.from} → {i.to}</td>
                    <td><span className={`incident-severity sev-${i.severity.toLowerCase()}`}>{i.severity}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
