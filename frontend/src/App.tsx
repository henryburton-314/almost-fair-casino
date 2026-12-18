import { Route, Routes } from "react-router-dom";
import { Header } from "./components/Header";
import { DealerPage } from "./pages/DealerPage";
import { RulesPage } from "./pages/RulesPage";
import { TablePage } from "./pages/TablePage";

export function App() {
  return (
    <div className="app-shell">
      <Header />
      <Routes>
        <Route path="/" element={<TablePage />} />
        <Route path="/rules" element={<RulesPage />} />
        <Route path="/dealer" element={<DealerPage />} />
      </Routes>
      <footer className="disclaimer">
        Demo credits have no cash value and cannot be redeemed. Every bet has a house edge of 1/486. Dice are generated
        on the server and shared by the table. Outcomes are not due, owed, or controllable.
      </footer>
    </div>
  );
}
