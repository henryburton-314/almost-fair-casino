import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { ApiError, api, credits, percent, signedCredits } from "../api";
import { Die } from "../components/Dice";
import type { Rules } from "../types";

export function RulesPage() {
  const [rules, setRules] = useState<Rules | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.rules().then(setRules).catch((caught) => {
      setError(caught instanceof ApiError ? caught.message : "The rules could not be loaded.");
    });
  }, []);

  const edge = useMemo(() => {
    if (!rules) return "";
    return percent(rules.house_edge_numerator, rules.house_edge_denominator);
  }, [rules]);
  const rtp = useMemo(() => {
    if (!rules) return "";
    return percent(rules.rtp_numerator, rules.rtp_denominator);
  }, [rules]);

  return (
    <main className="page">
      <section className="panel prose">
        <p className="demo-banner">Demo credits only. They have no cash value and cannot be redeemed.</p>
        <h1>Rules and odds</h1>
        <p>
          Six standard dice are rolled once per round. Every accepted bet is settled on that same roll. The count that
          matters is how many distinct faces appear, not the sum. A jackpot replaces the ordinary payout. It is never
          added to it. Amounts below are gross and include the stake. A loss returns {signedCredits(0).replace("+", "")}{" "}
          gross, which is a net loss of the stake.
        </p>
        {error && <p className="form-error">{error}</p>}
        {rules && (
          <>
            <h2>Return and house edge</h2>
            <p>
              Every bet has the same theoretical return: {rules.rtp_numerator}/{rules.rtp_denominator} (about {rtp}).
              The house edge is {rules.house_edge_numerator}/{rules.house_edge_denominator} (about {edge}). The expected
              net loss is the stake divided by {rules.house_edge_denominator}. That is a long-run average. The house can
              lose a round. Choosing a magic number does not change the chance of winning.
            </p>
            <h2>Gross and net</h2>
            <p>
              A 1-unit Variety ordinary win pays a gross return of ${credits(rules.bets[0].ordinary_gross)}, which
              already includes the ${credits(rules.bets[0].base_stake)} stake. The net profit is{" "}
              {signedCredits(rules.bets[0].ordinary_gross - rules.bets[0].base_stake)}. A loss pays gross $0, so the net
              is {signedCredits(-rules.bets[0].base_stake)}. Ten units multiply both the stake and the gross payout.
              Nothing is rounded.
            </p>
            <h2>The three bets</h2>
            <div className="rules-grid">
              {rules.bets.map((bet) => (
                <article key={bet.code} className="panel inset">
                  <h3>
                    {bet.name} <span className="code">{bet.code}</span>
                  </h3>
                  <p>Base stake ${credits(bet.base_stake)} per unit.</p>
                  <p>Ordinary win, gross ${credits(bet.ordinary_gross)}: {bet.ordinary_condition}.</p>
                  <p>Jackpot, gross ${credits(bet.jackpot_gross)}: {bet.jackpot_condition}.</p>
                  <p>Loss: {bet.loss_condition}.</p>
                  <p className="fine">
                    {credits(bet.ordinary_outcomes)} ordinary outcomes, {credits(bet.jackpot_outcomes)} jackpots,{" "}
                    {credits(bet.loss_outcomes)} losses, out of {credits(rules.total_outcomes)}.
                  </p>
                </article>
              ))}
            </div>
            <h2>Distinct faces</h2>
            <p>There are {credits(rules.total_outcomes)} equally likely ordered outcomes. The rounded percentages are only a display of the exact counts.</p>
            <table>
              <thead>
                <tr>
                  <th>Distinct values</th>
                  <th>Outcomes</th>
                  <th>Share</th>
                </tr>
              </thead>
              <tbody>
                {rules.distribution.map((row) => (
                  <tr key={row.distinct}>
                    <td>{row.distinct}</td>
                    <td>
                      {credits(row.outcomes)} / {credits(rules.total_outcomes)}
                    </td>
                    <td>{percent(row.outcomes, rules.total_outcomes)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <h2>How a round works</h2>
            <ol>
              <li>Betting is open for {rules.betting_seconds} seconds. The server clock closes it.</li>
              <li>After lock, no bet can be added, edited, or cancelled.</li>
              <li>A dealer, or the automatic dealer, rolls once. Players cannot choose the dice.</li>
              <li>The same six faces settle every accepted bet. Results stay up for {rules.result_seconds} seconds.</li>
            </ol>
            <p>
              You may place any combination of the three bets. Each type can be placed once per round, for 1, 2, 5, or
              10 units. There is no autoplay. A disconnected player keeps accepted bets and can read the result after
              reconnecting.
            </p>
            <p className="fine">
              <Link to="/">Back to the table</Link>
            </p>
            <div className="pip-legend" aria-hidden="true">
              {[1, 2, 3, 4, 5, 6].map((face) => (
                <Die key={face} value={face} small />
              ))}
            </div>
          </>
        )}
      </section>
    </main>
  );
}
