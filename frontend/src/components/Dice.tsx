const PIPS: Record<number, number[]> = {
  1: [4],
  2: [0, 8],
  3: [0, 4, 8],
  4: [0, 2, 6, 8],
  5: [0, 2, 4, 6, 8],
  6: [0, 2, 3, 5, 6, 8],
};

export function Die({
  value,
  concealed = false,
  live = false,
  small = false,
}: {
  value: number | null;
  concealed?: boolean;
  live?: boolean;
  small?: boolean;
}) {
  const label = concealed || value == null ? "Die concealed" : `Die showing ${value}`;
  const pips = !concealed && value != null ? PIPS[value] : [];
  return (
    <span
      className={`die${small ? " die-small" : ""}${concealed ? " concealed" : ""}${live ? " live" : ""}`}
      role="img"
      aria-label={label}
    >
      {concealed || value == null ? (
        <span className="die-back" aria-hidden="true" />
      ) : (
        Array.from({ length: 9 }, (_, index) => (
          <span key={index} className={pips.includes(index) ? "pip" : "pip pip-off"} />
        ))
      )}
    </span>
  );
}

export function DiceRow({
  dice,
  concealed,
}: {
  dice: number[] | null;
  concealed: boolean;
}) {
  const faces = dice && !concealed ? dice : [null, null, null, null, null, null];
  return (
    <div className="dice-row">
      {faces.map((face, index) => (
        <Die key={index} value={face} concealed={concealed || face == null} live={concealed} />
      ))}
    </div>
  );
}
