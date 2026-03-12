import { useState, useEffect, useCallback, useRef } from "react";

const API_BASE = "http://localhost:5000/api";

// ─── Theme tokens ───────────────────────────────────────────
const T = {
  bg: "#0a0b0f",
  surface: "#12141c",
  card: "#181b26",
  border: "#262a3a",
  accent: "#6c5ce7",
  green: "#00E676",
  red: "#FF5252",
  amber: "#FFC107",
  text: "#e8e8f0",
  muted: "#7a7d96",
  input: "#1e2130",
};

// ─── Fetch helper ───────────────────────────────────────────
async function api(path, opts = {}) {
  try {
    const res = await fetch(`${API_BASE}${path}`, {
      headers: { "Content-Type": "application/json" },
      ...opts,
    });
    return await res.json();
  } catch (e) {
    console.error("API error:", e);
    return null;
  }
}

// ─── Small components ───────────────────────────────────────
function Badge({ children, color = T.accent }) {
  return (
    <span
      style={{
        display: "inline-block",
        padding: "2px 10px",
        borderRadius: 999,
        fontSize: 11,
        fontWeight: 700,
        background: color + "22",
        color,
        border: `1px solid ${color}44`,
        letterSpacing: 0.5,
      }}
    >
      {children}
    </span>
  );
}

function StatCard({ label, value, sub, color = T.text, big = false }) {
  return (
    <div
      style={{
        background: T.card,
        border: `1px solid ${T.border}`,
        borderRadius: 12,
        padding: "16px 20px",
        minWidth: 140,
        flex: 1,
      }}
    >
      <div style={{ fontSize: 11, color: T.muted, marginBottom: 4, textTransform: "uppercase", letterSpacing: 1 }}>
        {label}
      </div>
      <div style={{ fontSize: big ? 28 : 22, fontWeight: 800, color, fontVariantNumeric: "tabular-nums" }}>
        {value}
      </div>
      {sub && <div style={{ fontSize: 11, color: T.muted, marginTop: 2 }}>{sub}</div>}
    </div>
  );
}

function Toggle({ value, onChange, label, disabled }) {
  return (
    <label
      style={{
        display: "flex",
        alignItems: "center",
        gap: 10,
        cursor: disabled ? "not-allowed" : "pointer",
        opacity: disabled ? 0.5 : 1,
      }}
    >
      <div
        onClick={() => !disabled && onChange(!value)}
        style={{
          width: 40,
          height: 22,
          borderRadius: 11,
          background: value ? T.green : T.border,
          position: "relative",
          transition: "background .2s",
        }}
      >
        <div
          style={{
            width: 16,
            height: 16,
            borderRadius: "50%",
            background: "#fff",
            position: "absolute",
            top: 3,
            left: value ? 21 : 3,
            transition: "left .2s",
          }}
        />
      </div>
      <span style={{ fontSize: 13, color: T.text }}>{label}</span>
    </label>
  );
}

function NumberInput({ label, value, onChange, min, max, step = 1, unit = "" }) {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 4, flex: 1, minWidth: 130 }}>
      <label style={{ fontSize: 11, color: T.muted, textTransform: "uppercase", letterSpacing: 0.5 }}>{label}</label>
      <div style={{ display: "flex", alignItems: "center", gap: 4 }}>
        <input
          type="number"
          value={value}
          onChange={(e) => onChange(parseFloat(e.target.value) || 0)}
          min={min}
          max={max}
          step={step}
          style={{
            background: T.input,
            border: `1px solid ${T.border}`,
            borderRadius: 8,
            padding: "8px 12px",
            color: T.text,
            fontSize: 14,
            width: "100%",
            outline: "none",
            fontVariantNumeric: "tabular-nums",
          }}
        />
        {unit && <span style={{ fontSize: 11, color: T.muted, whiteSpace: "nowrap" }}>{unit}</span>}
      </div>
    </div>
  );
}

function SelectInput({ label, value, onChange, options }) {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 4, flex: 1, minWidth: 130 }}>
      <label style={{ fontSize: 11, color: T.muted, textTransform: "uppercase", letterSpacing: 0.5 }}>{label}</label>
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        style={{
          background: T.input,
          border: `1px solid ${T.border}`,
          borderRadius: 8,
          padding: "8px 12px",
          color: T.text,
          fontSize: 14,
          outline: "none",
          cursor: "pointer",
        }}
      >
        {options.map((o) => (
          <option key={o} value={o}>{o}</option>
        ))}
      </select>
    </div>
  );
}

function PasswordInput({ label, value, onChange, placeholder }) {
  const [show, setShow] = useState(false);
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 4, flex: 1 }}>
      <label style={{ fontSize: 11, color: T.muted, textTransform: "uppercase", letterSpacing: 0.5 }}>{label}</label>
      <div style={{ position: "relative" }}>
        <input
          type={show ? "text" : "password"}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          placeholder={placeholder}
          style={{
            background: T.input,
            border: `1px solid ${T.border}`,
            borderRadius: 8,
            padding: "8px 12px",
            paddingRight: 40,
            color: T.text,
            fontSize: 13,
            width: "100%",
            outline: "none",
            fontFamily: "monospace",
          }}
        />
        <button
          onClick={() => setShow(!show)}
          style={{
            position: "absolute",
            right: 8,
            top: "50%",
            transform: "translateY(-50%)",
            background: "none",
            border: "none",
            color: T.muted,
            cursor: "pointer",
            fontSize: 11,
          }}
        >
          {show ? "HIDE" : "SHOW"}
        </button>
      </div>
    </div>
  );
}

// ─── Section wrapper ────────────────────────────────────────
function Section({ title, children, accent = T.accent }) {
  return (
    <div
      style={{
        background: T.surface,
        border: `1px solid ${T.border}`,
        borderRadius: 16,
        padding: 24,
        marginBottom: 20,
      }}
    >
      <div
        style={{
          fontSize: 12,
          fontWeight: 700,
          color: accent,
          textTransform: "uppercase",
          letterSpacing: 1.5,
          marginBottom: 16,
          display: "flex",
          alignItems: "center",
          gap: 8,
        }}
      >
        <div style={{ width: 3, height: 14, background: accent, borderRadius: 2 }} />
        {title}
      </div>
      {children}
    </div>
  );
}

// ─── Main App ───────────────────────────────────────────────
export default function PolymarketBotDashboard() {
  const [tab, setTab] = useState("dashboard");
  const [adminKey, setAdminKey] = useState("polybot2024");
  const [authenticated, setAuthenticated] = useState(false);
  const [status, setStatus] = useState(null);
  const [trades, setTrades] = useState([]);
  const [localConfig, setLocalConfig] = useState({});
  const [saving, setSaving] = useState(false);
  const [liveSignal, setLiveSignal] = useState(null);
  const [liveMarket, setLiveMarket] = useState(null);
  const [connectionOk, setConnectionOk] = useState(false);
  const pollRef = useRef(null);

  const fetchStatus = useCallback(async () => {
    const s = await api("/status");
    if (s) {
      setStatus(s);
      setConnectionOk(true);
    } else {
      setConnectionOk(false);
    }
  }, []);

  const fetchTrades = useCallback(async () => {
    const t = await api("/trades?limit=100");
    if (t) setTrades(t);
  }, []);

  const fetchConfig = useCallback(async () => {
    const c = await api("/config");
    if (c) setLocalConfig(c);
  }, []);

  useEffect(() => {
    if (!authenticated) return;
    fetchStatus();
    fetchTrades();
    fetchConfig();
    pollRef.current = setInterval(() => {
      fetchStatus();
      fetchTrades();
    }, 10000);
    return () => clearInterval(pollRef.current);
  }, [authenticated, fetchStatus, fetchTrades, fetchConfig]);

  const saveConfig = async () => {
    setSaving(true);
    await api("/config", {
      method: "POST",
      body: JSON.stringify({ ...localConfig, admin_key: adminKey }),
    });
    await fetchConfig();
    setSaving(false);
  };

  const startBot = async () => {
    await api("/bot/start", {
      method: "POST",
      body: JSON.stringify({ admin_key: adminKey }),
    });
    fetchStatus();
  };

  const stopBot = async () => {
    await api("/bot/stop", {
      method: "POST",
      body: JSON.stringify({ admin_key: adminKey }),
    });
    fetchStatus();
  };

  const fetchLiveSignal = async () => {
    setLiveSignal(null);
    const s = await api("/signal/now");
    setLiveSignal(s);
  };

  const fetchLiveMarket = async () => {
    setLiveMarket(null);
    const m = await api("/market/current");
    setLiveMarket(m);
  };

  const updateLocal = (key, val) => {
    setLocalConfig((prev) => ({ ...prev, [key]: val }));
  };

  // ── Login screen ──
  if (!authenticated) {
    return (
      <div
        style={{
          minHeight: "100vh",
          background: T.bg,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          fontFamily: "'JetBrains Mono', 'SF Mono', 'Fira Code', monospace",
        }}
      >
        <div
          style={{
            background: T.surface,
            border: `1px solid ${T.border}`,
            borderRadius: 20,
            padding: 40,
            width: 380,
            textAlign: "center",
          }}
        >
          <div style={{ fontSize: 32, fontWeight: 900, color: T.text, marginBottom: 4 }}>
            POLY<span style={{ color: T.accent }}>BOT</span>
          </div>
          <div style={{ fontSize: 12, color: T.muted, marginBottom: 28, letterSpacing: 1 }}>
            BTC 5m POLYMARKET AUTO-TRADER
          </div>
          <input
            type="password"
            value={adminKey}
            onChange={(e) => setAdminKey(e.target.value)}
            placeholder="Enter admin key..."
            style={{
              width: "100%",
              background: T.input,
              border: `1px solid ${T.border}`,
              borderRadius: 10,
              padding: "12px 16px",
              color: T.text,
              fontSize: 14,
              outline: "none",
              marginBottom: 16,
              textAlign: "center",
              fontFamily: "monospace",
            }}
          />
          <button
            onClick={() => setAuthenticated(true)}
            style={{
              width: "100%",
              padding: "12px 24px",
              background: T.accent,
              color: "#fff",
              border: "none",
              borderRadius: 10,
              fontSize: 14,
              fontWeight: 700,
              cursor: "pointer",
              letterSpacing: 1,
            }}
          >
            AUTHENTICATE
          </button>
          <div style={{ fontSize: 10, color: T.muted, marginTop: 12 }}>
            Default key: polybot2024 (change via ADMIN_KEY env var)
          </div>
        </div>
      </div>
    );
  }

  const stats = status?.stats || {};
  const sig = status?.last_signal || {};

  const tabs = [
    { id: "dashboard", label: "Dashboard" },
    { id: "settings", label: "Settings" },
    { id: "filters", label: "Filters" },
    { id: "credentials", label: "Credentials" },
    { id: "trades", label: "Trades" },
    { id: "live", label: "Live" },
  ];

  return (
    <div
      style={{
        minHeight: "100vh",
        background: T.bg,
        fontFamily: "'JetBrains Mono', 'SF Mono', 'Fira Code', monospace",
        color: T.text,
      }}
    >
      {/* ── Header ── */}
      <div
        style={{
          background: T.surface,
          borderBottom: `1px solid ${T.border}`,
          padding: "12px 24px",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          position: "sticky",
          top: 0,
          zIndex: 100,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 16 }}>
          <div style={{ fontSize: 20, fontWeight: 900 }}>
            POLY<span style={{ color: T.accent }}>BOT</span>
          </div>
          <Badge color={connectionOk ? T.green : T.red}>{connectionOk ? "CONNECTED" : "OFFLINE"}</Badge>
          {status?.bot_running && <Badge color={T.green}>BOT RUNNING</Badge>}
          {status?.dry_run && <Badge color={T.amber}>DRY RUN</Badge>}
        </div>
        <div style={{ display: "flex", gap: 8 }}>
          {status?.bot_running ? (
            <button
              onClick={stopBot}
              style={{
                padding: "8px 20px",
                background: T.red + "22",
                color: T.red,
                border: `1px solid ${T.red}44`,
                borderRadius: 8,
                fontSize: 12,
                fontWeight: 700,
                cursor: "pointer",
              }}
            >
              STOP BOT
            </button>
          ) : (
            <button
              onClick={startBot}
              style={{
                padding: "8px 20px",
                background: T.green + "22",
                color: T.green,
                border: `1px solid ${T.green}44`,
                borderRadius: 8,
                fontSize: 12,
                fontWeight: 700,
                cursor: "pointer",
              }}
            >
              START BOT
            </button>
          )}
        </div>
      </div>

      {/* ── Tabs ── */}
      <div
        style={{
          display: "flex",
          gap: 4,
          padding: "12px 24px",
          background: T.surface,
          borderBottom: `1px solid ${T.border}`,
          overflowX: "auto",
        }}
      >
        {tabs.map((t) => (
          <button
            key={t.id}
            onClick={() => setTab(t.id)}
            style={{
              padding: "8px 18px",
              background: tab === t.id ? T.accent + "22" : "transparent",
              color: tab === t.id ? T.accent : T.muted,
              border: tab === t.id ? `1px solid ${T.accent}44` : "1px solid transparent",
              borderRadius: 8,
              fontSize: 12,
              fontWeight: 600,
              cursor: "pointer",
              letterSpacing: 0.5,
              whiteSpace: "nowrap",
            }}
          >
            {t.label}
          </button>
        ))}
      </div>

      {/* ── Content ── */}
      <div style={{ maxWidth: 960, margin: "0 auto", padding: "24px 16px" }}>

        {/* ═══ DASHBOARD ═══ */}
        {tab === "dashboard" && (
          <>
            <div style={{ display: "flex", gap: 12, flexWrap: "wrap", marginBottom: 20 }}>
              <StatCard
                label="Win Rate"
                value={`${stats.win_rate || 0}%`}
                sub={`${stats.total_wins || 0}W / ${stats.total_losses || 0}L`}
                color={(stats.win_rate || 0) >= 55 ? T.green : T.red}
                big
              />
              <StatCard
                label="P&L"
                value={`${(stats.gross_profit || 0) >= 0 ? "+" : ""}$${(stats.gross_profit || 0).toFixed(2)}`}
                sub={`ROI ${stats.current_capital ? (((stats.current_capital - (localConfig.starting_capital || 100)) / (localConfig.starting_capital || 100)) * 100).toFixed(1) : 0}%`}
                color={(stats.gross_profit || 0) >= 0 ? T.green : T.red}
                big
              />
              <StatCard
                label="Capital"
                value={`$${(stats.current_capital || localConfig.starting_capital || 100).toFixed(2)}`}
                sub={`Start $${localConfig.starting_capital || 100}`}
                color={T.text}
              />
              <StatCard
                label="Edge/Trade"
                value={`${(stats.edge_per_trade || 0) >= 0 ? "+" : ""}$${(stats.edge_per_trade || 0).toFixed(2)}`}
                sub="BE @ 55% WR"
                color={(stats.edge_per_trade || 0) >= 0 ? T.green : T.red}
              />
            </div>

            <div style={{ display: "flex", gap: 12, flexWrap: "wrap", marginBottom: 20 }}>
              <StatCard
                label="Total Trades"
                value={stats.total_trades || 0}
                sub="100% fill rate"
              />
              <StatCard
                label="Win Payout"
                value={`+$${(stats.profit_per_win || 0).toFixed(2)}`}
                color={T.green}
                sub={`${((localConfig.bet_size_usd || 5) / (localConfig.entry_cost || 0.55)).toFixed(1)} contracts`}
              />
              <StatCard
                label="Loss Cost"
                value={`-$${(stats.loss_per_loss || localConfig.bet_size_usd || 5).toFixed(2)}`}
                color={T.red}
                sub={`${((localConfig.entry_cost || 0.55) * 100).toFixed(0)}¢ per contract`}
              />
            </div>

            <div style={{ display: "flex", gap: 12, flexWrap: "wrap", marginBottom: 20 }}>
              <StatCard
                label="Long WR"
                value={`${stats.long_wins && (stats.long_wins + stats.long_losses) > 0 ? ((stats.long_wins / (stats.long_wins + stats.long_losses)) * 100).toFixed(1) : 0}%`}
                sub={`${stats.long_wins || 0}W / ${stats.long_losses || 0}L`}
                color={T.green}
              />
              <StatCard
                label="Short WR"
                value={`${stats.short_wins && (stats.short_wins + stats.short_losses) > 0 ? ((stats.short_wins / (stats.short_wins + stats.short_losses)) * 100).toFixed(1) : 0}%`}
                sub={`${stats.short_wins || 0}W / ${stats.short_losses || 0}L`}
                color={T.red}
              />
            </div>

            {/* Last Signal */}
            {sig && sig.signal && (
              <Section title="Last Signal" accent={sig.signal === "LONG" ? T.green : T.red}>
                <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
                  <StatCard label="Signal" value={sig.signal} color={sig.signal === "LONG" ? T.green : T.red} />
                  <StatCard label="Price" value={`$${sig.price?.toFixed(2) || "—"}`} />
                  <StatCard label="Bull %" value={`${sig.bull_prob || 0}%`} color={T.green} />
                  <StatCard label="Confidence" value={`${sig.confidence || 0}%`} color={T.amber} />
                  <StatCard label="RSI" value={sig.rsi || "—"} />
                  <StatCard label="Vol" value={`${sig.vol_ratio || 0}x`} />
                </div>
              </Section>
            )}

            {/* Current Market */}
            {status?.last_market && (
              <Section title="Current Market">
                <div style={{ fontSize: 13, color: T.muted, lineHeight: 1.8 }}>
                  <div><span style={{ color: T.text }}>Slug:</span> {status.last_market.event_slug}</div>
                  <div><span style={{ color: T.text }}>Question:</span> {status.last_market.question}</div>
                  <div>
                    <span style={{ color: T.green }}>UP:</span> ${status.last_market.up_price || "—"} &nbsp;|&nbsp;
                    <span style={{ color: T.red }}>DOWN:</span> ${status.last_market.down_price || "—"}
                  </div>
                </div>
              </Section>
            )}
          </>
        )}

        {/* ═══ SETTINGS ═══ */}
        {tab === "settings" && (
          <>
            <Section title="Bot Control">
              <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
                <Toggle
                  label="Bot Enabled"
                  value={localConfig.bot_enabled || false}
                  onChange={(v) => updateLocal("bot_enabled", v)}
                />
                <Toggle
                  label="Dry Run (no real trades)"
                  value={localConfig.dry_run !== false}
                  onChange={(v) => updateLocal("dry_run", v)}
                />
                <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
                  <SelectInput
                    label="Trade Direction"
                    value={localConfig.trade_direction || "Both"}
                    onChange={(v) => updateLocal("trade_direction", v)}
                    options={["Both", "Long Only", "Short Only"]}
                  />
                  <SelectInput
                    label="Market Interval"
                    value={localConfig.market_interval || 5}
                    onChange={(v) => updateLocal("market_interval", parseInt(v))}
                    options={[5, 15]}
                  />
                </div>
              </div>
            </Section>

            <Section title="Economics">
              <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
                <NumberInput
                  label="Bet Size"
                  value={localConfig.bet_size_usd || 5}
                  onChange={(v) => updateLocal("bet_size_usd", v)}
                  min={0.1}
                  step={0.5}
                  unit="USD"
                />
                <NumberInput
                  label="Entry Cost"
                  value={localConfig.entry_cost || 0.55}
                  onChange={(v) => updateLocal("entry_cost", v)}
                  min={0.01}
                  max={0.99}
                  step={0.01}
                  unit="per $1"
                />
                <NumberInput
                  label="Starting Capital"
                  value={localConfig.starting_capital || 100}
                  onChange={(v) => updateLocal("starting_capital", v)}
                  min={1}
                  step={10}
                  unit="USD"
                />
              </div>
            </Section>

            <Section title="EMA Settings">
              <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
                <NumberInput
                  label="Fast EMA"
                  value={localConfig.ema_fast_length || 9}
                  onChange={(v) => updateLocal("ema_fast_length", v)}
                  min={2}
                  max={50}
                />
                <NumberInput
                  label="Slow EMA"
                  value={localConfig.ema_slow_length || 21}
                  onChange={(v) => updateLocal("ema_slow_length", v)}
                  min={2}
                  max={100}
                />
              </div>
            </Section>

            <Section title="Signal Settings">
              <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
                <NumberInput label="RSI Length" value={localConfig.rsi_length || 14} onChange={(v) => updateLocal("rsi_length", v)} min={2} max={50} />
                <NumberInput label="RSI Overbought" value={localConfig.rsi_overbought || 70} onChange={(v) => updateLocal("rsi_overbought", v)} min={50} max={95} />
                <NumberInput label="RSI Oversold" value={localConfig.rsi_oversold || 30} onChange={(v) => updateLocal("rsi_oversold", v)} min={5} max={50} />
                <NumberInput label="MFI Length" value={localConfig.mfi_length || 7} onChange={(v) => updateLocal("mfi_length", v)} min={3} max={20} />
                <NumberInput label="BB Length" value={localConfig.bb_length || 20} onChange={(v) => updateLocal("bb_length", v)} min={5} max={50} />
                <NumberInput label="BB Multiplier" value={localConfig.bb_multiplier || 2.0} onChange={(v) => updateLocal("bb_multiplier", v)} min={0.5} max={4} step={0.1} />
                <NumberInput label="Min Volume Ratio" value={localConfig.vol_mult_req || 1.0} onChange={(v) => updateLocal("vol_mult_req", v)} min={0.5} max={3} step={0.1} />
                <NumberInput label="Min Consecutive Candles" value={localConfig.consec_req || 3} onChange={(v) => updateLocal("consec_req", v)} min={2} max={7} />
                <NumberInput label="Min Confidence %" value={localConfig.conf_min_req || 60} onChange={(v) => updateLocal("conf_min_req", v)} min={50} max={95} step={5} />
              </div>
            </Section>

            <Section title="HTF Settings">
              <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
                <NumberInput label="HTF Timeframe" value={localConfig.htf_timeframe || 60} onChange={(v) => updateLocal("htf_timeframe", v)} min={15} max={240} step={15} unit="min" />
                <NumberInput label="HTF EMA Length" value={localConfig.htf_ema_length || 50} onChange={(v) => updateLocal("htf_ema_length", v)} min={2} max={200} />
              </div>
            </Section>

            <button
              onClick={saveConfig}
              disabled={saving}
              style={{
                width: "100%",
                padding: "14px 24px",
                background: saving ? T.border : T.accent,
                color: "#fff",
                border: "none",
                borderRadius: 12,
                fontSize: 14,
                fontWeight: 700,
                cursor: saving ? "not-allowed" : "pointer",
                letterSpacing: 1,
                marginTop: 8,
              }}
            >
              {saving ? "SAVING..." : "SAVE ALL SETTINGS"}
            </button>
          </>
        )}

        {/* ═══ FILTERS ═══ */}
        {tab === "filters" && (
          <>
            <Section title="Signal Filters" accent={T.amber}>
              <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
                <Toggle label="HTF Trend Filter" value={localConfig.use_htf_filter || false} onChange={(v) => updateLocal("use_htf_filter", v)} />
                <Toggle label="VWAP Filter" value={localConfig.use_vwap_filter || false} onChange={(v) => updateLocal("use_vwap_filter", v)} />
                <Toggle label="Volume Filter" value={localConfig.use_volume_filter || false} onChange={(v) => updateLocal("use_volume_filter", v)} />
                <Toggle label="Bollinger Band Extreme Filter" value={localConfig.use_bb_filter || false} onChange={(v) => updateLocal("use_bb_filter", v)} />
                <Toggle label="MFI Filter" value={localConfig.use_mfi_filter || false} onChange={(v) => updateLocal("use_mfi_filter", v)} />
                <Toggle label="Exhaustion Filter (Consecutive Candles)" value={localConfig.use_exhaustion_filter || false} onChange={(v) => updateLocal("use_exhaustion_filter", v)} />
                <Toggle label="RSI Extreme Filter" value={localConfig.use_rsi_extreme_filter || false} onChange={(v) => updateLocal("use_rsi_extreme_filter", v)} />
                <Toggle label="Min Confidence Filter" value={localConfig.use_conf_min_filter || false} onChange={(v) => updateLocal("use_conf_min_filter", v)} />
              </div>
            </Section>

            <button
              onClick={saveConfig}
              disabled={saving}
              style={{
                width: "100%",
                padding: "14px 24px",
                background: saving ? T.border : T.accent,
                color: "#fff",
                border: "none",
                borderRadius: 12,
                fontSize: 14,
                fontWeight: 700,
                cursor: saving ? "not-allowed" : "pointer",
                letterSpacing: 1,
              }}
            >
              {saving ? "SAVING..." : "SAVE FILTERS"}
            </button>
          </>
        )}

        {/* ═══ CREDENTIALS ═══ */}
        {tab === "credentials" && (
          <>
            <Section title="Polymarket Wallet" accent={T.red}>
              <div style={{ fontSize: 11, color: T.red, marginBottom: 16, padding: "8px 12px", background: T.red + "11", borderRadius: 8, border: `1px solid ${T.red}22` }}>
                Your private key is stored locally in config.json on the server. Never share it. Use a dedicated trading wallet with limited funds.
              </div>
              <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
                <PasswordInput
                  label="Private Key (0x...)"
                  value={localConfig.poly_private_key || ""}
                  onChange={(v) => updateLocal("poly_private_key", v)}
                  placeholder="0x..."
                />
                <PasswordInput
                  label="Funder Address (proxy wallet)"
                  value={localConfig.poly_funder_address || ""}
                  onChange={(v) => updateLocal("poly_funder_address", v)}
                  placeholder="0x..."
                />
                <SelectInput
                  label="Signature Type"
                  value={localConfig.poly_signature_type || 1}
                  onChange={(v) => updateLocal("poly_signature_type", parseInt(v))}
                  options={[0, 1, 2]}
                />
              </div>
            </Section>

            <Section title="API Credentials (optional — derived if empty)">
              <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
                <PasswordInput label="API Key" value={localConfig.poly_api_key || ""} onChange={(v) => updateLocal("poly_api_key", v)} />
                <PasswordInput label="API Secret" value={localConfig.poly_api_secret || ""} onChange={(v) => updateLocal("poly_api_secret", v)} />
                <PasswordInput label="API Passphrase" value={localConfig.poly_api_passphrase || ""} onChange={(v) => updateLocal("poly_api_passphrase", v)} />
              </div>
            </Section>

            <button
              onClick={saveConfig}
              disabled={saving}
              style={{
                width: "100%",
                padding: "14px 24px",
                background: saving ? T.border : T.red,
                color: "#fff",
                border: "none",
                borderRadius: 12,
                fontSize: 14,
                fontWeight: 700,
                cursor: saving ? "not-allowed" : "pointer",
                letterSpacing: 1,
              }}
            >
              {saving ? "SAVING..." : "SAVE CREDENTIALS"}
            </button>
          </>
        )}

        {/* ═══ TRADES ═══ */}
        {tab === "trades" && (
          <Section title={`Trade History (${trades.length})`}>
            {trades.length === 0 ? (
              <div style={{ color: T.muted, textAlign: "center", padding: 40 }}>No trades yet. Start the bot to begin trading.</div>
            ) : (
              <div style={{ overflowX: "auto" }}>
                <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 12 }}>
                  <thead>
                    <tr style={{ borderBottom: `1px solid ${T.border}` }}>
                      {["#", "Time", "Signal", "Entry", "Exit", "Conf", "Outcome", "P&L", "Market"].map((h) => (
                        <th key={h} style={{ padding: "8px 10px", textAlign: "left", color: T.muted, fontWeight: 600, fontSize: 10, textTransform: "uppercase", letterSpacing: 1 }}>
                          {h}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {trades.map((t, idx) => (
                      <tr key={idx} style={{ borderBottom: `1px solid ${T.border}15` }}>
                        <td style={{ padding: "8px 10px", color: T.muted }}>{t.id}</td>
                        <td style={{ padding: "8px 10px", color: T.muted, whiteSpace: "nowrap" }}>
                          {t.timestamp ? new Date(t.timestamp).toLocaleTimeString() : "—"}
                        </td>
                        <td style={{ padding: "8px 10px" }}>
                          <Badge color={t.signal === "LONG" ? T.green : T.red}>{t.signal}</Badge>
                        </td>
                        <td style={{ padding: "8px 10px", fontVariantNumeric: "tabular-nums" }}>
                          ${t.entry_price?.toFixed(2) || "—"}
                        </td>
                        <td style={{ padding: "8px 10px", fontVariantNumeric: "tabular-nums" }}>
                          ${t.exit_price?.toFixed(2) || "—"}
                        </td>
                        <td style={{ padding: "8px 10px" }}>{t.confidence?.toFixed(0) || "—"}%</td>
                        <td style={{ padding: "8px 10px" }}>
                          <Badge color={t.outcome === "WIN" ? T.green : t.outcome === "LOSS" ? T.red : T.amber}>
                            {t.outcome || "PENDING"}
                          </Badge>
                        </td>
                        <td
                          style={{
                            padding: "8px 10px",
                            color: t.pnl > 0 ? T.green : t.pnl < 0 ? T.red : T.muted,
                            fontWeight: 700,
                            fontVariantNumeric: "tabular-nums",
                          }}
                        >
                          {t.pnl > 0 ? "+" : ""}
                          {t.pnl ? `$${t.pnl.toFixed(2)}` : "—"}
                        </td>
                        <td style={{ padding: "8px 10px", color: T.muted, fontSize: 10, maxWidth: 120, overflow: "hidden", textOverflow: "ellipsis" }}>
                          {t.market_slug || "—"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Section>
        )}

        {/* ═══ LIVE ═══ */}
        {tab === "live" && (
          <>
            <Section title="Live Signal Check">
              <button
                onClick={fetchLiveSignal}
                style={{
                  padding: "10px 24px",
                  background: T.accent,
                  color: "#fff",
                  border: "none",
                  borderRadius: 10,
                  fontSize: 13,
                  fontWeight: 700,
                  cursor: "pointer",
                  marginBottom: 16,
                }}
              >
                FETCH SIGNAL NOW
              </button>
              {liveSignal && (
                <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
                  <StatCard label="Signal" value={liveSignal.signal || "NONE"} color={liveSignal.signal === "LONG" ? T.green : liveSignal.signal === "SHORT" ? T.red : T.muted} />
                  <StatCard label="BTC Price" value={`$${liveSignal.price?.toFixed(2) || "—"}`} />
                  <StatCard label="Bull Prob" value={`${liveSignal.bull_prob || 0}%`} color={T.green} />
                  <StatCard label="Bear Prob" value={`${liveSignal.bear_prob || 0}%`} color={T.red} />
                  <StatCard label="Confidence" value={`${liveSignal.confidence || 0}%`} color={T.amber} />
                  <StatCard label="RSI" value={liveSignal.rsi || "—"} />
                  <StatCard label="MFI" value={liveSignal.mfi || "—"} />
                  <StatCard label="Vol Ratio" value={`${liveSignal.vol_ratio || 0}x`} />
                  <StatCard label="BB %B" value={liveSignal.bb_pctb || "—"} />
                  <StatCard label="EMA Trend" value={liveSignal.ema_trend || "—"} />
                  <StatCard label="Consec Bull" value={liveSignal.consec_bull || 0} />
                  <StatCard label="Consec Bear" value={liveSignal.consec_bear || 0} />
                  <StatCard label="Composite" value={liveSignal.composite || "—"} />
                  <StatCard label="VWAP" value={`$${liveSignal.vwap?.toFixed(2) || "—"}`} />
                </div>
              )}
              {liveSignal?.filters && (
                <div style={{ marginTop: 12, fontSize: 12, color: T.muted }}>
                  <span style={{ color: T.text }}>Filters:</span>{" "}
                  Raw Long: {liveSignal.filters.raw_long ? "✓" : "✗"} |
                  Raw Short: {liveSignal.filters.raw_short ? "✓" : "✗"} |
                  Long OK: <span style={{ color: liveSignal.filters.long_ok ? T.green : T.red }}>{liveSignal.filters.long_ok ? "PASS" : "FAIL"}</span> |
                  Short OK: <span style={{ color: liveSignal.filters.short_ok ? T.green : T.red }}>{liveSignal.filters.short_ok ? "PASS" : "FAIL"}</span>
                </div>
              )}
            </Section>

            <Section title="Live Market Discovery">
              <button
                onClick={fetchLiveMarket}
                style={{
                  padding: "10px 24px",
                  background: T.accent,
                  color: "#fff",
                  border: "none",
                  borderRadius: 10,
                  fontSize: 13,
                  fontWeight: 700,
                  cursor: "pointer",
                  marginBottom: 16,
                }}
              >
                FETCH CURRENT MARKET
              </button>
              {liveMarket && !liveMarket.error && (
                <div style={{ fontSize: 13, color: T.muted, lineHeight: 2 }}>
                  <div><span style={{ color: T.text }}>Slug:</span> {liveMarket.event_slug}</div>
                  <div><span style={{ color: T.text }}>Market ID:</span> {liveMarket.market_id}</div>
                  <div><span style={{ color: T.text }}>Question:</span> {liveMarket.question}</div>
                  <div>
                    <span style={{ color: T.green }}>UP Price:</span> ${liveMarket.up_price || "—"} &nbsp;|&nbsp;
                    <span style={{ color: T.red }}>DOWN Price:</span> ${liveMarket.down_price || "—"}
                  </div>
                  <div><span style={{ color: T.text }}>Active:</span> {liveMarket.active ? "Yes" : "No"}</div>
                  <div><span style={{ color: T.text }}>Window:</span> {new Date(liveMarket.window_ts * 1000).toUTCString()} → {new Date(liveMarket.close_ts * 1000).toUTCString()}</div>
                  <div style={{ marginTop: 8, fontSize: 10, wordBreak: "break-all" }}>
                    <span style={{ color: T.text }}>UP Token:</span> {liveMarket.up_token}
                  </div>
                  <div style={{ fontSize: 10, wordBreak: "break-all" }}>
                    <span style={{ color: T.text }}>DOWN Token:</span> {liveMarket.down_token}
                  </div>
                </div>
              )}
              {liveMarket?.error && (
                <div style={{ color: T.red, fontSize: 13 }}>{liveMarket.error}</div>
              )}
            </Section>
          </>
        )}
      </div>

      {/* Footer */}
      <div style={{ textAlign: "center", padding: "24px 16px", fontSize: 10, color: T.muted }}>
        POLYBOT · BTC 5m Polymarket Auto-Trader · Use at your own risk · Not financial advice
      </div>
    </div>
  );
}
