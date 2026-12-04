import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import { api, type Filters } from "./api";
import { MigrationView } from "./MigrationView";
import { reasonName } from "./names";
import { P2PView } from "./P2PView";

type Tab = "p2p" | "migration";

export function App() {
  const [tab, setTabState] = useState<Tab>(location.hash === "#migration" ? "migration" : "p2p");
  const setTab = (t: Tab) => {
    history.replaceState(null, "", t === "migration" ? "#migration" : location.pathname + location.search);
    setTabState(t);
  };
  const [filters, setFilters] = useState<Filters>({});
  const [dark, setDark] = useState(() => matchMedia("(prefers-color-scheme: dark)").matches);
  const values = useQuery({ queryKey: ["filters"], queryFn: api.filters });

  const setFilter = (k: keyof Filters, v?: string) => setFilters((f) => ({ ...f, [k]: v || undefined }));
  const toggleTheme = () => {
    document.documentElement.dataset.theme = dark ? "light" : "dark";
    setDark(!dark);
  };
  const select = (k: "month" | "company" | "spend_area" | "flow", label: string) => (
    <label>
      {label}
      <select value={filters[k] ?? ""} onChange={(e) => setFilter(k, e.target.value)}>
        <option value="">All</option>
        {values.data?.[k].map((v) => (
          <option key={v} value={v}>
            {v}
          </option>
        ))}
      </select>
    </label>
  );
  const chips = (["vendor", "reason", "code"] as const).filter((k) => filters[k]);

  return (
    <div className="viz-root">
      <div className="shell">
        <header className="top">
          <h1>DocFlow</h1>
          <p>Procure-to-pay checks on S/4HANA-shaped data · BPI Challenge 2019, 251,734 PO items</p>
          <span className="spacer" />
          <button onClick={toggleTheme}>{dark ? "Light" : "Dark"} mode</button>
        </header>
        <nav className="tabs" role="tablist">
          <button role="tab" aria-selected={tab === "p2p"} onClick={() => setTab("p2p")}>
            Match and controls
          </button>
          <button role="tab" aria-selected={tab === "migration"} onClick={() => setTab("migration")}>
            Migration readiness
          </button>
        </nav>
        {tab === "p2p" && (
          <>
            <div className="filters" aria-label="Filters">
              {select("month", "PO created in")}
              {select("company", "Company")}
              {select("spend_area", "Spend area")}
              {select("flow", "Match flow")}
              {chips.map((k) => (
                <span className="chip" key={k}>
                  {k === "vendor" ? `Vendor ${filters[k]}` : reasonName(filters[k]!)}
                  <button aria-label={`Clear ${k}`} onClick={() => setFilter(k)}>
                    ×
                  </button>
                </span>
              ))}
              {Object.values(filters).some(Boolean) && <button onClick={() => setFilters({})}>Reset</button>}
            </div>
            <P2PView filters={filters} setFilter={setFilter} />
          </>
        )}
        {tab === "migration" && <MigrationView />}
      </div>
    </div>
  );
}
