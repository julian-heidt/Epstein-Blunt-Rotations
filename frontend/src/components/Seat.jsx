import PersonPhoto from "./PersonPhoto";

/**
 * Individual seat at the round table — shows a photo circle + name.
 */
export default function Seat({ person, labelPos, onClick, style }) {
  return (
    <div
      className={`seat seat--${labelPos}`}
      style={style}
      onClick={onClick}
      role="button"
      tabIndex={0}
      onKeyDown={(e) => e.key === "Enter" && onClick()}
      title={`Click for info on ${person.name}`}
    >
      <div className="seat-avatar">
        <PersonPhoto person={person} initialsClassName="seat-initials" />
      </div>
      <span className="seat-name">{person.name}</span>
    </div>
  );
}
